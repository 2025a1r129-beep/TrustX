"""Review Mafia Detection: NetworkX heterogeneous graph & coordinated cluster intelligence."""

from dataclasses import dataclass
from typing import Any

import networkx as nx
import pandas as pd

from app.ml.similarity_engine import SimilarityPair


@dataclass
class DetectedCluster:
    cluster_code: str
    cluster_type: str
    reviewer_ids: list[str]
    product_ids: list[str]
    review_ids: list[str]
    edge_count: int
    density: float
    avg_similarity: float
    cluster_risk_score: float
    evidence: dict[str, Any]


def build_review_mafia_graph(
    reviews_df: pd.DataFrame,
    similarity_pairs: list[SimilarityPair],
    co_review_window_hours: float = 72.0,
) -> tuple[dict[str, Any], list[DetectedCluster]]:
    """Build a reviewer-product-review NetworkX graph and detect suspicious coordinated clusters.

    All outputs are presented strictly as suspicious structural patterns requiring human
    investigation — never as definitive determinations of criminal activity or fraud.
    """
    if reviews_df.empty:
        return {"nodes": [], "edges": [], "stats": {"node_count": 0, "edge_count": 0}}, []

    work = reviews_df.copy().reset_index(drop=True)
    work["review_timestamp"] = pd.to_datetime(work["review_timestamp"], utc=True)

    # 1. Heterogeneous graph for visualization (Reviewers, Products, Reviews)
    hetero = nx.Graph()
    for idx, row in work.iterrows():
        rev_node = f"reviewer:{row['reviewer_id']}"
        prod_node = f"product:{row['product_id']}"
        rvw_node = f"review:{row['review_id']}"

        hetero.add_node(
            rev_node,
            node_type="reviewer",
            entity_id=str(row["reviewer_id"]),
            label=str(row.get("reviewer_name") or row["reviewer_id"]),
        )
        hetero.add_node(
            prod_node,
            node_type="product",
            entity_id=str(row["product_id"]),
            label=str(row.get("product_name") or row["product_id"]),
        )
        hetero.add_node(
            rvw_node,
            node_type="review",
            entity_id=str(row["review_id"]),
            label=f"★{row['rating']} {str(row.get('title') or row['content'])[:28]}",
            rating=int(row["rating"]),
            risk_score=float(row.get("composite_risk_score", 0.0)),
        )
        hetero.add_edge(rev_node, rvw_node, edge_type="WROTE", weight=1.0)
        hetero.add_edge(rvw_node, prod_node, edge_type="BELONGS_TO", weight=1.0)

    # 2. Reviewer-to-reviewer coordination graph for cluster detection
    coord_graph = nx.Graph()
    for rev_id in work["reviewer_id"].astype(str).unique():
        coord_graph.add_node(rev_id)

    pair_evidence: dict[tuple[str, str], dict[str, Any]] = {}

    def _add_coord_signal(u: str, v: str, weight: float, sim: float | None = None, shared_prod: str | None = None) -> None:
        if u == v:
            return
        a, b = sorted((u, v))
        if not coord_graph.has_edge(a, b):
            coord_graph.add_edge(a, b, weight=0.0, sims=[], shared_products=set(), co_bursts=0)
        data = coord_graph[a][b]
        data["weight"] += weight
        if sim is not None:
            data["sims"].append(sim)
        if shared_prod is not None:
            data["shared_products"].add(shared_prod)
            data["co_bursts"] += 1
        pair_evidence[(a, b)] = data

    # Add similarity edges between reviews & project onto reviewers
    for sp in similarity_pairs:
        if sp.index_a >= len(work) or sp.index_b >= len(work):
            continue
        ra = work.iloc[sp.index_a]
        rb = work.iloc[sp.index_b]
        rvw_a = f"review:{ra['review_id']}"
        rvw_b = f"review:{rb['review_id']}"
        hetero.add_edge(
            rvw_a,
            rvw_b,
            edge_type="SIMILAR_TO",
            weight=float(sp.cosine_similarity),
            match_type=sp.match_type,
        )
        _add_coord_signal(
            str(ra["reviewer_id"]),
            str(rb["reviewer_id"]),
            weight=float(sp.cosine_similarity) * 1.4,
            sim=float(sp.cosine_similarity),
        )

    # Add co-reviewing within tight time windows on same product
    for prod_id, grp in work.groupby("product_id"):
        rows_list = grp.sort_values("review_timestamp").to_dict("records")
        for i in range(len(rows_list)):
            for j in range(i + 1, len(rows_list)):
                dt_hours = abs((rows_list[j]["review_timestamp"] - rows_list[i]["review_timestamp"]).total_seconds()) / 3600.0
                if dt_hours <= co_review_window_hours:
                    u = str(rows_list[i]["reviewer_id"])
                    v = str(rows_list[j]["reviewer_id"])
                    if u != v and int(rows_list[i]["rating"]) == int(rows_list[j]["rating"]):
                        _add_coord_signal(u, v, weight=0.6, shared_prod=str(prod_id))

    # Keep only meaningful coordination edges (either similarity >= 0.78 OR >= 2 co-reviewed products/signals)
    filtered_coord = nx.Graph()
    for u, v, data in coord_graph.edges(data=True):
        has_sim = len(data["sims"]) > 0
        shared_count = len(data["shared_products"])
        if has_sim or shared_count >= 2 or data["weight"] >= 1.1:
            filtered_coord.add_edge(u, v, **data)
            hetero.add_edge(
                f"reviewer:{u}",
                f"reviewer:{v}",
                edge_type="CO_REVIEWED",
                weight=round(float(data["weight"]), 3),
            )

    # Detect suspicious clusters via greedy modularity communities
    clusters: list[DetectedCluster] = []
    if filtered_coord.number_of_edges() > 0:
        communities = list(nx.algorithms.community.greedy_modularity_communities(filtered_coord, weight="weight"))
        cluster_idx = 1
        for comm in communities:
            if len(comm) < 2:
                continue
            sub = filtered_coord.subgraph(comm)
            edge_cnt = sub.number_of_edges()
            if edge_cnt == 0:
                continue
            density = float(nx.density(sub))
            sims = [s for _, _, d in sub.edges(data=True) for s in d.get("sims", [])]
            avg_sim = float(sum(sims) / len(sims)) if sims else 0.0
            shared_prods_all = {p for _, _, d in sub.edges(data=True) for p in d.get("shared_products", set())}

            sub_reviews = work[work["reviewer_id"].astype(str).isin(comm)]
            prod_ids = sorted(sub_reviews["product_id"].astype(str).unique().tolist())
            review_ids = sub_reviews["review_id"].astype(str).tolist()

            # Compute transparent cluster risk indicator (0-100)
            size_factor = min(1.0, len(comm) / 6.0)
            sim_factor = avg_sim if avg_sim > 0 else 0.35
            co_prod_factor = min(1.0, max(len(shared_prods_all), len(prod_ids)) / 3.0)
            raw_cluster_risk = (0.35 * density + 0.40 * sim_factor + 0.25 * (0.5 * size_factor + 0.5 * co_prod_factor)) * 100.0
            cluster_risk = round(min(98.0, max(25.0, raw_cluster_risk)), 2)

            if cluster_risk < 40.0 and avg_sim < 0.78 and len(comm) < 3:
                continue

            ctype = "template_ring" if avg_sim >= 0.85 else "review_mafia_community"
            clusters.append(
                DetectedCluster(
                    cluster_code=f"CLU-{cluster_idx:03d}",
                    cluster_type=ctype,
                    reviewer_ids=sorted([str(r) for r in comm]),
                    product_ids=prod_ids,
                    review_ids=review_ids,
                    edge_count=edge_cnt,
                    density=round(density, 4),
                    avg_similarity=round(avg_sim, 4),
                    cluster_risk_score=cluster_risk,
                    evidence={
                        "pattern_note": "Suspicious coordination pattern identified for analyst review; not a definitive determination.",
                        "connected_reviewers": len(comm),
                        "shared_products_count": len(prod_ids),
                        "avg_cosine_similarity": round(avg_sim, 4),
                        "graph_density": round(density, 4),
                        "similar_pair_count": len(sims),
                    },
                )
            )
            cluster_idx += 1

    # Serialize graph payload for interactive UI
    nodes_payload = []
    for node_id, attrs in hetero.nodes(data=True):
        nodes_payload.append(
            {
                "id": node_id,
                "degree": int(hetero.degree(node_id)),
                **attrs,
            }
        )

    edges_payload = []
    for u, v, attrs in hetero.edges(data=True):
        edges_payload.append({"source": u, "target": v, **attrs})

    graph_payload = {
        "nodes": nodes_payload,
        "edges": edges_payload,
        "stats": {
            "node_count": len(nodes_payload),
            "edge_count": len(edges_payload),
            "coordination_edges": filtered_coord.number_of_edges(),
            "detected_clusters": len(clusters),
        },
    }
    return graph_payload, clusters
