# TenderLens AI — tender text in, bid compliance matrix out

TenderLens AI reads a tender/RFP document and produces the sheet a
bid manager actually needs before spending weeks on a proposal:
every extracted requirement (deadline, bid security, eligibility
thresholds, required documents, certifications, evaluation weights,
liquidated damages) matched against the bidder's profile as
**PASS / GAP / VERIFY**, each row carrying the evidence quote from
the tender text, plus a missing-document checklist with
days-to-deadline urgency, a disqualification-risk score, and a
**GO / CONDITIONAL / NO-GO** recommendation with reasons. Gaps are
caught while they are still fixable — or the bid is correctly not
chased at all — instead of arriving as a non-responsive rejection.

> **Honest data statement.** All 40 tender documents and bidder
> profiles are **synthetic and seeded** (IT services, construction,
> medical supplies, logistics; no real tender, buyer, or company).
> Ground-truth labels are embedded at generation, so extraction and
> verdicts are scored exactly — but on template-generated text with
> deliberate phrasing variation and distractors, not on scanned
> real-world PPRA/Gulf tender PDFs. Numbers below are that
> measurement, stated with its limits.

## Problem

SME bidders in Pakistan and the Gulf lose tenders before evaluation
even starts: one missing affidavit, an expired certificate, turnover
just under the threshold, bid security arranged too late. The
requirements are buried in long documents where the pre-bid meeting
date looks like the deadline, the performance guarantee looks like
bid security, and warranty years look like required experience.
Reading carefully is the whole job — so TenderLens makes that read
structured, auditable, and scored.

## Method

1. **Extract** (transparent rules, `tenderlens/extract.py`): date
   parsing across four formats with distractor rejection (pre-bid
   meeting ≠ deadline), money parsing (`PKR 60 million`,
   `Rs. 25 million`, `PKR 40,000,000`, AED/SAR), percentages
   (bid security ≠ performance guarantee), eligibility thresholds
   (experience ≠ warranty years, turnover, past projects), required
   documents from the documents block, certifications, evaluation
   weights in three phrasings, liquidated damages. Every field
   carries its evidence sentence.
2. **Match** (`tenderlens/comply.py`): per-requirement PASS / GAP /
   VERIFY against the bidder profile (years, turnover,
   certifications, past projects, documents on hand). Unverified
   claims are VERIFY, never guessed PASS. Bid-security amount to
   arrange is computed from value × %.
3. **Decide**: hard eligibility gaps → NO-GO with reasons; missing
   documents / unverified items → CONDITIONAL with urgency from
   days-to-deadline; clean → GO. Disqualification-risk score
   0–100 with published weights (hard gap 30, missing document 8 ×
   urgency factor, unverified item 6).
4. **Serve** (`tenderlens/app.py`): stdlib `http.server` web app —
   dashboard at `/`, JSON API at `/api/analyze`, `/api/sample`,
   `/api/health`. Handler logic is a pure function, unit-tested
   without a live server.

## Architecture

```mermaid
flowchart LR
    A[Tender / RFP text] --> B[Extract: deadline, security, eligibility, documents, certs, weights]
    B --> C[Compliance matrix vs bidder profile]
    D[Bidder profile JSON] --> C
    C --> E[PASS / GAP / VERIFY + evidence quotes]
    E --> F[Missing-doc urgency + risk score + GO / CONDITIONAL / NO-GO]
    F --> G[CLI JSON]
    F --> H[Web dashboard + /api/analyze]
    I[40 synthetic tenders + ground truth] --> B
    F --> J[Field P/R/F1, deadline match, verdict accuracy]
```

## Screenshots (real run output)

![Extraction F1 by field](outputs/extraction_chart.png)

![Recommendation distribution](outputs/verdict_chart.png)

![Gaps caught before submission](outputs/gaps_chart.png)

![CLI demo output](outputs/cli_output.png)

The full dashboard for a sample CONDITIONAL case (eligibility
passes, two documents missing with time to fix them) is
`outputs/report.html`.

## Measured results (synthetic, seed 20261225)

40 synthetic tenders (10 per sector), each paired with a synthetic
sector-specialised bidder profile.

| Metric | Result |
|---|---|
| Overall extraction precision / recall / F1 | **1.000 / 0.969 / 0.984** (TP 720, FP 0, FN 23) |
| Required-documents F1 | 0.961 (P 1.000, R 0.925; 285 TP, 0 FP, 23 FN) |
| All other fields (deadline, security, value, experience, turnover, projects, weights, damages, certifications) | F1 1.000 each |
| Deadline exact-match | **100% (40/40)** — pre-bid dates never taken |
| Compliance verdict accuracy | **97.5% (39/40 pairs)** |
| Recommendations | GO 6, CONDITIONAL 12, NO-GO 22 |
| Mean disqualification-risk | GO 0.0, CONDITIONAL 8.1, NO-GO 63.8 |
| Gaps caught before submission | 45 hard eligibility, 60 missing documents, 10 verify items |
| Extraction latency | 2.20 ms/document on this run |

Stated plainly: the 23 extraction misses are all required-document
synonyms the extractor does not cover yet (British "letter of
authorisation", "income-tax returns" phrasing) — precision is 1.000
because it never invents a requirement, recall pays for the
uncovered phrasings. One of those misses flipped a CONDITIONAL pair
to GO; that single verdict error is published in
`outputs/report.md`, not averaged away. NO-GO being the largest
bucket is the point of the tool for SMEs: most random tenders
should not be chased, and finding that out in milliseconds beats
finding it out after a proposal team-week.

## Run it

Windows (PowerShell):

```powershell
git clone https://github.com/AhmadFarazKha/tenderlens-ai
cd tenderlens-ai
py -m pip install -r requirements.txt
py scripts\run_demo.py
py -m tenderlens analyze examples\sample_tender.txt --bidder examples\sample_bidder.json
py -m tenderlens serve --port 8765
py tests\run_tests.py
```

Linux / macOS:

```bash
git clone https://github.com/AhmadFarazKha/tenderlens-ai
cd tenderlens-ai
python3 -m pip install -r requirements.txt
python3 scripts/run_demo.py
python3 -m tenderlens analyze examples/sample_tender.txt --bidder examples/sample_bidder.json
python3 -m tenderlens serve --port 8765
python3 tests/run_tests.py
```

`run_demo.py` regenerates everything in `outputs/` (`measured.json`,
`report.json`, `report.md`, `report.html` dashboard, three charts,
`cli_output.png`). Pure Python stdlib + Pillow for charts; no API
keys, no network. 41 tests, also runnable under pytest. The web app
serves the dashboard at http://127.0.0.1:8765/ and accepts
`POST /api/analyze` with `{"tender_text": "...", "bidder": {...}}`.

## Limitations (stated, not hidden)

- Synthetic template-generated tenders: real PPRA/Gulf documents add
  scanned PDFs, tables, corrigenda/amendments, and clause
  cross-references this extractor does not handle yet. Field F1 on
  real documents will be lower; the harness is built to re-measure
  on labelled real samples.
- Rule-based extraction misses uncovered synonyms (measured above:
  document recall 0.925). A learned/LLM extractor behind the same
  evidence-quote contract is the upgrade path.
- The bidder profile is taken at face value except for the explicit
  verified flags; TenderLens does not check certificate expiry dates
  or document authenticity.
- Risk-score weights are published heuristics, not fitted to
  historical rejection outcomes.
- No pricing/win-probability model: this answers "can we compliantly
  bid, and what is missing", not "will we win".

## Roadmap

- PDF/table ingestion (digital PDFs first, OCR second) with
  corrigendum handling — deadline/security changes tracked as diffs.
- LLM-assisted extraction for uncovered phrasings, constrained to
  return evidence quotes, scored by this same harness.
- Certificate/document expiry tracking against the deadline, and a
  document-preparation timeline working backwards from submission.
- Win-probability and pricing layer once compliance is clean.

## Author

**Ahmad Faraz Khan** — Senior Full-Stack AI Engineer, Islamabad,
Pakistan. Open to AI Engineer / Document AI / Full-Stack AI roles —
remote worldwide, and in Islamabad, Rawalpindi and across Pakistan.

## License

MIT. Synthetic documents only; no real tender or company is included.
