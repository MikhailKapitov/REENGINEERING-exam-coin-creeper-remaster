"""Before/after summary table from bench/results/{legacy,new}/ and the benchmark files.

Writes docs/slides/metrics.json (used by the slides) and prints the same table as Markdown (used in the report).
usage: python bench/summary.py
"""

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RES = ROOT / "bench" / "results"


def static(version):
    d = RES / version
    audit = json.load(open(d / "npm-audit.json"))["metadata"]["vulnerabilities"]
    outdated = json.load(open(d / "npm-outdated.json"))
    pkg_dir = {"legacy": Path("/tmp/coin-creeper-legacy"), "new": ROOT}[version]
    pkg = json.load(open(pkg_dir / "frontend" / "package.json"))
    direct = len(pkg.get("dependencies", {})) + len(pkg.get("devDependencies", {}))
    eslint = json.load(open(d / "eslint.json"))
    jscpd = json.load(open(d / "jscpd.json"))["statistics"]["total"]
    cc = json.load(open(d / "radon-cc.json"))
    blocks = [b for f in cc.values() for b in f]
    mi = json.load(open(d / "radon-mi.json"))
    loc = dict(line.split() for line in open(d / "loc.txt"))
    build = open(d / "build.txt").read()
    js = [(float(a), float(b)) for a, b in re.findall(r"assets/index-\S+\.js\s+([\d.]+) kB │ gzip:\s+([\d.]+) kB", build)]
    return {
        "vulns": f"{audit['total']} ({audit['critical']} critical, {audit['high']} high)",
        "outdated": f"{len(outdated)} of {direct}",
        "eslint": str(sum(f["errorCount"] + f["warningCount"] for f in eslint)),
        "dup": f"{jscpd['percentage']:.2f} % ({jscpd['clones']} clones)",
        "cc": f"{max(b['complexity'] for b in blocks)} / {sum(b['complexity'] for b in blocks) / len(blocks):.1f}",
        "mi": " / ".join(f"{v['mi']:.0f}" for k, v in mi.items() if not k.endswith("__init__.py")),
        "loc": f"{loc['frontend_src']} / {loc['backend_src']}",
        "js": f"{js[0][0]:.0f} kB ({js[0][1]:.0f} kB gzip)" if js else "?",
    }


def network(version):
    return json.load(open(RES / f"network-{version}.json"))


L, N = static("legacy"), static("new")
NL, NN = network("legacy"), network("new")
first = lambda n: f"{n['1_first_visit_login']['kbytes']:,.0f} KB / {n['1_first_visit_login']['requests']} requests"  # noqa: E731
repeat = lambda n: f"{n['4_repeat_visit']['kbytes']:,.0f} KB / {n['4_repeat_visit']['requests']} requests"  # noqa: E731

ROWS = [
    ["Known npm vulnerabilities", L["vulns"], N["vulns"]],
    ["Outdated direct npm dependencies", L["outdated"], N["outdated"]],
    ["Python dependencies declared / audited", "none / no", "4 pinned / pip-audit: 0"],
    ["ESLint problems (project config)", L["eslint"], N["eslint"]],
    ["Duplicated lines (jscpd)", L["dup"], N["dup"]],
    ["Backend complexity: max / mean (radon CC)", L["cc"], N["cc"]],
    ["Backend maintainability index (per module)", L["mi"], N["mi"]],
    ["Non-blank lines: frontend / backend", L["loc"], N["loc"]],
    ["Automated tests", "0", "46 (23 backend, 20 frontend, 3 e2e)"],
    ["Line coverage: backend / frontend", "–", "99 % / 52 %"],
    ["Main JS bundle (production build)", L["js"] + "¹", N["js"]],
    ["First visit, login page²", first(NL), first(NN)],
    ["Repeat visit (reload)²", repeat(NL), repeat(NN)],
]

(ROOT / "docs" / "slides").mkdir(parents=True, exist_ok=True)
json.dump(ROWS, open(ROOT / "docs" / "slides" / "metrics.json", "w"), indent=1, ensure_ascii=False)
print("| Metric | v1.0-legacy | v2.0.0 |\n|---|---|---|")
for r in ROWS:
    print(f"| {r[0]} | {r[1]} | {r[2]} |")
