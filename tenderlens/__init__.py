"""TenderLens AI — tender/RFP text in, bid compliance matrix out:
transparent requirement extraction, PASS/GAP/VERIFY per requirement
with evidence quotes, missing-document urgency, disqualification
risk, and a go/no-go call (synthetic-data evaluation; see README)."""
from .comply import analyze, assess
from .extract import extract_requirements

__version__ = "1.0.0"
__all__ = ["analyze", "assess", "extract_requirements", "__version__"]
