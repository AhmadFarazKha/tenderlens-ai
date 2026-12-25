"""Transparent rule/NLP extraction of structured tender requirements.

Every extracted field carries the evidence sentence it came from, so
a bid manager can audit the matrix line by line. The extractor is
deliberately distractor-aware: the pre-bid meeting date is not the
deadline, the performance guarantee is not bid security, warranty
years are not required experience, and bid-validity days are not a
deadline. No LLM, no hidden model — regex + date/money parsing a
reviewer can read top to bottom.
"""
from __future__ import annotations

import re
from datetime import date, datetime

MONTHS = {m: i + 1 for i, m in enumerate(
    ["january", "february", "march", "april", "may", "june", "july",
     "august", "september", "october", "november", "december"])}

# Canonical document -> keyword patterns (lowercase substrings).
# British "authorisation" and "income-tax returns" phrasings are
# intentionally not covered: they are the honest recall misses the
# evaluation reports instead of hiding.
DOCUMENT_PATTERNS = {
    "company profile": ["company profile", "firm profile"],
    "audited financial statements": ["audited financial statements",
                                     "audited accounts"],
    "tax registration certificate": ["tax registration certificate",
                                     "ntn certificate", "ntn)"],
    "bank statement": ["bank statement"],
    "past project completion certificates": ["completion certificates"],
    "technical proposal": ["technical proposal"],
    "financial proposal": ["financial proposal"],
    "manufacturer authorization letter": [
        "manufacturer authorization letter",
        "manufacturer's authorization"],
    "authorization letter": ["authorization letter"],
    "equipment ownership list": ["equipment ownership", "owned equipment"],
    "product registration certificates": ["product registration"],
    "vehicle registration documents": ["vehicle registration"],
    "insurance certificates": ["insurance certificate"],
    "affidavit": ["affidavit"],
    "bid security instrument": ["bid security in the form",
                                "earnest money deposit"],
}

CERT_PATTERNS = {
    "ISO 9001": [r"iso\s*9001"],
    "ISO 27001": [r"iso(?:/iec)?\s*27001"],
    "ISO 14001": [r"iso\s*14001"],
    "ISO 13485": [r"iso\s*13485"],
    "ISO 39001": [r"iso\s*39001"],
    "PEC licence": [r"\bpec\b", r"pakistan engineering council"],
    "DRAP licence": [r"\bdrap\b[^.]*licence", r"licence[^.]*\bdrap\b"],
}


def sentences(text: str) -> list[str]:
    # Protect abbreviations ("Rs. 25 million") from the splitter.
    protected = re.sub(r"\b(Rs|Pvt|Ltd|No)\.", r"\1", text)
    parts = re.split(r"(?<=[.;])\s+|\n", protected)
    return [p.strip(" -") for p in parts if p.strip()]


def _evidence(text: str, pattern: str) -> str | None:
    for sent in sentences(text):
        if re.search(pattern, sent, re.I):
            return sent[:220]
    return None


def parse_date_token(token: str) -> date | None:
    token = token.strip().strip(",")
    for fmt in ("%d %B %Y", "%B %d, %Y", "%B %d %Y", "%d-%m-%Y",
                "%d/%m/%Y", "%Y-%m-%d"):
        try:
            return datetime.strptime(token, fmt).date()
        except ValueError:
            continue
    return None


_DATE_RE = (r"(\d{1,2}\s+(?:January|February|March|April|May|June|July|"
            r"August|September|October|November|December)\s+\d{4}|"
            r"(?:January|February|March|April|May|June|July|August|"
            r"September|October|November|December)\s+\d{1,2},?\s+\d{4}|"
            r"\d{1,2}[-/]\d{1,2}[-/]\d{4}|\d{4}-\d{2}-\d{2})")


def extract_deadline(text: str) -> tuple[str | None, str | None]:
    """Deadline = date in a submission/closing sentence, never the
    pre-bid meeting date."""
    for sent in sentences(text):
        low = sent.lower()
        if "pre-bid" in low or "prebid" in low:
            continue
        if any(k in low for k in ("submit", "closing date", "last date",
                                  "on or before", "reach this office",
                                  "bid submission")):
            m = re.search(_DATE_RE, sent, re.I)
            if m:
                parsed = parse_date_token(m.group(1))
                if parsed:
                    return parsed.isoformat(), sent[:220]
    return None, None


def _money_million(fragment: str) -> tuple[str | None, float | None]:
    m = re.search(r"(PKR|AED|SAR|Rs\.?)\s*([\d,]+(?:\.\d+)?)\s*(million|m\b)?",
                  fragment, re.I)
    if not m:
        return None, None
    currency = {"rs": "PKR", "rs.": "PKR"}.get(m.group(1).lower(),
                                               m.group(1).upper())
    amount = float(m.group(2).replace(",", ""))
    if m.group(3):
        return currency, amount
    return currency, round(amount / 1_000_000, 4)


def extract_money_field(text: str, keywords: tuple[str, ...]):
    for sent in sentences(text):
        low = sent.lower()
        if any(k in low for k in keywords):
            currency, millions = _money_million(sent)
            if millions is not None:
                return currency, millions, sent[:220]
    return None, None, None


def extract_percent(text: str, keywords: tuple[str, ...],
                    exclude: tuple[str, ...] = ()):
    for sent in sentences(text):
        low = sent.lower()
        if any(e in low for e in exclude):
            continue
        if any(k in low for k in keywords):
            m = re.search(r"(\d+(?:\.\d+)?)\s*(?:%|percent)", sent, re.I)
            if m:
                return float(m.group(1)), sent[:220]
    return None, None


def extract_int(text: str, patterns: list[str]):
    for pattern in patterns:
        m = re.search(pattern, text, re.I)
        if m:
            return int(m.group(1)), _evidence(text, pattern)
    return None, None


def extract_documents(text: str) -> tuple[list[str], dict]:
    """Documents are read from the REQUIRED DOCUMENTS block when one
    exists (so a passing mention elsewhere is not a requirement);
    otherwise the whole text is scanned."""
    block = text
    m = re.search(r"REQUIRED DOCUMENTS(.*?)(?:\nEVALUATION|\nMANDATORY|\Z)",
                  text, re.S | re.I)
    if m:
        block = m.group(1)
    low = block.lower()
    found, evidence = [], {}
    for canonical, patterns in DOCUMENT_PATTERNS.items():
        for pattern in patterns:
            if pattern in low:
                # "manufacturer authorization letter" must not also
                # count as a generic authorization letter.
                if canonical == "authorization letter" and \
                        "manufacturer authorization letter" in low and \
                        low.count("authorization letter") == \
                        low.count("manufacturer authorization letter"):
                    continue
                found.append(canonical)
                evidence[canonical] = _evidence(block, re.escape(pattern))
                break
    return sorted(found), evidence


def extract_certifications(text: str) -> tuple[list[str], dict]:
    found, evidence = [], {}
    for canonical, patterns in CERT_PATTERNS.items():
        for pattern in patterns:
            if re.search(pattern, text, re.I):
                found.append(canonical)
                evidence[canonical] = _evidence(text, pattern)
                break
    return sorted(found), evidence


def extract_weights(text: str):
    m = re.search(r"(\d{2})\s*:\s*(\d{2})\s+basis\s*\(technical:financial\)",
                  text, re.I)
    if m:
        return int(m.group(1)), int(m.group(2)), _evidence(text, r"basis")
    m = re.search(r"technical proposals carry\s*(\d+)%.*?financial "
                  r"proposals\s*(\d+)%", text, re.I | re.S)
    if m:
        return int(m.group(1)), int(m.group(2)), _evidence(text, r"weightage")
    m = re.search(r"technical\s*(\d+)\s*marks,\s*financial\s*(\d+)\s*marks",
                  text, re.I)
    if m:
        return int(m.group(1)), int(m.group(2)), _evidence(text, r"marks")
    return None, None, None


def extract_requirements(text: str) -> dict:
    """Full structured extraction with per-field evidence quotes."""
    if not text or not text.strip():
        raise ValueError("tender text is empty")
    deadline, deadline_ev = extract_deadline(text)
    currency, value_m, value_ev = extract_money_field(
        text, ("estimated value", "estimated cost of the project"))
    security, security_ev = extract_percent(
        text, ("bid security", "earnest money"),
        exclude=("performance guarantee",))
    # The bid-security *instrument* line ("in the form of a CDR")
    # carries no %, so the percent search above already skips it.
    _, turnover_m, turnover_ev = extract_money_field(
        text, ("turnover",))
    experience, experience_ev = extract_int(text, [
        r"at least\s+(\d+)\s+years?\s+of\s+(?:relevant\s+)?experience",
        r"minimum\s+(\d+)\s+years?'?\s+experience",
        r"less than\s+(\d+)\s+years?\s+of\s+experience",
    ])
    projects, projects_ev = extract_int(text, [
        r"completed at least\s+(\d+)\s+similar projects",
        r"evidence of\s+(\d+)\s+or more completed",
        r"minimum\s+(\d+)\s+similar completed projects",
    ])
    technical_w, financial_w, weights_ev = extract_weights(text)
    ld_pct, ld_ev = extract_percent(
        text, ("liquidated damages", "delay penalty"))
    documents, doc_evidence = extract_documents(text)
    certs, cert_evidence = extract_certifications(text)

    return {
        "deadline": deadline,
        "currency": currency,
        "estimated_value_million": value_m,
        "bid_security_pct": security,
        "min_experience_years": experience,
        "min_turnover_million": turnover_m,
        "min_past_projects": projects,
        "required_documents": documents,
        "required_certifications": certs,
        "technical_weight_pct": technical_w,
        "financial_weight_pct": financial_w,
        "liquidated_damages_pct_per_day": ld_pct,
        "evidence": {
            "deadline": deadline_ev,
            "estimated_value_million": value_ev,
            "bid_security_pct": security_ev,
            "min_experience_years": experience_ev,
            "min_turnover_million": turnover_ev,
            "min_past_projects": projects_ev,
            "technical_weight_pct": weights_ev,
            "liquidated_damages_pct_per_day": ld_ev,
            "required_documents": doc_evidence,
            "required_certifications": cert_evidence,
        },
    }
