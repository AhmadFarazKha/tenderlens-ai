"""Evaluation against ground-truth labels embedded at generation:
field-level precision/recall/F1 per field type, deadline exact-match
rate, compliance-verdict accuracy on seeded bidder/tender pairs,
and extraction latency per document."""
from __future__ import annotations

import time
from collections import Counter

from .comply import assess
from .dataset import generate_bidders, generate_tenders, ground_truth_verdict
from .extract import extract_requirements

SCALAR_FIELDS = ["bid_security_pct", "estimated_value_million",
                 "min_experience_years", "min_turnover_million",
                 "min_past_projects", "technical_weight_pct",
                 "financial_weight_pct",
                 "liquidated_damages_pct_per_day"]
SET_FIELDS = ["required_documents", "required_certifications"]


def _close(a, b) -> bool:
    if a is None or b is None:
        return a is b
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return abs(float(a) - float(b)) < 1e-9
    return a == b


def _prf(tp: int, fp: int, fn: int) -> dict:
    precision = tp / (tp + fp) if tp + fp else 1.0
    recall = tp / (tp + fn) if tp + fn else 1.0
    f1 = (2 * precision * recall / (precision + recall)
          if precision + recall else 0.0)
    return {"tp": tp, "fp": fp, "fn": fn,
            "precision": round(precision, 4),
            "recall": round(recall, 4), "f1": round(f1, 4)}


def evaluate(seed: int = 20261225, n: int = 40) -> dict:
    tenders = generate_tenders(seed=seed, n=n)
    bidders = generate_bidders(seed=seed, n=n)

    counts = {f: [0, 0, 0] for f in SCALAR_FIELDS + SET_FIELDS + ["deadline"]}
    deadline_exact = 0
    verdict_correct = 0
    verdict_confusion: Counter = Counter()
    verdict_distribution: Counter = Counter()
    risk_by_verdict: dict[str, list[float]] = {}
    sector_counts: Counter = Counter()
    gaps_caught = {"hard_gap": 0, "document_gap": 0, "verify": 0}
    sample = None

    t0 = time.perf_counter()
    extractions = [extract_requirements(t["text"]) for t in tenders]
    extract_ms = (time.perf_counter() - t0) * 1000

    for tender, bidder, extracted in zip(tenders, bidders, extractions):
        gt = tender["ground_truth"]
        sector_counts[tender["sector"]] += 1

        if extracted["deadline"] == gt["deadline"]:
            deadline_exact += 1
            counts["deadline"][0] += 1
        else:
            counts["deadline"][1 if extracted["deadline"] else 2] += 1
            if extracted["deadline"]:
                counts["deadline"][2] += 1

        for field in SCALAR_FIELDS:
            got, want = extracted.get(field), gt.get(field)
            if _close(got, want):
                counts[field][0] += 1
            else:
                if got is not None:
                    counts[field][1] += 1
                counts[field][2] += 1
        for field in SET_FIELDS:
            got, want = set(extracted.get(field) or []), set(gt[field])
            counts[field][0] += len(got & want)
            counts[field][1] += len(got - want)
            counts[field][2] += len(want - got)

        compliance = assess(extracted, bidder)
        truth = ground_truth_verdict(gt, bidder)
        predicted = compliance["recommendation"]
        verdict_distribution[predicted] += 1
        verdict_confusion[f"{truth}->{predicted}"] += 1
        if predicted == truth:
            verdict_correct += 1
        risk_by_verdict.setdefault(predicted, []).append(
            compliance["disqualification_risk_score"])
        gaps_caught["hard_gap"] += compliance["counts"]["hard_gap"]
        gaps_caught["document_gap"] += compliance["counts"]["document_gap"]
        gaps_caught["verify"] += compliance["counts"]["verify_actionable"]
        if sample is None and predicted == "CONDITIONAL" \
                and compliance["missing_documents"]:
            sample = {"tender_id": tender["id"], "sector": tender["sector"],
                      "buyer": tender["buyer"], "subject": tender["subject"],
                      "bidder": bidder, "requirements": extracted,
                      "compliance": compliance}

    field_metrics = {f: _prf(*counts[f]) for f in counts}
    overall_tp = sum(c[0] for c in counts.values())
    overall_fp = sum(c[1] for c in counts.values())
    overall_fn = sum(c[2] for c in counts.values())

    return {
        "tenders": len(tenders),
        "sector_counts": dict(sorted(sector_counts.items())),
        "field_metrics": field_metrics,
        "overall": _prf(overall_tp, overall_fp, overall_fn),
        "deadline_exact_match_rate": round(deadline_exact / len(tenders), 4),
        "deadline_exact": deadline_exact,
        "verdict_accuracy": round(verdict_correct / len(tenders), 4),
        "verdict_correct": verdict_correct,
        "verdict_distribution": dict(sorted(verdict_distribution.items())),
        "verdict_confusion": dict(sorted(verdict_confusion.items())),
        "mean_risk_by_verdict": {
            k: round(sum(v) / len(v), 1)
            for k, v in sorted(risk_by_verdict.items())},
        "gaps_caught": gaps_caught,
        "extraction_ms_per_document": round(extract_ms / len(tenders), 3),
        "sample": sample,
    }
