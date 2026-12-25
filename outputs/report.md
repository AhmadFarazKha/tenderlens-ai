# TenderLens AI — measured report (SYNTHETIC tenders)

Seed 20261225, 40 synthetic tenders ({'construction': 10, 'it_services': 10, 'logistics': 10, 'medical_supplies': 10}), each paired with a synthetic bidder profile. No real tender, buyer, or company.

## Field-level extraction (vs ground-truth labels)

| Field | Precision | Recall | F1 | TP | FP | FN |
|---|---|---|---|---|---|---|
| bid_security_pct | 1.000 | 1.000 | 1.000 | 40 | 0 | 0 |
| estimated_value_million | 1.000 | 1.000 | 1.000 | 40 | 0 | 0 |
| min_experience_years | 1.000 | 1.000 | 1.000 | 40 | 0 | 0 |
| min_turnover_million | 1.000 | 1.000 | 1.000 | 40 | 0 | 0 |
| min_past_projects | 1.000 | 1.000 | 1.000 | 40 | 0 | 0 |
| technical_weight_pct | 1.000 | 1.000 | 1.000 | 40 | 0 | 0 |
| financial_weight_pct | 1.000 | 1.000 | 1.000 | 40 | 0 | 0 |
| liquidated_damages_pct_per_day | 1.000 | 1.000 | 1.000 | 40 | 0 | 0 |
| required_documents | 1.000 | 0.925 | 0.961 | 285 | 0 | 23 |
| required_certifications | 1.000 | 1.000 | 1.000 | 75 | 0 | 0 |
| deadline | 1.000 | 1.000 | 1.000 | 40 | 0 | 0 |
| **overall** | **1.000** | **0.969** | **0.984** | 720 | 0 | 23 |

- Deadline exact-match: **100.0%** (40/40)
- Compliance verdict accuracy: **97.5%** (39/40 pairs)
- Recommendation distribution: {'CONDITIONAL': 12, 'GO': 6, 'NO-GO': 22}
- Confusion (truth->predicted): {'CONDITIONAL->CONDITIONAL': 12, 'CONDITIONAL->GO': 1, 'GO->GO': 5, 'NO-GO->NO-GO': 22}
- Mean disqualification-risk by verdict: {'CONDITIONAL': 8.1, 'GO': 0.0, 'NO-GO': 63.8}
- Gaps caught before submission: {'hard_gap': 45, 'document_gap': 60, 'verify': 10}
- Extraction latency: 4.09 ms/document
