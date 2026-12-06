"""Investigation Centre, AI Fraud Investigator, Reports Export, Admin & Demo Mode APIs."""

import csv
from datetime import datetime, timezone
import io
from typing import Any
import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from pydantic import BaseModel, Field
from sqlalchemy import delete, desc, select
from sqlalchemy.orm import Session

from app.database import get_db
from app.ml.ai_investigator import generate_grounded_investigation_report
from app.models import (
    AuditLog,
    BehaviourMetric,
    FraudCluster,
    InvestigationCase,
    Product,
    Review,
    ReviewAnalysis,
    Reviewer,
    SimilarityResult,
    User,
)
from app.schemas import InvestigationCaseCreate, InvestigationCaseUpdate, UserRoleUpdate
from app.security import (
    get_current_user,
    record_audit_log,
    require_roles,
    sanitize_csv_cell,
    sanitize_text_input,
)
from app.services.analysis_pipeline import ACTIVE_WEIGHTS, recompute_full_corpus_intelligence
from app.services.demo_seed import seed_demo_environment

router = APIRouter(tags=["Investigations, Reports & Admin"])


class AIBriefRequest(BaseModel):
    product_id: uuid.UUID | None = None
    cluster_id: uuid.UUID | None = None


class WeightsUpdateRequest(BaseModel):
    text: float = Field(ge=0.0, le=1.0)
    similarity: float = Field(ge=0.0, le=1.0)
    behavior: float = Field(ge=0.0, le=1.0)
    rating_sentiment_mismatch: float = Field(ge=0.0, le=1.0)
    temporal_burst: float = Field(ge=0.0, le=1.0)
    network_cluster: float = Field(ge=0.0, le=1.0)


def _assemble_engine_evidence(
    db: Session,
    product_id: uuid.UUID | None,
    cluster_id: uuid.UUID | None,
) -> dict[str, Any]:
    """Gather strictly DB-verified evidence for the AI Fraud Investigator."""
    subject_name = "Corpus-Wide Investigation"
    burst_status = "normal"
    clusters_payload: list[dict[str, Any]] = []
    top_findings: list[str] = []

    stmt = (
        select(Review, ReviewAnalysis)
        .join(ReviewAnalysis, ReviewAnalysis.review_id == Review.id)
        .order_by(desc(ReviewAnalysis.composite_risk_score))
    )

    if product_id is not None:
        prod = db.get(Product, product_id)
        if prod is None:
            raise HTTPException(status_code=404, detail="Product not found.")
        subject_name = prod.name
        burst_status = prod.burst_status
        stmt = stmt.where(Review.product_id == product_id)

    if cluster_id is not None:
        clu = db.get(FraudCluster, cluster_id)
        if clu is None:
            raise HTTPException(status_code=404, detail="Cluster not found.")
        if product_id is None:
            subject_name = f"Cluster {clu.cluster_code} ({clu.cluster_type})"
        clusters_payload.append(
            {
                "cluster_code": clu.cluster_code,
                "cluster_type": clu.cluster_type,
                "cluster_risk_score": clu.cluster_risk_score,
                "reviewer_count": len(clu.reviewer_ids),
                "avg_similarity": clu.avg_similarity,
                "evidence": clu.evidence,
            }
        )
        if clu.review_ids:
            review_uuids = [uuid.UUID(rid) for rid in clu.review_ids]
            stmt = stmt.where(Review.id.in_(review_uuids))

    rows = db.execute(stmt.limit(100)).all()
    if not clusters_payload:
        all_clusters = list(db.scalars(select(FraudCluster).order_by(desc(FraudCluster.cluster_risk_score)).limit(5)).all())
        for c in all_clusters:
            if product_id is None or str(product_id) in c.product_ids:
                clusters_payload.append(
                    {
                        "cluster_code": c.cluster_code,
                        "cluster_type": c.cluster_type,
                        "cluster_risk_score": c.cluster_risk_score,
                        "reviewer_count": len(c.reviewer_ids),
                        "avg_similarity": c.avg_similarity,
                    }
                )

    suspicious_cnt = sum(1 for _, ra in rows if ra.verdict == "suspicious")
    inconclusive_cnt = sum(1 for _, ra in rows if ra.verdict == "inconclusive")
    avg_risk = round(sum(ra.composite_risk_score for _, ra in rows) / max(1, len(rows)), 2) if rows else 0.0

    for r, ra in rows[:5]:
        if ra.evidence_summary:
            top_findings.append(f"Review {str(r.id)[:8]} (risk {ra.composite_risk_score}/100): {ra.evidence_summary[0]}")

    return {
        "subject_name": subject_name,
        "burst_status": burst_status,
        "summary_stats": {
            "total_reviews": len(rows),
            "suspicious_count": suspicious_cnt,
            "inconclusive_count": inconclusive_cnt,
            "avg_risk_score": avg_risk,
        },
        "clusters": clusters_payload,
        "top_findings": top_findings,
    }


@router.get("/api/investigations")
def list_cases(
    status_filter: str | None = Query(default=None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[dict[str, Any]]:
    stmt = select(InvestigationCase).order_by(desc(InvestigationCase.created_at))
    if status_filter and status_filter != "all":
        stmt = stmt.where(InvestigationCase.status == status_filter)
    cases = list(db.scalars(stmt).all())
    return [
        {
            "id": str(c.id),
            "case_number": c.case_number,
            "title": c.title,
            "priority": c.priority,
            "status": c.status,
            "product_id": str(c.product_id) if c.product_id else None,
            "cluster_id": str(c.cluster_id) if c.cluster_id else None,
            "engine_evidence": c.engine_evidence,
            "ai_summary": c.ai_summary,
            "recommended_checks": c.recommended_checks,
            "resolution_notes": c.resolution_notes,
            "is_synthetic_demo": c.is_synthetic_demo,
            "created_at": c.created_at,
            "resolved_at": c.resolved_at,
        }
        for c in cases
    ]


@router.post("/api/investigations/ai-brief")
async def generate_ai_brief(
    payload: AIBriefRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict[str, Any]:
    evidence = _assemble_engine_evidence(db, payload.product_id, payload.cluster_id)
    report = await generate_grounded_investigation_report(evidence)
    return {"engine_evidence": evidence, **report}


@router.post("/api/investigations", status_code=201)
async def create_investigation_case(
    payload: InvestigationCaseCreate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin", "investigator", "analyst")),
) -> dict[str, Any]:
    evidence = _assemble_engine_evidence(db, payload.product_id, payload.cluster_id)
    report = await generate_grounded_investigation_report(evidence)

    is_demo = False
    if payload.product_id:
        p = db.get(Product, payload.product_id)
        is_demo = bool(p and p.is_synthetic_demo)
    elif payload.cluster_id:
        c = db.get(FraudCluster, payload.cluster_id)
        is_demo = bool(c and c.is_synthetic_demo)

    case = InvestigationCase(
        case_number=f"CASE-{uuid.uuid4().hex[:8].upper()}",
        title=sanitize_text_input(payload.title, 255),
        priority=payload.priority,
        status="open",
        product_id=payload.product_id,
        cluster_id=payload.cluster_id,
        assigned_to=current_user.id,
        engine_evidence=evidence,
        ai_summary=report["ai_summary"],
        recommended_checks=report["recommended_checks"],
        is_synthetic_demo=is_demo,
    )
    db.add(case)
    db.commit()
    db.refresh(case)

    record_audit_log(
        db,
        action="investigation_case_created",
        resource_type="investigation_case",
        resource_id=str(case.id),
        user_id=current_user.id,
        request=request,
        status_code=201,
        details={"case_number": case.case_number},
    )

    return {
        "id": str(case.id),
        "case_number": case.case_number,
        "title": case.title,
        "priority": case.priority,
        "status": case.status,
        "engine_evidence": case.engine_evidence,
        "ai_summary": case.ai_summary,
        "recommended_checks": case.recommended_checks,
        "created_at": case.created_at,
    }


@router.patch("/api/investigations/{case_id}")
def update_investigation_case(
    case_id: uuid.UUID,
    payload: InvestigationCaseUpdate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin", "investigator")),
) -> dict[str, Any]:
    case = db.get(InvestigationCase, case_id)
    if case is None:
        raise HTTPException(status_code=404, detail="Investigation case not found.")

    case.status = payload.status
    case.resolution_notes = sanitize_text_input(payload.resolution_notes, 3000)
    if payload.status in {"resolved", "dismissed"}:
        case.resolved_by = current_user.id
        case.resolved_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(case)

    record_audit_log(
        db,
        action="investigation_case_updated",
        resource_type="investigation_case",
        resource_id=str(case.id),
        user_id=current_user.id,
        request=request,
        details={"status": case.status},
    )
    return {
        "id": str(case.id),
        "case_number": case.case_number,
        "status": case.status,
        "resolution_notes": case.resolution_notes,
        "resolved_at": case.resolved_at,
    }


@router.get("/api/reports/export")
def export_report(
    format: str = Query(default="csv", pattern="^(csv|json)$"),
    verdict: str | None = Query(default=None),
    request: Request = None,  # type: ignore[assignment]
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Any:
    stmt = (
        select(Review, Product.name, Reviewer.display_name, ReviewAnalysis)
        .join(Product, Review.product_id == Product.id)
        .join(Reviewer, Review.reviewer_id == Reviewer.id)
        .outerjoin(ReviewAnalysis, ReviewAnalysis.review_id == Review.id)
        .order_by(desc(ReviewAnalysis.composite_risk_score))
        .limit(500)
    )
    if verdict and verdict != "all":
        stmt = stmt.where(ReviewAnalysis.verdict == verdict)
    rows = db.execute(stmt).all()

    record_audit_log(
        db,
        action="report_exported",
        resource_type="report",
        user_id=current_user.id,
        request=request,
        details={"format": format, "rows": len(rows)},
    )

    if format == "json":
        return [
            {
                "review_id": str(r.id),
                "product": pname,
                "reviewer": rname,
                "rating": r.rating,
                "verdict": ra.verdict if ra else "unscored",
                "composite_risk_score": ra.composite_risk_score if ra else 0.0,
                "is_synthetic_demo": r.is_synthetic_demo,
                "evidence": ra.evidence_summary if ra else [],
                "timestamp": r.review_timestamp.isoformat(),
            }
            for r, pname, rname, ra in rows
        ]

    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(
        [
            "review_id",
            "product_name",
            "reviewer_name",
            "rating",
            "verdict",
            "composite_risk_score",
            "text_score",
            "similarity_score",
            "behavior_score",
            "is_synthetic_demo",
            "evidence",
        ]
    )
    for r, pname, rname, ra in rows:
        writer.writerow(
            [
                str(r.id),
                sanitize_csv_cell(pname),
                sanitize_csv_cell(rname),
                r.rating,
                ra.verdict if ra else "unscored",
                ra.composite_risk_score if ra else 0.0,
                ra.text_model_score if ra else 0.0,
                ra.similarity_score if ra else 0.0,
                ra.behavior_score if ra else 0.0,
                r.is_synthetic_demo,
                sanitize_csv_cell(" | ".join(ra.evidence_summary) if ra else ""),
            ]
        )
    return Response(
        content=buf.getvalue(),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=trustx_ai_report.csv"},
    )


@router.get("/api/admin/users")
def list_users_admin(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin")),
) -> list[dict[str, Any]]:
    users = list(db.scalars(select(User).order_by(User.created_at)).all())
    return [
        {
            "id": str(u.id),
            "email": u.email,
            "full_name": u.full_name,
            "role": u.role,
            "is_active": u.is_active,
            "created_at": u.created_at,
            "last_login_at": u.last_login_at,
        }
        for u in users
    ]


@router.patch("/api/admin/users/{user_id}")
def update_user_admin(
    user_id: uuid.UUID,
    payload: UserRoleUpdate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin")),
) -> dict[str, Any]:
    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(status_code=404, detail="User not found.")
    user.role = payload.role
    user.is_active = payload.is_active
    db.commit()
    record_audit_log(
        db,
        action="admin_user_updated",
        resource_type="user",
        resource_id=str(user_id),
        user_id=current_user.id,
        request=request,
        details={"role": payload.role, "is_active": payload.is_active},
    )
    return {"id": str(user.id), "role": user.role, "is_active": user.is_active}


@router.get("/api/admin/audit-logs")
def get_audit_logs(
    limit: int = Query(default=100, ge=1, le=300),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin")),
) -> list[dict[str, Any]]:
    logs = list(db.scalars(select(AuditLog).order_by(desc(AuditLog.created_at)).limit(limit)).all())
    return [
        {
            "id": str(l.id),
            "user_id": str(l.user_id) if l.user_id else None,
            "action": l.action,
            "resource_type": l.resource_type,
            "resource_id": l.resource_id,
            "ip_address": l.ip_address,
            "status_code": l.status_code,
            "details": l.details,
            "created_at": l.created_at,
        }
        for l in logs
    ]


@router.get("/api/admin/settings")
def get_engine_settings(current_user: User = Depends(get_current_user)) -> dict[str, Any]:
    return {"signal_weights": ACTIVE_WEIGHTS}


@router.put("/api/admin/settings")
def update_engine_settings(
    payload: WeightsUpdateRequest,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin")),
) -> dict[str, Any]:
    raw = payload.model_dump()
    total = sum(raw.values())
    if total <= 0:
        raise HTTPException(status_code=400, detail="Sum of signal weights must be positive.")
    for k, v in raw.items():
        ACTIVE_WEIGHTS[k] = round(v / total, 4)
    recompute_full_corpus_intelligence(db, include_demo=True)
    record_audit_log(
        db,
        action="engine_weights_updated",
        resource_type="settings",
        user_id=current_user.id,
        request=request,
        details=ACTIVE_WEIGHTS,
    )
    return {"signal_weights": ACTIVE_WEIGHTS}


@router.post("/api/demo/seed")
def trigger_demo_seed(
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict[str, Any]:
    res = seed_demo_environment(db)
    record_audit_log(
        db,
        action="demo_data_seeded",
        resource_type="demo",
        user_id=current_user.id,
        request=request,
        details=res,
    )
    return res


@router.delete("/api/demo/clear")
def clear_demo_data(
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles("admin", "investigator")),
) -> dict[str, Any]:
    db.execute(delete(InvestigationCase).where(InvestigationCase.is_synthetic_demo.is_(True)))
    db.execute(delete(FraudCluster).where(FraudCluster.is_synthetic_demo.is_(True)))
    db.execute(delete(Review).where(Review.is_synthetic_demo.is_(True)))
    db.execute(delete(Product).where(Product.is_synthetic_demo.is_(True)))
    db.execute(delete(Reviewer).where(Reviewer.is_synthetic_demo.is_(True)))
    db.commit()
    record_audit_log(
        db,
        action="demo_data_cleared",
        resource_type="demo",
        user_id=current_user.id,
        request=request,
    )
    return {"status": "cleared"}
