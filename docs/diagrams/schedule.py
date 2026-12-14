"""Project schedule (Gantt) -> docs/img/schedule.png.  usage: python docs/diagrams/schedule.py"""

from datetime import datetime, timedelta
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.dates as mdates  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402

OUT = Path(__file__).resolve().parent.parent / "img" / "schedule.png"
TEXT, TEXT2, GRID = "#191919", "#666666", "#e6e6e6"
WORK, REVIEW, MILESTONE = "#257de0", "#00b894", "#191919"

d = lambda day, hour=0: datetime(2026, 12, day, hour)  # noqa: E731
# (task, start, end, kind)
TASKS = [
    ("Clarify task, select system, assess current state", d(14, 18), d(14, 21), WORK),
    ("Governance plan: backlog, estimates, risks", d(14, 20), d(14, 22), WORK),
    ("Baseline: metrics, characterization tests, benchmarks", d(14, 21), d(14, 23), WORK),
    ("Implementation (backend, frontend, Docker, CI)", d(14, 21), d(15, 3), WORK),
    ("Evaluation: after-metrics, benchmarks, charts", d(14, 23), d(15, 4), WORK),
    ("Report and slides", d(15, 0), d(15, 6), WORK),
    ("Review by the author; push; CI run on GitHub", d(15, 9), d(16, 0), REVIEW),
    ("Demo and defense rehearsal; buffer", d(16, 0), d(18, 9), REVIEW),
]
DEFENSE = d(18, 10)

fig, ax = plt.subplots(figsize=(10, 3.6))
for i, (name, start, end, color) in enumerate(TASKS):
    ax.barh(i, end - start, left=start, height=0.5, color=color, zorder=3)
    if end - start > timedelta(days=1.5):  # long bar: label inside
        ax.annotate(name, (start, i), xytext=(6, 0), textcoords="offset points", va="center", fontsize=9, color="white")
    else:
        ax.annotate(name, (end, i), xytext=(6, 0), textcoords="offset points", va="center", fontsize=9, color=TEXT)
ax.axvline(DEFENSE, color=MILESTONE, lw=1.5, zorder=4)
ax.annotate("defense\nFri 18 Dec", (DEFENSE, 0), xytext=(6, 0), textcoords="offset points", va="center",
            fontsize=9, color=TEXT)
ax.set_yticks([])
ax.invert_yaxis()
ax.set_xlim(d(14, 12), d(19, 6))
ax.xaxis.set_major_locator(mdates.DayLocator())
ax.xaxis.set_major_formatter(mdates.DateFormatter("%a %d %b"))
ax.tick_params(colors=TEXT2, length=0)
for side in ("top", "right", "left"):
    ax.spines[side].set_visible(False)
ax.spines["bottom"].set_color(GRID)
ax.grid(axis="x", color=GRID, lw=1, zorder=0)
ax.set_title("Schedule (planned)", loc="left", fontsize=11, color=TEXT, fontweight="bold")
from matplotlib.patches import Patch  # noqa: E402

ax.legend(handles=[Patch(color=WORK, label="build"), Patch(color=REVIEW, label="review & rehearsal")],
          frameon=False, loc="upper right", fontsize=9, bbox_to_anchor=(1, 0.72))
fig.tight_layout()
fig.savefig(OUT, dpi=150, bbox_inches="tight", facecolor="white")
print(OUT)
