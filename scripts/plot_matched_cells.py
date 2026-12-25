"""Draw docs/figures/matched_cells.png: each access level's AUROC on the board and on the same cells.

The numbers are the ones in section 2 of docs/LEDGER_FOLLOWUP.md, taken from the same function:

    python scripts/plot_matched_cells.py
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from ledger_followup import LEVELS, level_comparison  # noqa: E402

FIGURE = Path(__file__).resolve().parents[1] / "docs" / "figures" / "matched_cells.png"
INK, MUTED, GRID = "#191919", "#666666", "#e4e4e4"
#: Colour, marker and sideways nudge of each series, so none is told apart by colour alone.
STYLE = (("#257de0", "o", -0.13), ("#f47230", "s", 0.0), ("#00b894", "^", 0.13))


def panels(c: dict[str, Any]) -> list[dict[str, Any]]:
    """What each of the four panels plots."""
    names = ("Board, each level on its own cells", f"{c['shared']['n_cells']} shared cells",
             f"{c['measurable']['n_cells']} with a measurable proxy")
    out = []
    for part, who in (("all", "all of them"), ("fixed", "no label training")):
        for stat, what in (("max", "Best detector"), ("mean", "Average detector")):
            sources = (c["board"], c["shared"], c["measurable"])
            out.append({"title": f"{what}, {who}", "series": {
                name: [src[f"levels_{part}"][lv][stat] for lv in LEVELS] for name, src in zip(names, sources)}})
    return out


def draw(c: dict[str, Any], path: Path = FIGURE) -> None:
    plt.rcParams.update({"font.family": "sans-serif", "font.size": 9, "text.color": INK,
                         "axes.labelcolor": MUTED, "xtick.color": MUTED, "ytick.color": MUTED})
    fig, axes = plt.subplots(2, 2, figsize=(7.6, 5.8), sharex=True, sharey=True)
    for ax, panel in zip(axes.flat, panels(c)):
        ax.axhline(0.5, color=MUTED, lw=0.8, ls=(0, (3, 3)), zorder=1)
        for (name, points), (colour, marker, nudge) in zip(panel["series"].items(), STYLE):
            x = [i + nudge for i in range(len(LEVELS))]
            y = [p["mean"] for p in points]
            ax.plot(x, y, color=colour, lw=1.2, alpha=0.45, zorder=2)
            ax.errorbar(x, y, yerr=[[p["mean"] - p["ci_lo"] for p in points], [p["ci_hi"] - p["mean"] for p in points]],
                        fmt=marker, color=colour, ms=6, mec="white", mew=0.8, elinewidth=1.6, label=name, zorder=3)
        ax.set_title(panel["title"], loc="left", fontsize=9.5, color=INK)
        ax.set_xticks(range(len(LEVELS)), LEVELS)
        ax.set_xlim(-0.4, len(LEVELS) - 0.6)
        ax.set_ylim(0.43, 1.03)
        ax.grid(axis="y", color=GRID, lw=0.7)
        ax.set_axisbelow(True)
        ax.spines[["top", "right", "left"]].set_visible(False)
        ax.spines["bottom"].set_color(GRID)
        ax.tick_params(length=0)
    axes[0, 1].annotate("chance", (3.38, 0.5), xytext=(0, 3), textcoords="offset points", ha="right",
                        fontsize=8, color=MUTED)
    for ax in axes[:, 0]:
        ax.set_ylabel("AUROC")
    cells = [f"{lo}" if lo == hi else f"{lo} to {hi}" for lo, hi in (c["board"]["coverage"][lv] for lv in LEVELS)]
    fig.legend(*axes[0, 0].get_legend_handles_labels(), loc="upper left", bbox_to_anchor=(0.06, 0.995), ncols=3,
               frameon=False, fontsize=8.5, handletextpad=0.3, columnspacing=1.4)
    fig.text(0.075, 0.012, "Cells per detector on the board: " + ", ".join(f"{lv} {n}" for lv, n in zip(LEVELS, cells))
             + ".\nBars are 95% bootstrap intervals over 20 draws of the same families.", fontsize=8, color=MUTED)
    fig.tight_layout(rect=(0, 0.06, 1, 0.95))
    fig.savefig(path, dpi=180, metadata={"Software": None})
    plt.close(fig)


if __name__ == "__main__":
    draw(level_comparison())
    print(f"wrote {FIGURE}")
