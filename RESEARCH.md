# TenderLens AI — research & uniqueness note

Protocol: `RESEARCH-UNIQUENESS-PROTOCOL.md` (evidence first, no
"nobody can build this" claims). Caveat: competitor rows below are
the well-known prior-art categories for tender/proposal tooling,
described generically from established knowledge of the field; no
live market search was run for this build, so treat demand/gap
scores as reasoned estimates, not audited market data.

## Demand

Public and large-private procurement in Pakistan (PPRA-style
notices) and the Gulf runs on documents exactly like the ones
modelled here: eligibility thresholds, document checklists, bid
security, evaluation weights, liquidated damages. SME bid teams
lose at the responsiveness check — a missing affidavit or a
turnover shortfall — after spending the proposal effort. A tool
that turns a tender into an auditable compliance matrix with a
go/no-go call in milliseconds, before the team-week is spent, is a
standing pain with a clear buyer: the bid manager. Document AI /
information extraction with evidence grounding is also a recurring
AI-engineer hiring theme, and the Pakistan/Gulf SME angle (NTN,
SECP-style documents, PEC/DRAP licences, CDR bid security) is the
local edge generic tools do not model.

## Competitors / prior art
| Tool / category | What it does well | Where it stops for this use |
|---|---|---|
| Tender aggregators / alert portals | Finding notices, deadline alerts, document downloads | Stop at discovery: no eligibility extraction, no bidder-profile matching, no go/no-go |
| Proposal/RFP response software (content libraries, AI drafting) | Reusing past answers, drafting response sections | Assumes you already decided to bid; compliance checking is manual or a checklist template, not extracted from the tender |
| Generic document-AI / LLM chat over a PDF | Flexible Q&A, summaries | Unscored, evidence quotes optional, distractors (pre-bid date, performance guarantee) answered confidently wrong; no PASS/GAP/VERIFY contract |
| Manual compliance matrix (spreadsheet) | Exactly the right artefact | Hours per tender, error-prone, no urgency/risk scoring, depends on who read the document |
| **TenderLens AI** | Distractor-aware extraction with evidence quotes, PASS/GAP/VERIFY matrix vs bidder profile, missing-document urgency, published risk weights, GO/CONDITIONAL/NO-GO with reasons, CLI + web dashboard + JSON API, field-level P/R/F1 and verdict accuracy vs embedded ground truth, 41 tests | Synthetic template tenders only; rule extractor misses uncovered synonyms (document recall 0.925, published); no PDF/OCR or corrigendum handling yet |

Gap statement: no small, dependency-light tool was identified that
combines Pakistan/Gulf-flavoured tender requirement extraction,
bidder-profile compliance matching with VERIFY as a first-class
answer, urgency/risk scoring, and a published ground-truth
evaluation together; aggregators stop at discovery and proposal
tools start after the bid decision.

## Scorecard (/100)
| Criterion | Score | Justification |
|---|---|---|
| Demand evidence /25 | 21 | Responsiveness rejection is a real, expensive SME failure mode in Pakistan/Gulf procurement; bid/no-bid discipline is a known bid-management practice this automates |
| Gap vs existing tools /25 | 17 | Named prior art above; gap is the extraction+matching+scored-verdict package with local document/licence vocabulary, not a new extraction theory |
| Real integration depth /20 | 16 | Real extractor/compliance engine + CLI + stdlib web dashboard + JSON API with handler-level tests; no PDF/OCR ingestion or document store yet |
| Measured proof /20 | 16 | Extraction F1 0.984 (P 1.000/R 0.969), deadline 40/40, verdict accuracy 97.5% with the one error published, gaps caught counted; synthetic templates cap this |
| Ahmad-edge fit /10 | 9 | Full-stack AI + document AI + Pakistan/Gulf market knowledge (NTN/PEC/DRAP/CDR vocabulary) |
| **Total** | **79** | Ships (>=70); honestly below the 85 flagship bar because evaluation is on synthetic templates — labelled real tender PDFs with corrigenda are what would earn the remaining points |

## Reviewer attacks, answered
- "You generated the tenders your extractor reads." -> Yes, and it
  is stated everywhere. Mitigations that keep it honest: phrasing
  variation across four date formats and three money formats,
  deliberate distractors (pre-bid date, performance guarantee,
  warranty years, bid-validity days), uncovered synonyms that cost
  real recall (documents 0.925), and the one verdict error they
  caused published in the report. The harness re-scores unchanged
  on labelled real documents.
- "Precision 1.000 is suspicious." -> It is the design choice:
  the extractor only fires on explicit patterns, so it misses
  (23 FN) rather than invents (0 FP). For compliance, a false
  requirement wastes effort and a missed one risks rejection —
  both are published per field so the trade is visible.
- "NO-GO for 22 of 40 — the tool just says no." -> That is the
  measured reality of sector-specialised SMEs against random
  tenders, and the value: 45 hard gaps found in milliseconds
  instead of after a proposal. GO 6 / CONDITIONAL 12 still get a
  full matrix and fix list.
- "Rules will not survive real tender language." -> Partly true and
  stated as the top limitation. The evidence-quote contract and
  scoring harness are the durable parts; an LLM extractor can be
  swapped in behind them and must beat F1 0.984 / verdict 97.5%
  on the same labels to ship.
- "Risk score weights are made up." -> Published heuristics in
  `tenderlens/comply.py`, ordered sensibly (mean risk GO 0.0 <
  CONDITIONAL 8.1 < NO-GO 63.8) and labelled as not fitted to
  historical rejections.
