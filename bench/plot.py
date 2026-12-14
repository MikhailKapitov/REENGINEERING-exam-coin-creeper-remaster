"""Before/after charts from bench/results/* -> docs/img/*.png

usage: python bench/plot.py
"""

import csv
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
RES = ROOT / "bench" / "results"
OUT = ROOT / "docs" / "img"
OUT.mkdir(parents=True, exist_ok=True)

# Fixed identity colours (validated categorical slots 1-3), same entity = same colour everywhere.
NEW, LEGACY, NEW4 = "#257de0", "#f47230", "#00b894"
TEXT, TEXT2, GRID = "#191919", "#666666", "#e6e6e6"

plt.rcParams.update({
    "font.family": "DejaVu Sans", "font.size": 11, "text.color": TEXT,
    "axes.labelcolor": TEXT2, "axes.edgecolor": GRID, "axes.linewidth": 1,
    "xtick.color": TEXT2, "ytick.color": TEXT2, "xtick.major.size": 0, "ytick.major.size": 0,
    "axes.spines.top": False, "axes.spines.right": False,
    "axes.grid": True, "axes.grid.axis": "y", "grid.color": GRID, "grid.linewidth": 1,
    "axes.titlesize": 13, "axes.titleweight": "bold", "axes.titlelocation": "left",
    "figure.dpi": 150, "savefig.bbox": "tight", "savefig.facecolor": "white",
})


def line(ax, x, y, color, label):
    ax.plot(x, y, color=color, lw=2, solid_capstyle="round", marker="o", ms=8,
            markeredgecolor="white", markeredgewidth=2, label=label, zorder=3)


def end_label(ax, x, y, text, dy=0):
    ax.annotate(text, (x, y), xytext=(8, dy), textcoords="offset points", va="center", color=TEXT, fontsize=10)


def read_csv(name):
    with open(RES / name) as f:
        return list(csv.DictReader(f))


def backend():
    series = [("backend-legacy.csv", LEGACY, "legacy (http.server)", 6),
              ("backend-new-1w.csv", NEW, "new (FastAPI, 1 worker)", 0),
              ("backend-new-4w.csv", NEW4, "new (FastAPI, 4 workers)", -6)]
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.2))
    for ax, scenario, title in [(axes[0], "GET /data", "Load data (GET /data)"),
                                (axes[1], "POST /login", "Log in (POST /login, Argon2)")]:
        lines = []
        for file, color, label, _ in series:
            rows = [r for r in read_csv(file) if r["scenario"] == scenario]
            xs = [int(r["concurrency"]) for r in rows]
            ys = [float(r["rps"]) for r in rows]
            line(ax, range(len(xs)), ys, color, label)
            lines.append(ys[-1])
        # end labels: nudge the top one up and the second one down so close values stay readable
        for rank, y in enumerate(sorted(lines, reverse=True)):
            end_label(ax, len(xs) - 1, y, f"{y:,.0f}", [6, -6, 0][rank])
        ax.set_xticks(range(len(xs)), [str(x) for x in xs])
        ax.set_xlabel("concurrent clients")
        ax.set_title(title)
        ax.set_ylim(bottom=0)
        ax.set_xlim(-0.3, len(xs) - 0.4)
    axes[0].set_ylabel("requests per second")
    axes[0].legend(frameon=False, loc="lower right", fontsize=9)
    fig.tight_layout()
    fig.savefig(OUT / "backend-throughput.png")
    plt.close(fig)


def render():
    fig, ax = plt.subplots(figsize=(7.5, 4.2))
    for file, color, label in [("render-legacy.csv", LEGACY, "legacy"), ("render-new.csv", NEW, "new")]:
        rows = read_csv(file)
        xs = [int(r["transactions"]) for r in rows]
        ys = [float(r["median_ms"]) for r in rows]
        line(ax, xs, ys, color, label)
        end_label(ax, xs[-1], ys[-1], f"{ys[-1]:.1f} ms")
    ax.axhline(1000 / 60, color=TEXT2, lw=1, zorder=1)
    ax.annotate("one frame at 60 Hz (16.7 ms)", (100, 1000 / 60), xytext=(0, 5), textcoords="offset points",
                color=TEXT2, fontsize=9)
    ax.set_xticks(xs)
    ax.set_xlabel("transactions on the dashboard")
    ax.set_ylabel("ms per keystroke (median)")
    ax.set_title("One keystroke in a transaction (render + layout)")
    ax.set_ylim(bottom=0)
    ax.set_xlim(0, xs[-1] * 1.15)
    ax.legend(frameon=False, loc="upper left")
    fig.tight_layout()
    fig.savefig(OUT / "render-keystroke.png")
    plt.close(fig)


def network():
    legacy = json.load(open(RES / "network-legacy.json"))
    new = json.load(open(RES / "network-new.json"))
    phases = [("1_first_visit_login", "1. first visit (login page)"),
              ("2_open_dashboard", "2. open dashboard"),
              ("3_session_type50_delete5", "3. type 50 chars, delete 5"),
              ("4_repeat_visit", "4. repeat visit (reload)"),
              ("total", "whole session (1–4)")]
    for data in (legacy, new):
        data["total"] = {k: sum(data[p][k] for p, _ in phases[:4]) for k in ("kbytes", "requests")}
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.2), sharey=True)
    h = 0.36
    for ax, key, title, fmt in [(axes[0], "kbytes", "Data transferred (KB)", "{:,.0f}"),
                                (axes[1], "requests", "Requests sent to the server", "{:,.0f}")]:
        ys = range(len(phases))
        for off, data, color, label in [(-h / 2, legacy, LEGACY, "legacy (Vite dev server)"),
                                        (h / 2, new, NEW, "new (nginx, production build)")]:
            vals = [data[p][key] for p, _ in phases]
            ax.barh([y + off for y in ys], vals, height=h * 0.92, color=color, label=label, zorder=3)
            for y, v in zip(ys, vals):
                ax.annotate(fmt.format(v), (v, y + off), xytext=(4, 0), textcoords="offset points",
                            va="center", fontsize=9, color=TEXT)
        ax.set_yticks(list(ys), [name for _, name in phases])
        ax.grid(axis="y", visible=False)
        ax.grid(axis="x", visible=True)
        ax.set_title(title)
        ax.set_xlim(0, max(max(d[p][key] for p, _ in phases) for d in (legacy, new)) * 1.18)
    axes[0].invert_yaxis()  # shared y axis: invert once
    handles, labels = axes[0].get_legend_handles_labels()
    fig.legend(handles, labels, frameon=False, loc="upper center", ncol=2, fontsize=10, bbox_to_anchor=(0.5, 1.06))
    fig.tight_layout()
    fig.savefig(OUT / "network.png")
    plt.close(fig)


if __name__ == "__main__":
    backend()
    render()
    network()
    print("charts written to", OUT)
