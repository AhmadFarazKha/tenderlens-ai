"""Seeded SYNTHETIC tender/RFP documents + bidder profiles.

No real tender, buyer, or company is included. Every document is
generated from templates with ground-truth labels embedded at
generation time, so extraction can be scored field by field.
Phrasing varies deliberately (date formats, money formats, document
synonyms) and each document carries distractors — a pre-bid meeting
date that is not the deadline, a performance guarantee that is not
bid security, a warranty period that is not required experience —
so a naive keyword grabber scores badly and a careful extractor
has something real to prove.
"""
from __future__ import annotations

import random
from datetime import date, timedelta

REFERENCE_DATE = date(2026, 12, 25)

SECTORS = {
    "it_services": {
        "buyers": ["Provincial IT Board", "Federal Digital Services Authority",
                   "University IT Directorate", "Municipal Smart-City Cell",
                   "Gulf Health Authority (IT Wing)"],
        "subjects": ["managed helpdesk and network support services",
                     "design and deployment of a records-management system",
                     "cloud migration and managed hosting services",
                     "supply and integration of campus Wi-Fi infrastructure",
                     "development of a citizen services mobile application"],
        "certs": ["ISO 9001", "ISO 27001"],
        "docs": ["company profile", "audited financial statements",
                 "tax registration certificate", "bank statement",
                 "past project completion certificates",
                 "technical proposal", "financial proposal",
                 "authorization letter"],
    },
    "construction": {
        "buyers": ["District Works Department", "Provincial Highways Authority",
                   "Municipal Infrastructure Wing", "Housing Society Development Board",
                   "Gulf Facilities Management Company"],
        "subjects": ["rehabilitation of a district road section",
                     "construction of a primary school block",
                     "drainage and sewerage improvement works",
                     "renovation of an office complex and parking area",
                     "construction of a boundary wall and guard rooms"],
        "certs": ["PEC licence", "ISO 9001", "ISO 14001"],
        "docs": ["company profile", "audited financial statements",
                 "tax registration certificate", "bank statement",
                 "past project completion certificates",
                 "equipment ownership list", "technical proposal",
                 "financial proposal"],
    },
    "medical_supplies": {
        "buyers": ["Teaching Hospital Procurement Cell",
                   "Provincial Health Procurement Authority",
                   "District Health Office", "Private Hospital Group (Supply Chain)",
                   "Gulf Medical City Procurement"],
        "subjects": ["supply of surgical consumables for one year",
                     "supply of laboratory reagents and kits",
                     "supply of patient monitors and accessories",
                     "supply of pharmaceuticals under framework contract",
                     "supply of dental equipment and materials"],
        "certs": ["DRAP licence", "ISO 9001", "ISO 13485"],
        "docs": ["company profile", "audited financial statements",
                 "tax registration certificate", "bank statement",
                 "product registration certificates",
                 "manufacturer authorization letter",
                 "technical proposal", "financial proposal"],
    },
    "logistics": {
        "buyers": ["Provincial Food Department", "Relief Logistics Directorate",
                   "University Transport Office", "E-commerce Fulfilment Operator",
                   "Gulf Port Services Company"],
        "subjects": ["transportation of wheat stocks between depots",
                     "last-mile delivery services for one year",
                     "vehicle hiring services with drivers",
                     "warehousing and cold-chain distribution services",
                     "courier and document delivery services"],
        "certs": ["ISO 9001", "ISO 39001"],
        "docs": ["company profile", "audited financial statements",
                 "tax registration certificate", "bank statement",
                 "vehicle registration documents", "insurance certificates",
                 "technical proposal", "financial proposal"],
    },
}

# Canonical document -> surface forms used in generated text. The
# extractor knows most, not all: "income-tax returns" and
# "letter of authorisation" style variants are the honest misses.
DOC_SURFACES = {
    "company profile": ["company profile", "firm profile"],
    "audited financial statements": ["audited financial statements",
                                     "audited accounts for the last three years"],
    "tax registration certificate": ["tax registration certificate (NTN)",
                                     "NTN certificate",
                                     "income-tax returns for the last two years"],
    "bank statement": ["bank statement for the last six months",
                       "latest bank statement"],
    "past project completion certificates": [
        "past project completion certificates",
        "completion certificates of similar projects"],
    "technical proposal": ["technical proposal in a sealed envelope",
                           "sealed technical proposal"],
    "financial proposal": ["financial proposal in a separate sealed envelope",
                           "sealed financial proposal"],
    "authorization letter": ["authorization letter from the manufacturer",
                            "letter of authorisation"],
    "equipment ownership list": ["list of owned equipment with registration numbers",
                                 "equipment ownership list"],
    "product registration certificates": ["product registration certificates",
                                          "DRAP product registration copies"],
    "manufacturer authorization letter": ["manufacturer authorization letter",
                                          "letter of authorisation from the manufacturer"],
    "vehicle registration documents": ["vehicle registration documents",
                                       "copies of vehicle registration books"],
    "insurance certificates": ["insurance certificates for the fleet",
                               "valid insurance certificates"],
    "affidavit": ["affidavit on stamp paper that the firm is not blacklisted",
                  "non-blacklisting affidavit"],
    "bid security instrument": ["bid security in the form of a CDR",
                                "earnest money deposit receipt"],
}

CERT_SURFACES = {
    "ISO 9001": ["ISO 9001 certification", "ISO 9001:2015 certified"],
    "ISO 27001": ["ISO 27001 certification", "ISO/IEC 27001 certified"],
    "ISO 14001": ["ISO 14001 certification"],
    "ISO 13485": ["ISO 13485 certification"],
    "ISO 39001": ["ISO 39001 certification"],
    "PEC licence": ["valid PEC licence in category C-4 or above",
                    "Pakistan Engineering Council (PEC) registration"],
    "DRAP licence": ["valid DRAP licence", "DRAP distribution licence"],
}

CURRENCIES = ["PKR", "PKR", "PKR", "AED", "SAR"]


def _fmt_date(rng: random.Random, d: date) -> str:
    style = rng.randrange(4)
    if style == 0:
        return d.strftime("%d %B %Y")            # 14 January 2027
    if style == 1:
        return d.strftime("%B %d, %Y")           # January 14, 2027
    if style == 2:
        return d.strftime("%d-%m-%Y")            # 14-01-2027
    return d.strftime("%d/%m/%Y")                # 14/01/2027


def _fmt_money(rng: random.Random, currency: str, millions: float) -> str:
    style = rng.randrange(3)
    if style == 0:
        return f"{currency} {millions:g} million"
    if style == 1:
        return f"{currency} {millions * 1_000_000:,.0f}"
    word = {"PKR": "Rs.", "AED": "AED", "SAR": "SAR"}[currency]
    return f"{word} {millions:g} million"


def generate_tenders(seed: int = 20261225, n: int = 40) -> list[dict]:
    """n synthetic tenders, evenly spread across the four sectors."""
    rng = random.Random(seed)
    sector_names = sorted(SECTORS)
    tenders = []
    for i in range(n):
        sector = sector_names[i % len(sector_names)]
        spec = SECTORS[sector]
        buyer = rng.choice(spec["buyers"])
        subject = rng.choice(spec["subjects"])
        currency = rng.choice(CURRENCIES)
        value_m = rng.choice([8, 12, 18, 25, 40, 60, 85, 120, 180, 250])
        deadline = REFERENCE_DATE + timedelta(days=rng.randint(9, 75))
        prebid = deadline - timedelta(days=rng.randint(5, 12))
        bid_security = rng.choice([1, 1.5, 2, 2, 2.5, 3, 5])
        performance = rng.choice([5, 10, 10])          # distractor %
        experience = rng.choice([2, 3, 3, 5, 5, 7])
        turnover_m = rng.choice([10, 20, 30, 50, 50, 75, 100])
        past_projects = rng.choice([1, 2, 2, 3, 3, 4])
        technical_w = rng.choice([60, 70, 70, 80])
        financial_w = 100 - technical_w
        ld_pct = rng.choice([0.05, 0.1, 0.1, 0.2])
        warranty_years = rng.choice([1, 2, 3])          # distractor years
        validity_days = rng.choice([60, 90, 120])       # distractor days

        docs = list(spec["docs"])
        rng.shuffle(docs)
        required_docs = sorted(docs[: rng.randint(5, 7)])
        if "affidavit" not in required_docs and rng.random() < 0.7:
            required_docs = sorted(required_docs + ["affidavit"])
        if rng.random() < 0.8:
            required_docs = sorted(required_docs + ["bid security instrument"])
        certs = sorted(rng.sample(spec["certs"],
                                  k=rng.randint(1, len(spec["certs"]))))

        def _cap(surface: str) -> str:
            return surface[:1].upper() + surface[1:]

        doc_lines = "\n".join(
            f"  {j + 1}. {_cap(rng.choice(DOC_SURFACES[d]))}"
            for j, d in enumerate(required_docs))
        cert_phrase = " and ".join(rng.choice(CERT_SURFACES[c]) for c in certs)

        deadline_phrase = rng.choice([
            f"Bids must be submitted no later than 11:00 AM on "
            f"{_fmt_date(rng, deadline)}.",
            f"The closing date for submission of bids is "
            f"{_fmt_date(rng, deadline)} at 11:30 AM.",
            f"Sealed bids shall reach this office on or before "
            f"{_fmt_date(rng, deadline)}.",
            f"Last date for bid submission: {_fmt_date(rng, deadline)}.",
        ])
        security_phrase = rng.choice([
            f"Bid security equal to {bid_security:g}% of the estimated "
            f"value must accompany each bid.",
            f"Each bidder shall furnish earnest money / bid security of "
            f"{bid_security:g}% of the bid value.",
            f"A bid security of {bid_security:g} percent of the estimated "
            f"cost is mandatory; bids without it will be rejected.",
        ])
        experience_phrase = rng.choice([
            f"The bidder must have at least {experience} years of relevant "
            f"experience in {sector.replace('_', ' ')}.",
            f"Minimum {experience} years' experience in similar assignments "
            f"is required.",
            f"Firms with less than {experience} years of experience in "
            f"similar work are not eligible.",
        ])
        turnover_phrase = rng.choice([
            f"Average annual turnover of at least "
            f"{_fmt_money(rng, currency, turnover_m)} over the last three "
            f"years is required.",
            f"The bidder's minimum annual turnover must be "
            f"{_fmt_money(rng, currency, turnover_m)}.",
            f"Firms must demonstrate annual turnover not less than "
            f"{_fmt_money(rng, currency, turnover_m)}.",
        ])
        projects_phrase = rng.choice([
            f"The bidder must have completed at least {past_projects} "
            f"similar projects during the last five years.",
            f"Evidence of {past_projects} or more completed assignments of "
            f"similar nature must be provided.",
            f"Minimum {past_projects} similar completed projects are required.",
        ])
        eval_phrase = rng.choice([
            f"Evaluation will be on a {technical_w}:{financial_w} basis "
            f"(technical:financial).",
            f"Technical proposals carry {technical_w}% weightage and "
            f"financial proposals {financial_w}% in the final evaluation.",
            f"Scoring: technical {technical_w} marks, financial "
            f"{financial_w} marks, out of 100.",
        ])
        ld_phrase = rng.choice([
            f"Liquidated damages of {ld_pct:g}% of the contract value per "
            f"day of delay shall apply, capped at 10%.",
            f"Delay penalty: {ld_pct:g}% per day of the contract price, "
            f"up to a maximum of 10%.",
        ])

        text = f"""TENDER NOTICE — SYNTHETIC DOCUMENT (no real buyer)
{buyer} invites sealed bids for {subject}.
Reference: SYN-{sector[:3].upper()}-{1000 + i}
Estimated value: {_fmt_money(rng, currency, value_m)}.
{deadline_phrase}
A pre-bid meeting will be held on {_fmt_date(rng, prebid)} at 10:00 AM; attendance is optional.
Bid validity shall be {validity_days} days from the closing date.
{security_phrase}
The successful bidder shall furnish a performance guarantee of {performance}% of the contract value within 14 days of award.
ELIGIBILITY CRITERIA
{experience_phrase}
{turnover_phrase}
{projects_phrase}
The bidder must hold {cert_phrase}.
REQUIRED DOCUMENTS
{doc_lines}
EVALUATION
{eval_phrase}
MANDATORY CLAUSES
{ld_phrase}
Warranty / defect-liability support of {warranty_years} years after delivery is mandatory.
Bids not meeting any mandatory requirement shall be declared non-responsive and rejected without evaluation.
The buyer reserves the right to reject any or all bids under the applicable procurement rules.
"""
        tenders.append({
            "id": f"SYN-{sector[:3].upper()}-{1000 + i}",
            "sector": sector,
            "buyer": buyer,
            "subject": subject,
            "text": text,
            "ground_truth": {
                "deadline": deadline.isoformat(),
                "currency": currency,
                "estimated_value_million": float(value_m),
                "bid_security_pct": float(bid_security),
                "min_experience_years": experience,
                "min_turnover_million": float(turnover_m),
                "min_past_projects": past_projects,
                "required_documents": required_docs,
                "required_certifications": certs,
                "technical_weight_pct": technical_w,
                "financial_weight_pct": financial_w,
                "liquidated_damages_pct_per_day": float(ld_pct),
            },
        })
    return tenders


def generate_bidders(seed: int = 20261225, n: int = 40) -> list[dict]:
    """Synthetic SME bidder profiles; some fields deliberately unknown
    (None) so the compliance engine must answer VERIFY, not guess."""
    rng = random.Random(seed + 7)
    all_docs = sorted(DOC_SURFACES)
    all_certs = sorted(CERT_SURFACES)
    bidders = []
    # Archetypes keep the verdict mix realistic: strong SMEs that
    # should bid, mid firms with fixable gaps, weak firms that
    # should not chase the tender at all.
    archetypes = {
        "strong": {"years": [6, 8, 10, 12], "turnover": [120, 180, 260, 320],
                   "projects": [4, 5, 6, 8], "doc_p": 0.96, "cert_p": 0.95},
        "mid": {"years": [4, 5, 6, 8], "turnover": [60, 90, 130, 180],
                "projects": [3, 4, 5], "doc_p": 0.84, "cert_p": 0.78},
        "weak": {"years": [1, 2, 3], "turnover": [5, 12, 25, 40],
                 "projects": [0, 1, 2], "doc_p": 0.45, "cert_p": 0.25},
    }
    for i in range(n):
        roll = rng.random()
        arch = archetypes["strong" if roll < 0.35
                          else "mid" if roll < 0.75 else "weak"]
        # Bidders specialise: each is paired (in evaluate) with a
        # tender from its own sector, holding that sector's usual
        # documents/certifications at the archetype rate.
        sector = sorted(SECTORS)[i % len(SECTORS)]
        sector_docs = set(SECTORS[sector]["docs"]) | {"affidavit",
                                                      "bid security instrument"}
        sector_certs = set(SECTORS[sector]["certs"])
        docs_on_hand = sorted(
            d for d in all_docs
            if rng.random() < (arch["doc_p"] if d in sector_docs else 0.5))
        certs = sorted(
            c for c in all_certs
            if rng.random() < (arch["cert_p"] if c in sector_certs else 0.15))
        bidders.append({
            "name": f"Synthetic Bidder {i + 1:02d} (Pvt) Ltd",
            "sector": sector,
            "years_experience": rng.choice(arch["years"]),
            "annual_turnover_million": float(rng.choice(arch["turnover"])),
            "past_similar_projects": rng.choice(arch["projects"]),
            "certifications": certs,
            "documents_on_hand": docs_on_hand,
            # Unknown fields force VERIFY verdicts.
            "turnover_verified": rng.random() > 0.15,
            "certifications_verified": rng.random() > 0.15,
        })
    return bidders


def ground_truth_verdict(gt: dict, bidder: dict) -> str:
    """True go/no-go from ground-truth requirements (the label the
    compliance engine is scored against). Hard eligibility gaps are
    NO-GO; missing documents / unverified items are CONDITIONAL
    (fixable before the deadline); everything clean is GO."""
    hard_gap = (
        bidder["years_experience"] < gt["min_experience_years"]
        or bidder["annual_turnover_million"] < gt["min_turnover_million"]
        or bidder["past_similar_projects"] < gt["min_past_projects"]
        or any(c not in bidder["certifications"]
               for c in gt["required_certifications"])
    )
    if hard_gap:
        return "NO-GO"
    missing_docs = [d for d in gt["required_documents"]
                    if d not in bidder["documents_on_hand"]]
    if missing_docs or not bidder["turnover_verified"] \
            or (gt["required_certifications"]
                and not bidder["certifications_verified"]):
        return "CONDITIONAL"
    return "GO"
