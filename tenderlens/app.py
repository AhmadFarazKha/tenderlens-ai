"""Full-stack surface: a stdlib http.server web app.

`handle_request(method, path, body)` is pure handler logic — it
returns (status, content_type, payload) with no socket involved, so
tests exercise the real routes without starting a server. `serve()`
is the thin BaseHTTPRequestHandler adapter around it.

Routes:
  GET  /              dashboard (sample compliance matrix, synthetic)
  GET  /api/health    {"status": "ok", ...}
  GET  /api/sample    sample tender + bidder + analysis as JSON
  POST /api/analyze   {"tender_text": ..., "bidder": {...}} -> matrix
"""
from __future__ import annotations

import html
import json
from http.server import BaseHTTPRequestHandler, HTTPServer

from . import __version__
from .comply import analyze
from .dataset import generate_bidders, generate_tenders

STATUS_COLOURS = {"PASS": "#16a34a", "GAP": "#dc2626", "VERIFY": "#d97706"}
VERDICT_COLOURS = {"GO": "#16a34a", "CONDITIONAL": "#d97706",
                   "NO-GO": "#dc2626"}


def sample_analysis() -> dict:
    tender = generate_tenders()[0]
    bidder = generate_bidders()[0]
    result = analyze(tender["text"], bidder)
    return {"tender_id": tender["id"], "sector": tender["sector"],
            "buyer": tender["buyer"], "subject": tender["subject"],
            "tender_text": tender["text"], "bidder": bidder, **result}


def render_dashboard(analysis: dict, metrics: dict | None = None) -> str:
    """Web-UI-style dashboard: verdict banner, metric cards, and the
    full compliance matrix with evidence quotes."""
    compliance = analysis["compliance"]
    req = analysis["requirements"]
    verdict = compliance["recommendation"]
    rows = "".join(
        "<tr>"
        f"<td>{html.escape(str(r['requirement']))}</td>"
        f"<td>{html.escape(str(r['required']))}</td>"
        f"<td>{html.escape(str(r['bidder']))}</td>"
        f"<td><span class='badge' style='background:"
        f"{STATUS_COLOURS.get(r['status'], '#555')}'>{r['status']}</span></td>"
        f"<td class='evidence'>{html.escape(str(r['evidence'] or '—'))}</td>"
        "</tr>"
        for r in compliance["matrix"])
    missing = "".join(
        f"<li>{html.escape(m['document'])} — {m['days_to_deadline']} "
        f"day(s) to deadline, {html.escape(m['urgency'])} urgency</li>"
        for m in compliance["missing_documents"]) or "<li>none</li>"
    reasons = "".join(f"<li>{html.escape(r)}</li>"
                      for r in compliance["reasons"])
    metric_cards = ""
    if metrics:
        metric_cards = (
            "<section class='cards'>"
            f"<div class='card'><b>{metrics['overall']['f1']:.3f}</b>"
            "<span>extraction F1 (synthetic)</span></div>"
            f"<div class='card'><b>"
            f"{metrics['deadline_exact_match_rate']:.1%}</b>"
            "<span>deadline exact-match</span></div>"
            f"<div class='card'><b>{metrics['verdict_accuracy']:.1%}</b>"
            "<span>verdict accuracy</span></div>"
            f"<div class='card'><b>"
            f"{metrics['extraction_ms_per_document']:.2f} ms</b>"
            "<span>per document</span></div></section>")
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<title>TenderLens AI — bid compliance dashboard</title>
<style>
body{{font-family:system-ui,sans-serif;background:#0f172a;color:#e5e7eb;
margin:0;padding:28px}}
h1{{margin:0 0 4px}} .sub{{color:#94a3b8;margin-bottom:20px}}
.banner{{background:{VERDICT_COLOURS.get(verdict, '#334155')};color:#fff;
border-radius:12px;padding:16px 20px;font-size:20px;font-weight:700;
margin-bottom:18px}}
.cards{{display:flex;gap:14px;flex-wrap:wrap;margin-bottom:18px}}
.card{{background:#1e293b;border-radius:12px;padding:14px 18px;
display:flex;flex-direction:column}}
.card b{{font-size:24px}} .card span{{color:#94a3b8;font-size:13px}}
table{{border-collapse:collapse;width:100%;background:#111827}}
th,td{{border:1px solid #334155;padding:8px 10px;text-align:left;
vertical-align:top;font-size:14px}}
.badge{{color:#fff;border-radius:999px;padding:2px 10px;font-weight:700;
font-size:12px}}
.evidence{{color:#cbd5e1;font-style:italic}}
section.panel{{background:#111827;border:1px solid #334155;
border-radius:12px;padding:16px 20px;margin-top:18px}}
</style></head><body>
<h1>TenderLens AI — bid compliance matrix</h1>
<p class="sub">Tender text in &rarr; PASS / GAP / VERIFY matrix out.
Sample below is <b>synthetic</b> (seeded, no real tender or company).
Bidder: {html.escape(str(compliance['bidder']))} &middot;
deadline {html.escape(str(compliance['deadline']))}
({compliance['days_to_deadline']} days) &middot;
estimated value {html.escape(str(req.get('currency')))}
{req.get('estimated_value_million')} million &middot;
bid security {req.get('bid_security_pct')}%</p>
<div class="banner">{verdict} — disqualification-risk score
{compliance['disqualification_risk_score']:.1f} / 100
(PASS {compliance['counts']['PASS']} &middot;
GAP {compliance['counts']['GAP']} &middot;
VERIFY {compliance['counts']['VERIFY']})</div>
{metric_cards}
<table><thead><tr><th>Requirement</th><th>Required</th><th>Bidder</th>
<th>Status</th><th>Evidence from tender text</th></tr></thead>
<tbody>{rows}</tbody></table>
<section class="panel"><h2>Missing documents</h2><ul>{missing}</ul>
<h2>Why this recommendation</h2><ul>{reasons}</ul></section>
</body></html>
"""


def handle_request(method: str, path: str,
                   body: bytes = b"") -> tuple[int, str, bytes]:
    """Pure route handler (testable without a live server)."""
    route = path.split("?")[0].rstrip("/") or "/"
    if method == "GET" and route == "/":
        return 200, "text/html; charset=utf-8", \
            render_dashboard(sample_analysis()).encode()
    if method == "GET" and route == "/api/health":
        payload = {"status": "ok", "service": "tenderlens-ai",
                   "version": __version__, "data": "synthetic sample"}
        return 200, "application/json", json.dumps(payload).encode()
    if method == "GET" and route == "/api/sample":
        return 200, "application/json", \
            json.dumps(sample_analysis()).encode()
    if method == "POST" and route == "/api/analyze":
        try:
            data = json.loads(body or b"{}")
        except json.JSONDecodeError:
            return 400, "application/json", json.dumps(
                {"error": "request body must be JSON"}).encode()
        tender_text = data.get("tender_text") or ""
        bidder = data.get("bidder")
        if bidder is None:
            bidder = {}
        if not tender_text.strip():
            return 400, "application/json", json.dumps(
                {"error": "tender_text is required"}).encode()
        if not isinstance(bidder, dict):
            return 400, "application/json", json.dumps(
                {"error": "bidder must be an object"}).encode()
        return 200, "application/json", \
            json.dumps(analyze(tender_text, bidder)).encode()
    return 404, "application/json", json.dumps(
        {"error": f"no route for {method} {route}"}).encode()


class _Handler(BaseHTTPRequestHandler):
    def _dispatch(self, method: str):
        length = int(self.headers.get("Content-Length") or 0)
        body = self.rfile.read(length) if length else b""
        status, content_type, payload = handle_request(
            method, self.path, body)
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def do_GET(self):
        self._dispatch("GET")

    def do_POST(self):
        self._dispatch("POST")

    def log_message(self, *args):  # keep demo output clean
        pass


def serve(host: str = "127.0.0.1", port: int = 8765) -> None:
    server = HTTPServer((host, port), _Handler)
    print(f"TenderLens AI dashboard at http://{host}:{port}/ "
          f"(Ctrl+C to stop)")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        server.shutdown()
