"""CLI: `python -m tenderlens demo` (full synthetic evaluation),
`analyze` (one tender file + bidder JSON -> compliance matrix),
`serve` (stdlib web dashboard + JSON API)."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from .app import render_dashboard, serve
from .comply import analyze
from .dataset import generate_bidders, generate_tenders
from .evaluate import evaluate
from .visualize import cli_capture, extraction_chart, gaps_chart, verdict_chart

ROOT = Path(__file__).resolve().parent.parent
OUTPUTS = ROOT / "outputs"
SEED = 20261225


def run_demo(out_dir: Path = OUTPUTS, seed: int = SEED) -> dict:
    out_dir.mkdir(parents=True, exist_ok=True)
    result = evaluate(seed=seed, n=40)
    sample = result.pop("sample")
    overall = result["overall"]

    report = {
        "project": "TenderLens AI",
        "data": "SYNTHETIC seeded tender documents and bidder profiles "
                "(40 tenders across IT services, construction, medical "
                "supplies, logistics; no real tender, buyer, or company)",
        "seed": seed,
        **result,
        "sample_tender_id": sample["tender_id"] if sample else None,
        "sample_recommendation":
            sample["compliance"]["recommendation"] if sample else None,
    }
    (out_dir / "measured.json").write_text(json.dumps(report, indent=2))
    (out_dir / "report.json").write_text(json.dumps(report, indent=2))

    lines = [
        "$ python scripts/run_demo.py",
        f"TenderLens AI - {result['tenders']} synthetic tenders "
        f"(IT / construction / medical / logistics)",
        f"  extraction F1 {overall['f1']:.3f}  "
        f"(precision {overall['precision']:.3f}, "
        f"recall {overall['recall']:.3f})",
        f"  deadline exact-match "
        f"{result['deadline_exact_match_rate']:.1%}  "
        f"({result['deadline_exact']}/{result['tenders']})",
        f"  verdict accuracy {result['verdict_accuracy']:.1%}  "
        f"({result['verdict_correct']}/{result['tenders']} pairs)  "
        f"{result['verdict_distribution']}",
        f"  gaps caught: {result['gaps_caught']['hard_gap']} hard, "
        f"{result['gaps_caught']['document_gap']} missing documents, "
        f"{result['gaps_caught']['verify']} verify",
        f"  extraction {result['extraction_ms_per_document']:.2f} "
        f"ms/document",
        "  Completed successfully - outputs/measured.json + charts",
    ]
    extraction_chart(result["field_metrics"]).save(
        out_dir / "extraction_chart.png")
    verdict_chart(result).save(out_dir / "verdict_chart.png")
    gaps_chart(result).save(out_dir / "gaps_chart.png")
    cli_capture(lines).save(out_dir / "cli_output.png")

    md = [
        "# TenderLens AI — measured report (SYNTHETIC tenders)",
        "",
        f"Seed {seed}, {result['tenders']} synthetic tenders "
        f"({result['sector_counts']}), each paired with a synthetic "
        "bidder profile. No real tender, buyer, or company.",
        "",
        "## Field-level extraction (vs ground-truth labels)",
        "",
        "| Field | Precision | Recall | F1 | TP | FP | FN |",
        "|---|---|---|---|---|---|---|",
    ]
    for field, m in result["field_metrics"].items():
        md.append(f"| {field} | {m['precision']:.3f} | {m['recall']:.3f} "
                  f"| {m['f1']:.3f} | {m['tp']} | {m['fp']} | {m['fn']} |")
    md += [
        f"| **overall** | **{overall['precision']:.3f}** | "
        f"**{overall['recall']:.3f}** | **{overall['f1']:.3f}** | "
        f"{overall['tp']} | {overall['fp']} | {overall['fn']} |",
        "",
        f"- Deadline exact-match: "
        f"**{result['deadline_exact_match_rate']:.1%}** "
        f"({result['deadline_exact']}/{result['tenders']})",
        f"- Compliance verdict accuracy: "
        f"**{result['verdict_accuracy']:.1%}** "
        f"({result['verdict_correct']}/{result['tenders']} pairs)",
        f"- Recommendation distribution: {result['verdict_distribution']}",
        f"- Confusion (truth->predicted): {result['verdict_confusion']}",
        f"- Mean disqualification-risk by verdict: "
        f"{result['mean_risk_by_verdict']}",
        f"- Gaps caught before submission: {result['gaps_caught']}",
        f"- Extraction latency: "
        f"{result['extraction_ms_per_document']:.2f} ms/document",
    ]
    (out_dir / "report.md").write_text("\n".join(md) + "\n")

    if sample:
        dashboard = render_dashboard(
            {"requirements": sample["requirements"],
             "compliance": sample["compliance"]}, metrics=result)
        (out_dir / "report.html").write_text(dashboard)

    for line in lines:
        print(line)
    return report


def analyze_file(tender_path: str, bidder_path: str | None) -> dict:
    text = Path(tender_path).read_text(encoding="utf-8")
    bidder = (json.loads(Path(bidder_path).read_text(encoding="utf-8"))
              if bidder_path else generate_bidders()[0])
    result = analyze(text, bidder)
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return result


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="tenderlens")
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("demo", help="run the full synthetic evaluation")
    p = sub.add_parser("analyze", help="analyze one tender text file")
    p.add_argument("tender_file")
    p.add_argument("--bidder", help="bidder profile JSON file")
    p = sub.add_parser("serve", help="serve dashboard + JSON API")
    p.add_argument("--host", default="127.0.0.1")
    p.add_argument("--port", type=int, default=8765)
    args = parser.parse_args(argv)
    if args.cmd == "demo":
        run_demo()
    elif args.cmd == "analyze":
        analyze_file(args.tender_file, args.bidder)
    else:
        serve(args.host, args.port)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
