"""TenderLens AI tests — extraction (incl. distractors), compliance
matrix, evaluation, web-app handler logic, charts, CLI demo."""
import json
from datetime import date
from pathlib import Path

from tenderlens.app import handle_request, render_dashboard, sample_analysis
from tenderlens.cli import run_demo
from tenderlens.comply import analyze, assess, urgency
from tenderlens.dataset import (generate_bidders, generate_tenders,
                                ground_truth_verdict)
from tenderlens.evaluate import evaluate
from tenderlens.extract import (extract_deadline, extract_documents,
                                extract_requirements, parse_date_token)
from tenderlens.visualize import (cli_capture, extraction_chart,
                                  gaps_chart, verdict_chart)

SAMPLE = """TENDER NOTICE — SYNTHETIC
Estimated value: PKR 60 million.
Bids must be submitted no later than 11:00 AM on 14 January 2027.
A pre-bid meeting will be held on 05 January 2027 at 10:00 AM.
Bid validity shall be 90 days from the closing date.
Bid security equal to 2% of the estimated value must accompany each bid.
The successful bidder shall furnish a performance guarantee of 10% of the contract value.
ELIGIBILITY CRITERIA
The bidder must have at least 5 years of relevant experience in it services.
Average annual turnover of at least PKR 50 million over the last three years is required.
The bidder must have completed at least 3 similar projects during the last five years.
The bidder must hold ISO 9001 certification and ISO/IEC 27001 certified.
REQUIRED DOCUMENTS
  1. Company profile
  2. Audited financial statements
  3. NTN certificate
  4. Sealed technical proposal
  5. Sealed financial proposal
EVALUATION
Evaluation will be on a 70:30 basis (technical:financial).
MANDATORY CLAUSES
Liquidated damages of 0.1% of the contract value per day of delay shall apply, capped at 10%.
Warranty support of 2 years after delivery is mandatory.
"""

STRONG_BIDDER = {
    "name": "Test Bidder (Pvt) Ltd", "years_experience": 8,
    "annual_turnover_million": 120.0, "past_similar_projects": 5,
    "certifications": ["ISO 9001", "ISO 27001"],
    "documents_on_hand": ["company profile",
                          "audited financial statements",
                          "tax registration certificate",
                          "technical proposal", "financial proposal"],
    "turnover_verified": True, "certifications_verified": True,
}


# --- dataset -------------------------------------------------------
def test_dataset_count_and_sectors():
    tenders = generate_tenders()
    assert len(tenders) == 40
    sectors = {t["sector"] for t in tenders}
    assert sectors == {"it_services", "construction",
                       "medical_supplies", "logistics"}
    for sector in sectors:
        assert sum(t["sector"] == sector for t in tenders) == 10


def test_dataset_deterministic():
    a, b = generate_tenders(seed=7), generate_tenders(seed=7)
    assert [t["text"] for t in a] == [t["text"] for t in b]


def test_dataset_labelled_synthetic():
    assert all("SYNTHETIC" in t["text"] for t in generate_tenders())


def test_bidders_generated():
    bidders = generate_bidders()
    assert len(bidders) == 40
    assert all("sector" in b for b in bidders)


# --- extraction ----------------------------------------------------
def test_extract_deadline_not_prebid():
    deadline, evidence = extract_deadline(SAMPLE)
    assert deadline == "2027-01-14"
    assert "submitted" in evidence


def test_parse_date_formats():
    assert parse_date_token("14 January 2027") == date(2027, 1, 14)
    assert parse_date_token("January 14, 2027") == date(2027, 1, 14)
    assert parse_date_token("14-01-2027") == date(2027, 1, 14)
    assert parse_date_token("14/01/2027") == date(2027, 1, 14)
    assert parse_date_token("not a date") is None


def test_extract_bid_security_not_performance_guarantee():
    assert extract_requirements(SAMPLE)["bid_security_pct"] == 2.0


def test_extract_experience_not_warranty():
    assert extract_requirements(SAMPLE)["min_experience_years"] == 5


def test_extract_money_fields():
    req = extract_requirements(SAMPLE)
    assert req["estimated_value_million"] == 60.0
    assert req["min_turnover_million"] == 50.0
    assert req["currency"] == "PKR"


def test_extract_money_rs_and_commas():
    text = ("Estimated value: Rs. 25 million.\n"
            "The bidder's minimum annual turnover must be "
            "PKR 40,000,000.\n"
            "Last date for bid submission: 01/03/2027.")
    req = extract_requirements(text)
    assert req["estimated_value_million"] == 25.0
    assert req["min_turnover_million"] == 40.0
    assert req["deadline"] == "2027-03-01"


def test_extract_past_projects():
    assert extract_requirements(SAMPLE)["min_past_projects"] == 3


def test_extract_weights_all_forms():
    assert extract_requirements(SAMPLE)["technical_weight_pct"] == 70
    text = ("Technical proposals carry 80% weightage and financial "
            "proposals 20% in the final evaluation.")
    req = extract_requirements(text)
    assert (req["technical_weight_pct"], req["financial_weight_pct"]) == (80, 20)
    text = "Scoring: technical 60 marks, financial 40 marks, out of 100."
    req = extract_requirements(text)
    assert (req["technical_weight_pct"], req["financial_weight_pct"]) == (60, 40)


def test_extract_liquidated_damages():
    assert extract_requirements(SAMPLE)["liquidated_damages_pct_per_day"] == 0.1


def test_extract_documents_and_certifications():
    req = extract_requirements(SAMPLE)
    assert "company profile" in req["required_documents"]
    assert "tax registration certificate" in req["required_documents"]
    assert req["required_certifications"] == ["ISO 27001", "ISO 9001"]


def test_manufacturer_letter_not_generic():
    docs, _ = extract_documents(
        "REQUIRED DOCUMENTS\n  1. Manufacturer authorization letter\n"
        "EVALUATION\nx")
    assert docs == ["manufacturer authorization letter"]


def test_evidence_quotes_present():
    req = extract_requirements(SAMPLE)
    assert req["evidence"]["deadline"]
    assert req["evidence"]["bid_security_pct"]
    assert req["evidence"]["required_documents"]["company profile"]


def test_extract_empty_raises():
    try:
        extract_requirements("   ")
    except ValueError:
        return
    raise AssertionError("empty text must raise")


def test_deadline_exact_on_generated():
    for tender in generate_tenders():
        req = extract_requirements(tender["text"])
        assert req["deadline"] == tender["ground_truth"]["deadline"]


# --- compliance ----------------------------------------------------
def test_strong_bidder_go():
    result = analyze(SAMPLE, STRONG_BIDDER)
    assert result["compliance"]["recommendation"] == "GO"
    assert result["compliance"]["disqualification_risk_score"] == 0.0


def test_hard_gap_no_go():
    bidder = dict(STRONG_BIDDER, years_experience=2)
    result = analyze(SAMPLE, bidder)
    assert result["compliance"]["recommendation"] == "NO-GO"
    assert result["compliance"]["counts"]["hard_gap"] >= 1


def test_missing_document_conditional():
    bidder = dict(STRONG_BIDDER,
                  documents_on_hand=["company profile"])
    result = analyze(SAMPLE, bidder)
    assert result["compliance"]["recommendation"] == "CONDITIONAL"
    assert len(result["compliance"]["missing_documents"]) == 4


def test_unverified_turnover_is_verify():
    bidder = dict(STRONG_BIDDER, turnover_verified=False)
    result = analyze(SAMPLE, bidder)
    rows = {r["requirement"]: r["status"]
            for r in result["compliance"]["matrix"]}
    assert rows["Minimum annual turnover (million)"] == "VERIFY"
    assert result["compliance"]["recommendation"] == "CONDITIONAL"


def test_missing_certification_gap():
    bidder = dict(STRONG_BIDDER, certifications=["ISO 9001"])
    result = analyze(SAMPLE, bidder)
    assert result["compliance"]["recommendation"] == "NO-GO"


def test_bid_security_amount():
    result = analyze(SAMPLE, STRONG_BIDDER)
    assert result["compliance"]["bid_security_amount_million"] == 1.2


def test_days_to_deadline_and_urgency():
    result = analyze(SAMPLE, STRONG_BIDDER)
    assert result["compliance"]["days_to_deadline"] == 20
    assert urgency(3) == "critical"
    assert urgency(10) == "high"
    assert urgency(20) == "medium"
    assert urgency(60) == "low"
    assert urgency(-1) == "overdue"
    assert urgency(None) == "unknown"


def test_risk_orders_by_severity():
    clean = analyze(SAMPLE, STRONG_BIDDER)["compliance"]
    weak = analyze(SAMPLE, dict(STRONG_BIDDER, years_experience=1,
                                documents_on_hand=[]))["compliance"]
    assert weak["disqualification_risk_score"] > \
        clean["disqualification_risk_score"]


def test_past_deadline_no_go():
    req = extract_requirements(SAMPLE)
    result = assess(req, STRONG_BIDDER, reference_date=date(2027, 2, 1))
    assert result["recommendation"] == "NO-GO"


def test_matrix_rows_have_status_and_evidence():
    result = analyze(SAMPLE, STRONG_BIDDER)
    for row in result["compliance"]["matrix"]:
        assert row["status"] in {"PASS", "GAP", "VERIFY"}


def test_ground_truth_verdict_logic():
    gt = generate_tenders()[0]["ground_truth"]
    perfect = {
        "years_experience": 99, "annual_turnover_million": 9999.0,
        "past_similar_projects": 99,
        "certifications": gt["required_certifications"],
        "documents_on_hand": gt["required_documents"],
        "turnover_verified": True, "certifications_verified": True}
    assert ground_truth_verdict(gt, perfect) == "GO"
    assert ground_truth_verdict(
        gt, dict(perfect, years_experience=0)) == "NO-GO"
    assert ground_truth_verdict(
        gt, dict(perfect, documents_on_hand=[])) == "CONDITIONAL"


# --- evaluation ----------------------------------------------------
def test_evaluate_metrics_sane():
    result = evaluate()
    assert result["tenders"] == 40
    assert 0.9 <= result["overall"]["f1"] <= 1.0
    assert result["deadline_exact_match_rate"] >= 0.95
    assert 0.8 <= result["verdict_accuracy"] <= 1.0
    assert result["extraction_ms_per_document"] > 0


def test_evaluate_field_metrics_complete():
    result = evaluate()
    for field in ("deadline", "bid_security_pct", "required_documents",
                  "required_certifications", "min_turnover_million"):
        m = result["field_metrics"][field]
        assert 0 <= m["precision"] <= 1 and 0 <= m["recall"] <= 1


def test_evaluate_sample_present():
    assert evaluate()["sample"]["compliance"]["recommendation"] == \
        "CONDITIONAL"


# --- web app handler logic (no live server) ------------------------
def test_app_dashboard_route():
    status, content_type, payload = handle_request("GET", "/")
    assert status == 200 and "text/html" in content_type
    assert b"TenderLens AI" in payload and b"synthetic" in payload.lower()


def test_app_health_route():
    status, _, payload = handle_request("GET", "/api/health")
    assert status == 200
    assert json.loads(payload)["status"] == "ok"


def test_app_sample_route():
    status, _, payload = handle_request("GET", "/api/sample")
    data = json.loads(payload)
    assert status == 200 and "compliance" in data and "requirements" in data


def test_app_analyze_route():
    body = json.dumps({"tender_text": SAMPLE,
                       "bidder": STRONG_BIDDER}).encode()
    status, _, payload = handle_request("POST", "/api/analyze", body)
    data = json.loads(payload)
    assert status == 200
    assert data["compliance"]["recommendation"] == "GO"


def test_app_analyze_rejects_bad_input():
    status, _, _ = handle_request("POST", "/api/analyze", b"not json")
    assert status == 400
    status, _, _ = handle_request(
        "POST", "/api/analyze", json.dumps({"bidder": {}}).encode())
    assert status == 400
    status, _, _ = handle_request(
        "POST", "/api/analyze",
        json.dumps({"tender_text": SAMPLE, "bidder": []}).encode())
    assert status == 400


def test_app_unknown_route_404():
    status, _, payload = handle_request("GET", "/nope")
    assert status == 404 and "error" in json.loads(payload)


def test_dashboard_renders_matrix():
    html = render_dashboard(sample_analysis(),
                            metrics=evaluate())
    assert "PASS" in html and "disqualification-risk" in html
    assert "Missing documents" in html


# --- charts + demo -------------------------------------------------
def test_charts_render():
    result = evaluate()
    for img in (extraction_chart(result["field_metrics"]),
                verdict_chart(result), gaps_chart(result),
                cli_capture(["$ demo", "ok"])):
        assert img.size[0] >= 900 and img.size[1] >= 80


def test_run_demo_writes_outputs(tmp_path):
    report = run_demo(out_dir=Path(tmp_path))
    for name in ("measured.json", "report.json", "report.md",
                 "report.html", "extraction_chart.png",
                 "verdict_chart.png", "gaps_chart.png", "cli_output.png"):
        assert (Path(tmp_path) / name).exists(), name
    measured = json.loads((Path(tmp_path) / "measured.json").read_text())
    assert measured["overall"]["f1"] == report["overall"]["f1"]
    assert "SYNTHETIC" in measured["data"]
