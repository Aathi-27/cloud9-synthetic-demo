#!/usr/bin/env python3
"""Check that the built page carries the synthetic-data labels. Exits non-zero if one is missing."""
import re
import sys

path = sys.argv[1] if len(sys.argv) > 1 else "index.html"
html = open(path, encoding="utf-8").read()

checks = {
    "page title says synthetic": "<title>Synthetic sample data" in html,
    "banner above the fold": "SYNTHETIC SAMPLE DATA &mdash; NOT REAL MATCH RESULTS" in html,
    "banner names the generator": "demo/make_synthetic_data.py" in html,
    "banner gives the reason": "no right to redistribute" in html,
    "page heading says synthetic": "SYNTHETIC SAMPLE ·" in html,
    "why section present": "WHY THIS PAGE IS SYNTHETIC" in html,
    "footer says not a real result": "Nothing on this page is a real match result." in html,
    "no real-data source line": "Source: Oracle's Elixir match data." not in html,
    "no real backtest numbers": "1,090 windows" not in html and "2.9575" not in html,
    "no unreplaced template markers": not re.search(r"__(DATA|SERIES|BUILD)__", html),
}

failed = [name for name, ok in checks.items() if not ok]
for name, ok in checks.items():
    print(("ok   " if ok else "FAIL ") + name)
if failed:
    sys.exit(1)
print("all %d label checks passed" % len(checks))
