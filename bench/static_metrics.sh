#!/usr/bin/env bash
# Static quality metrics of a checkout -> OUT_DIR.  usage: bench/static_metrics.sh <repo-root> <out-dir>
# (bench/results/legacy was produced the same way from the v1.0-legacy tag.)
# Needs: node/npm with frontend dependencies installed, radon (pip), PY=python with radon.
set -uo pipefail
ROOT=$(cd "$1" && pwd); OUT=$(mkdir -p "$2" && cd "$2" && pwd)
PY=${PY:-python3}
cd "$ROOT/frontend"
npx eslint . -f json > "$OUT/eslint.json" 2>/dev/null
npm audit --json > "$OUT/npm-audit.json" 2>/dev/null
npm outdated --json > "$OUT/npm-outdated.json" 2>/dev/null
npm run build > "$OUT/build.txt" 2>&1
cd "$ROOT"
backend_src=backend/app; [ -d "$backend_src" ] || backend_src=backend
npx -y jscpd@4 frontend/src "$backend_src" --min-tokens 40 --reporters json --output "$OUT/jscpd-tmp" --silent \
  --ignore "**/__tests__/**" >/dev/null 2>&1
mv "$OUT/jscpd-tmp/jscpd-report.json" "$OUT/jscpd.json" && rm -rf "$OUT/jscpd-tmp"
"$PY" -m radon cc -s -a -j "$backend_src" > "$OUT/radon-cc.json"
"$PY" -m radon mi -s -j "$backend_src" > "$OUT/radon-mi.json"
# lines of code (non-blank), production code only
{
  echo "frontend_src $(find frontend/src -path '*/__tests__' -prune -o -type f \( -name '*.js' -o -name '*.jsx' -o -name '*.css' \) -print0 | xargs -0 cat | grep -cv '^\s*$')"
  echo "backend_src $(find "$backend_src" -name '*.py' -print0 | xargs -0 cat | grep -cv '^\s*$')"
} > "$OUT/loc.txt"
sed -i "s#$ROOT/##g" "$OUT"/*.json "$OUT"/*.txt
echo "metrics written to $OUT"
