"""Module dependency graph of a frontend src/ tree (relative imports only) -> Graphviz dot.
usage: python docs/diagrams/deps.py <src-dir> <title> > graph.dot"""
import re
import sys
from pathlib import Path

src, title = Path(sys.argv[1]).resolve(), sys.argv[2]
files = [p for p in src.rglob("*") if p.suffix in (".js", ".jsx") and "__tests__" not in p.parts]
ids = {p.with_suffix(""): p.relative_to(src).with_suffix("").as_posix() for p in files}
print(f'digraph deps {{ graph [rankdir=LR, label="{title}", labelloc=t, fontname="DejaVu Sans", fontsize=12, bgcolor="white"];')
print('  node [shape=box, style="rounded,filled", fillcolor="#f5f5f5", color="#999999", fontname="DejaVu Sans", fontsize=10];')
print('  edge [color="#888888", arrowsize=0.6];')
for p in files:
    text = p.read_text()
    static = [(m, "") for m in re.findall(r"""from\s+['"](\.{1,2}/[^'"]+)['"]""", text)]
    lazy = [(m, ' [style=dashed, label="lazy", fontsize=9]') for m in re.findall(r"""import\(\s*['"](\.{1,2}/[^'"]+)['"]""", text)]
    for rel, attrs in static + lazy:
        target = (p.parent / rel).resolve()
        target = target.with_suffix("") if target.suffix in (".js", ".jsx") else target
        if target in ids:
            print(f'  "{ids[p.with_suffix("")]}" -> "{ids[target]}"{attrs};')
print("}")
