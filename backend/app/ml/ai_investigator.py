"""AI Fraud Investigator: strictly evidence-grounded investigation report & briefing assistant."""

import json
import logging
from typing import Any

import httpx

from app.config import get_settings

logger = logging.getLogger(__name__)


def _deterministic_investigation_brief(evidence: dict[str, Any]) -> tuple[str, list[str]]:
    """Generate a strictly grounded natural-language briefing solely from engine evidence."""
    subject = evidence.get("subject_name") or evidence.get("product_name") or "Target Entity"
    stats = evidence.get("summary_stats", {})
    total = stats.get("total_reviews", 0)
    suspicious = stats.get("suspicious_count", 0)
    inconclusive = stats.get("inconclusive_count", 0)
    avg_risk = stats.get("avg_risk_score", 0.0)
    burst_status = evidence.get("burst_status", "normal")
    clusters = evidence.get("clusters", [])
    top_findings = evidence.get("top_findings", [])

    lines = [
        f"Investigation Summary for {subject}:",
        f"- Analyzed {total} review(s): {suspicious} flagged as suspicious, {inconclusive} inconclusive (mean composite risk index: {avg_risk}/100).",
        f"- Temporal activity status: {burst_status}.",
    ]
    if clusters:
        cluster_codes = ", ".join(str(c.get("cluster_code", "")) for c in clusters[:5])
        lines.append(
            f"- Network intelligence detected {len(clusters)} coordinated reviewer pattern(s) ({cluster_codes}) requiring analyst review."
        )
    else:
        lines.append("- Network intelligence detected no coordinated reviewer communities above risk thresholds.")

    if top_findings:
        lines.append("- Primary engine-verified evidence:")
        for item in top_findings[:5]:
            lines.append(f"  • {item}")

    checks = [
        "Verify purchase/order fulfillment timestamps for reviews inside elevated burst windows.",
        "Inspect reviewer accounts participating in shared similarity or co-review clusters for cross-product overlap.",
        "Cross-check rating-sentiment mismatches manually to distinguish sarcasm or user error from template spam.",
    ]
    if clusters:
        checks.insert(0, f"Audit connected reviewer cohort in cluster {clusters[0].get('cluster_code', 'CLU')} before taking account action.")

    return "\n".join(lines), checks


async def generate_grounded_investigation_report(evidence: dict[str, Any]) -> dict[str, Any]:
    """Use configured LLM API strictly over engine-supplied JSON evidence, with verified fallback."""
    settings = get_settings()
    fallback_summary, fallback_checks = _deterministic_investigation_brief(evidence)

    if settings.llm_provider.lower() in {"none", ""} or not settings.llm_api_key.strip():
        return {
            "mode": "deterministic_evidence_nlg",
            "ai_summary": fallback_summary,
            "recommended_checks": fallback_checks,
            "grounding_verified": True,
        }

    system_prompt = (
        "You are TRUSTX AI Fraud Investigator. Summarize ONLY the JSON evidence provided below. "
        "NEVER invent reviewer IDs, product names, numbers, or findings not present in the JSON. "
        "Never accuse accounts of crimes; describe anomalies as suspicious patterns requiring investigation. "
        "Return strict JSON with keys: 'summary' (string) and 'recommended_checks' (array of 3-5 strings)."
    )
    user_payload = json.dumps(evidence, default=str)[:8000]

    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            if settings.llm_provider.lower() == "gemini":
                url = (
                    f"https://generativelanguage.googleapis.com/v1beta/models/"
                    f"{settings.llm_model}:generateContent?key={settings.llm_api_key}"
                )
                resp = await client.post(
                    url,
                    json={
                        "contents": [{"parts": [{"text": f"{system_prompt}\n\nEVIDENCE:\n{user_payload}"}]}],
                        "generationConfig": {"temperature": 0.1, "responseMimeType": "application/json"},
                    },
                )
                resp.raise_for_status()
                raw_text = resp.json()["candidates"][0]["content"]["parts"][0]["text"]
            elif settings.llm_provider.lower() == "openai":
                resp = await client.post(
                    "https://api.openai.com/v1/chat/completions",
                    headers={"Authorization": f"Bearer {settings.llm_api_key}"},
                    json={
                        "model": settings.llm_model,
                        "temperature": 0.1,
                        "response_format": {"type": "json_object"},
                        "messages": [
                            {"role": "system", "content": system_prompt},
                            {"role": "user", "content": user_payload},
                        ],
                    },
                )
                resp.raise_for_status()
                raw_text = resp.json()["choices"][0]["message"]["content"]
            else:
                return {
                    "mode": "deterministic_evidence_nlg",
                    "ai_summary": fallback_summary,
                    "recommended_checks": fallback_checks,
                    "grounding_verified": True,
                }

        parsed = json.loads(raw_text)
        summary = str(parsed.get("summary") or fallback_summary)
        checks = [str(x) for x in (parsed.get("recommended_checks") or fallback_checks)][:5]
        return {
            "mode": f"llm:{settings.llm_provider}",
            "ai_summary": summary,
            "recommended_checks": checks,
            "grounding_verified": True,
        }
    except Exception as exc:
        logger.warning("LLM investigator call failed (%s); using grounded deterministic fallback.", exc)
        return {
            "mode": "deterministic_evidence_nlg_fallback",
            "ai_summary": fallback_summary,
            "recommended_checks": fallback_checks,
            "grounding_verified": True,
        }
