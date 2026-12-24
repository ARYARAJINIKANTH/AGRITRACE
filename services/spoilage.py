"""
AgriTrace — spoilage risk model (Phase 4).

This is a transparent RULE-BASED model (v1). It scores each harvest batch
0–100 using three explainable factors:

  1. Shelf life consumed  (0–50 pts) — days in storage vs expected shelf life
  2. Storage quality       (0–30 pts) — cold room is safest, open yard riskiest
  3. Quality grade         (0–20 pts) — grade C produce spoils faster

A machine-learning model (scikit-learn) can replace this function later
without changing the routes or database — the assessment is stored with
its factors (JSONB) so the two approaches stay comparable.

Risk levels:  low (<25) · medium (25–49) · high (50–74) · critical (75+)
"""

from datetime import date

# Storage types ranked from safest to riskiest (matched case-insensitively).
STORAGE_RISK = {
    "cold room": 0,
    "refrigerated": 0,
    "shade storage": 12,
    "dry shed": 15,
    "godown": 18,
    "open yard": 30,
}
DEFAULT_STORAGE_RISK = 20

GRADE_RISK = {"A": 0, "B": 10, "C": 20}
DEFAULT_GRADE_RISK = 10


def assess_spoilage(harvest, today=None):
    """
    Score one harvest record.

    `harvest` is a dict with keys: harvest_date (date), expected_shelf_life
    (int|None), typical_shelf_life_days (int|None), storage_type (str|None),
    quality_grade (str|None), status (str).

    Returns a dict: risk_score, risk_level, factors (dict), recommendation.
    """
    today = today or date.today()
    harvest_date = harvest["harvest_date"]
    days_in_storage = max((today - harvest_date).days, 0)

    shelf_life = harvest.get("expected_shelf_life") or harvest.get("typical_shelf_life_days") or 7
    pct_used = round(days_in_storage / shelf_life * 100, 1) if shelf_life else 0.0

    storage_type = (harvest.get("storage_type") or "").strip()
    storage_risk = STORAGE_RISK.get(storage_type.lower(), DEFAULT_STORAGE_RISK)

    grade = (harvest.get("quality_grade") or "").strip().upper()
    grade_risk = GRADE_RISK.get(grade, DEFAULT_GRADE_RISK)

    # Already-spoiled batches are maximum risk by definition.
    if harvest.get("status") == "spoiled":
        score = 100.0
    else:
        score = min(pct_used, 100) * 0.5 + storage_risk + grade_risk
        score = round(min(score, 100.0), 1)

    if score < 25:
        level = "low"
    elif score < 50:
        level = "medium"
    elif score < 75:
        level = "high"
    else:
        level = "critical"

    # Practical, beginner-friendly recommendation based on the top factor.
    if level == "low":
        recommendation = "Conditions look good. Continue routine checks."
    elif level == "medium":
        recommendation = "Monitor closely — consider selling or moving this batch soon."
    elif level == "high":
        recommendation = "Act soon: prioritise sale or transport to a buyer within 1–2 days."
    else:
        recommendation = "Urgent: sell at the best available price immediately or use for processing — spoilage is likely."

    factors = {
        "model": "rule-based-v1",
        "days_in_storage": days_in_storage,
        "shelf_life_days": shelf_life,
        "shelf_life_used_pct": pct_used,
        "storage_type": storage_type or "unknown",
        "storage_risk_points": storage_risk,
        "quality_grade": grade or "unknown",
        "grade_risk_points": grade_risk,
        "shelf_life_points": round(min(pct_used, 100) * 0.5, 1),
    }

    return {
        "risk_score": score,
        "risk_level": level,
        "factors": factors,
        "recommendation": recommendation,
    }
