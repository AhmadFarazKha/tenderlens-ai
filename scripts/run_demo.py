"""Run the full TenderLens demo: 40 synthetic tenders -> extraction
scored vs ground truth + compliance verdicts -> outputs/
(measured.json, charts, report.html dashboard, report.md)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from tenderlens.cli import run_demo

if __name__ == "__main__":
    run_demo()
