"""Bid compliance matrix: extracted requirements x bidder profile.

Per-requirement PASS / GAP / VERIFY with the evidence quote from the
tender, a missing-document checklist with days-to-deadline urgency,
a disqualification-risk score, and a go / conditional / no-go call
with reasons. VERIFY is a first-class answer: when the bidder
profile does not prove a claim (unverified turnover/certificates),
TenderLens says so instead of guessing PASS.
"""
from __future__ import annotations

from datetime import date

from .dataset import REFERENCE_DATE
from .extract import extract_requirements


def _row(requirement, required, bidder_value, status, evidence, note=""):
    return {"requirement": requirement, "required": required,
            "bidder": bidder_value, "status": status,
            "evidence": evidence, "note": note}


def _threshold_row(name, required, actual, evidence, unit, verified=True):
    if required is None:
        return _row(name, None, actual, "VERIFY", evidence,
                    "not found in tender text — confirm manually")
    if actual is None:
        return _row(name, required, None, "VERIFY", evidence,
                    "bidder profile does not state this")
    if actual >= required:
        if not verified:
            return _row(name, required, actual, "VERIFY", evidence,
                        f"meets {required:g}{unit} on paper but unverified")
        return _row(name, required, actual, "PASS", evidence,
                    f"{actual:g}{unit} >= {required:g}{unit}")
    return _row(name, required, actual, "GAP", evidence,
                f"{actual:g}{unit} < required {required:g}{unit}")


def urgency(days_left: int | None) -> str:
    if days_left is None:
        return "unknown"
    if days_left < 0:
        return "overdue"
    if days_left <= 7:
        return "critical"
    if days_left <= 14:
        return "high"
    if days_left <= 30:
        return "medium"
    return "low"


def assess(requirements: dict, bidder: dict,
           reference_date: date = REFERENCE_DATE) -> dict:
    ev = requirements.get("evidence", {})
    rows = [
        _threshold_row("Minimum experience (years)",
                       requirements.get("min_experience_years"),
                       bidder.get("years_experience"),
                       ev.get("min_experience_years"), " years"),
        _threshold_row("Minimum annual turnover (million)",
                       requirements.get("min_turnover_million"),
                       bidder.get("annual_turnover_million"),
                       ev.get("min_turnover_million"), "m",
                       verified=bidder.get("turnover_verified", True)),
        _threshold_row("Similar completed projects",
                       requirements.get("min_past_projects"),
                       bidder.get("past_similar_projects"),
                       ev.get("min_past_projects"), " projects"),
    ]

    bidder_certs = bidder.get("certifications") or []
    for cert in requirements.get("required_certifications", []):
        evidence = (ev.get("required_certifications") or {}).get(cert)
        if cert in bidder_certs:
            status = "PASS" if bidder.get("certifications_verified", True) \
                else "VERIFY"
            note = "held" if status == "PASS" else "held but unverified"
        else:
            status, note = "GAP", "not held — hard eligibility gap"
        rows.append(_row(f"Certification: {cert}", cert,
                         cert if cert in bidder_certs else "not held",
                         status, evidence, note))

    deadline = requirements.get("deadline")
    days_left = None
    if deadline:
        days_left = (date.fromisoformat(deadline) - reference_date).days
    doc_urgency = urgency(days_left)

    on_hand = set(bidder.get("documents_on_hand") or [])
    missing_documents = []
    for doc in requirements.get("required_documents", []):
        evidence = (ev.get("required_documents") or {}).get(doc)
        if doc in on_hand:
            rows.append(_row(f"Document: {doc}", doc, "on hand", "PASS",
                             evidence))
        else:
            rows.append(_row(f"Document: {doc}", doc, "missing", "GAP",
                             evidence,
                             f"prepare before deadline ({doc_urgency} urgency)"))
            missing_documents.append({
                "document": doc, "days_to_deadline": days_left,
                "urgency": doc_urgency, "evidence": evidence})

    # Financial exposure rows (informational, always VERIFY: only the
    # bidder's bank can confirm the instrument can be issued in time).
    value_m = requirements.get("estimated_value_million")
    security_pct = requirements.get("bid_security_pct")
    security_amount_m = None
    if value_m is not None and security_pct is not None:
        security_amount_m = round(value_m * security_pct / 100, 3)
        rows.append(_row(
            "Bid security instrument",
            f"{security_pct:g}% of estimated value",
            f"{requirements.get('currency') or ''} "
            f"{security_amount_m:g} million to arrange",
            "VERIFY", ev.get("bid_security_pct"),
            "confirm bank can issue CDR/guarantee before deadline"))
    if requirements.get("liquidated_damages_pct_per_day") is not None:
        rows.append(_row(
            "Liquidated damages exposure",
            f"{requirements['liquidated_damages_pct_per_day']:g}%/day",
            "delivery risk", "VERIFY",
            ev.get("liquidated_damages_pct_per_day"),
            "price delay risk into the bid"))

    hard_gaps = [r for r in rows if r["status"] == "GAP"
                 and not r["requirement"].startswith("Document:")]
    doc_gaps = [r for r in rows if r["status"] == "GAP"
                and r["requirement"].startswith("Document:")]
    verifies = [r for r in rows if r["status"] == "VERIFY"
                and not r["requirement"].startswith(
                    ("Bid security", "Liquidated"))]
    passes = [r for r in rows if r["status"] == "PASS"]

    # Disqualification-risk score 0..100, weights published here:
    # hard eligibility gap 30 each, missing document 8 each scaled
    # by urgency, unverified claim 6 each; capped at 100.
    urgency_factor = {"critical": 1.6, "high": 1.3, "medium": 1.0,
                      "low": 0.7, "overdue": 2.0, "unknown": 1.0}[doc_urgency]
    risk = min(100.0, round(
        30 * len(hard_gaps)
        + 8 * len(doc_gaps) * urgency_factor
        + 6 * len(verifies), 1))

    reasons = []
    if hard_gaps:
        verdict = "NO-GO"
        reasons += [f"hard gap: {r['requirement']} ({r['note']})"
                    for r in hard_gaps]
        reasons.append("bidding now risks rejection as non-responsive; "
                       "fix eligibility or skip this tender")
    elif doc_gaps or verifies:
        verdict = "CONDITIONAL"
        if doc_gaps:
            reasons.append(
                f"{len(doc_gaps)} missing document(s) with "
                f"{days_left} day(s) to deadline ({doc_urgency} urgency) "
                f"— caught now, still fixable")
        if verifies:
            reasons.append(f"{len(verifies)} item(s) to verify: "
                           + ", ".join(r["requirement"] for r in verifies))
    else:
        verdict = "GO"
        reasons.append("all extracted eligibility, certification and "
                       "document requirements pass")
    if days_left is not None and days_left < 0:
        verdict = "NO-GO"
        reasons.append("deadline has already passed")

    return {
        "bidder": bidder.get("name", "unnamed bidder"),
        "deadline": deadline,
        "days_to_deadline": days_left,
        "matrix": rows,
        "counts": {"PASS": len(passes),
                   "GAP": len(hard_gaps) + len(doc_gaps),
                   "hard_gap": len(hard_gaps),
                   "document_gap": len(doc_gaps),
                   "VERIFY": len([r for r in rows
                                  if r["status"] == "VERIFY"]),
                   "verify_actionable": len(verifies)},
        "missing_documents": missing_documents,
        "bid_security_amount_million": security_amount_m,
        "disqualification_risk_score": risk,
        "recommendation": verdict,
        "reasons": reasons,
    }


def analyze(tender_text: str, bidder: dict,
            reference_date: date = REFERENCE_DATE) -> dict:
    """Text in -> requirements + compliance matrix out."""
    requirements = extract_requirements(tender_text)
    result = assess(requirements, bidder, reference_date)
    return {"requirements": requirements, "compliance": result}
