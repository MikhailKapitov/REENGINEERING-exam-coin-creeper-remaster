#!/usr/bin/env bash
# Builds docs/REPORT.pdf (pandoc -> HTML -> Chromium PDF) and docs/slides.{pptx,odp,pdf} (python-pptx -> LibreOffice).
# Needs: pandoc, LibreOffice (soffice), PY=python with playwright (+ chromium), python-pptx, matplotlib.
set -euo pipefail
cd "$(dirname "$0")/.."
PY=${PY:-python3}
"$PY" bench/plot.py
"$PY" docs/diagrams/schedule.py
"$PY" bench/summary.py > /dev/null

pandoc docs/REPORT.md --columns=1000 --standalone --embed-resources --resource-path=docs --css docs/report.css \
  --metadata lang=en -o /tmp/coin-creeper-report.html
"$PY" - <<'PY'
from pathlib import Path
from playwright.sync_api import sync_playwright
with sync_playwright() as p:
    b = p.chromium.launch(); page = b.new_page()
    page.goto(Path("/tmp/coin-creeper-report.html").resolve().as_uri()); page.wait_for_load_state("networkidle")
    page.pdf(path="docs/REPORT.pdf", format="A4", print_background=True, display_header_footer=True,
             header_template="<span></span>",
             footer_template='<div style="font-size:8px;width:100%;text-align:center;color:#888">'
                             '<span class="pageNumber"></span> / <span class="totalPages"></span></div>',
             margin={"top": "16mm", "bottom": "16mm", "left": "16mm", "right": "16mm"})
    b.close()
PY

"$PY" docs/slides/build_slides.py
soffice --headless --convert-to odp --outdir docs docs/slides.pptx >/dev/null
soffice --headless --convert-to pdf --outdir docs docs/slides.odp >/dev/null
echo "built docs/REPORT.pdf docs/slides.odp docs/slides.pdf"
