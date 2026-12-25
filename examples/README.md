# Examples (SYNTHETIC)

One synthetic medical-supplies tender (`sample_tender.txt`), the
synthetic bidder it was paired with (`sample_bidder.json`), and the
real compliance matrix TenderLens produced for them
(`sample_analysis.json` — CONDITIONAL: eligibility passes, two
documents still missing while there is time to prepare them).

```powershell
python -m tenderlens analyze examples\sample_tender.txt --bidder examples\sample_bidder.json
python -m tenderlens serve --port 8765
```

Linux / macOS: same commands with `python3` and forward slashes.
Then open http://127.0.0.1:8765/ for the dashboard, or POST
`{"tender_text": "...", "bidder": {...}}` to `/api/analyze`.
