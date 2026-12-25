"""Pillow-only charts + CLI capture. Every number drawn comes from
the real evaluation run passed in by the CLI."""
from __future__ import annotations

from PIL import Image, ImageDraw, ImageFont

_FONT_PATHS = ["/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
               "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"]
BG = (18, 22, 30)
TEXT = (240, 244, 248)
MUTED = (180, 190, 200)
GREEN = (74, 222, 128)
BLUE = (56, 189, 248)
AMBER = (251, 191, 36)
RED = (248, 113, 113)
PURPLE = (192, 132, 252)
TEAL = (45, 212, 191)

FIELD_LABELS = {
    "deadline": "deadline", "bid_security_pct": "bid security %",
    "estimated_value_million": "estimated value",
    "min_experience_years": "min experience",
    "min_turnover_million": "min turnover",
    "min_past_projects": "past projects",
    "required_documents": "required documents",
    "required_certifications": "certifications",
    "technical_weight_pct": "technical weight",
    "financial_weight_pct": "financial weight",
    "liquidated_damages_pct_per_day": "liquidated damages",
}


def font(size: int):
    for p in _FONT_PATHS:
        try:
            return ImageFont.truetype(p, size)
        except OSError:
            continue
    return ImageFont.load_default()


def _canvas(w=920, h=560, title=""):
    img = Image.new("RGB", (w, h), BG)
    d = ImageDraw.Draw(img)
    d.text((24, 16), title, fill=TEXT, font=font(19))
    return img, d


def extraction_chart(field_metrics: dict):
    """Field-level F1 per extracted field type (synthetic ground truth)."""
    img, d = _canvas(title="Extraction F1 by field type "
                           "(40 synthetic tenders, ground-truth labels)")
    rows = sorted(field_metrics.items(), key=lambda kv: kv[1]["f1"])
    for i, (field, m) in enumerate(rows):
        y = 64 + i * 42
        d.text((40, y), FIELD_LABELS.get(field, field),
               fill=TEXT, font=font(15))
        colour = GREEN if m["f1"] >= 0.98 else AMBER if m["f1"] >= 0.9 else RED
        d.rectangle([300, y, 300 + m["f1"] * 340, y + 22], fill=colour)
        d.text((310 + m["f1"] * 340, y),
               f"F1 {m['f1']:.3f}  P {m['precision']:.3f}  "
               f"R {m['recall']:.3f}", fill=colour, font=font(14))
    d.text((40, 522), "misses are published, not hidden: see "
                      "outputs/report.md for tp/fp/fn per field",
           fill=MUTED, font=font(14))
    return img


def verdict_chart(result: dict):
    """Go / conditional / no-go distribution + verdict accuracy."""
    img, d = _canvas(title="Bid recommendation per tender/bidder pair "
                           "(synthetic)")
    dist = result["verdict_distribution"]
    total = result["tenders"]
    colours = {"GO": GREEN, "CONDITIONAL": AMBER, "NO-GO": RED}
    for i, verdict in enumerate(("GO", "CONDITIONAL", "NO-GO")):
        n = dist.get(verdict, 0)
        y = 90 + i * 105
        d.text((40, y), verdict, fill=TEXT, font=font(18))
        d.rectangle([230, y, 230 + (n / total) * 480, y + 36],
                    fill=colours[verdict])
        mean_risk = result["mean_risk_by_verdict"].get(verdict, 0)
        d.text((240 + (n / total) * 480, y + 5),
               f"{n} ({n / total:.0%})", fill=colours[verdict],
               font=font(18))
        d.text((230, y + 46), f"mean disqualification-risk score "
                              f"{mean_risk:.1f} / 100",
               fill=MUTED, font=font(15))
    d.text((40, 522),
           f"verdict accuracy vs ground truth "
           f"{result['verdict_accuracy']:.1%} "
           f"({result['verdict_correct']}/{total} pairs)",
           fill=MUTED, font=font(14))
    return img


def gaps_chart(result: dict):
    """Gaps caught before submission, by kind — the success framing:
    every bar is a rejection reason found while it was still fixable
    or a bid correctly not chased."""
    img, d = _canvas(title="Gaps caught before submission "
                           "(40 synthetic tender/bidder pairs)")
    gaps = result["gaps_caught"]
    rows = [("hard eligibility gaps", gaps["hard_gap"], RED),
            ("missing documents", gaps["document_gap"], AMBER),
            ("items flagged VERIFY", gaps["verify"], BLUE)]
    peak = max(v for _, v, _ in rows) or 1
    for i, (label, value, colour) in enumerate(rows):
        y = 100 + i * 115
        d.text((40, y), label, fill=TEXT, font=font(17))
        d.rectangle([320, y, 320 + value / peak * 420, y + 36],
                    fill=colour)
        d.text((330 + value / peak * 420, y + 5), str(value),
               fill=colour, font=font(18))
    d.text((40, 522), "caught in the matrix, not in a rejection letter",
           fill=MUTED, font=font(14))
    return img


def cli_capture(lines: list, width: int = 1040):
    lh = 24
    img = Image.new("RGB", (width, lh * len(lines) + 36), (12, 15, 20))
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, width, 30], fill=(30, 36, 46))
    d.text((12, 6), "tenderlens — demo run (real output)",
           fill=(200, 210, 220), font=font(15))
    for i, line in enumerate(lines):
        colour = AMBER if line.startswith("$") else (215, 224, 232)
        d.text((14, 38 + i * lh), line, fill=colour, font=font(15))
    return img
