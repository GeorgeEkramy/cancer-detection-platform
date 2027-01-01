"""The figures that compare the released models, drawn from docs/results.

`<task>.json` comes from `earlylight_ml.confidence`; `colour-alone.json` holds each model's AUC beside
what colour and brightness alone reach (`earlylight_ml.shortcut`), held-back models included;
`robustness/<task>.json` comes from `earlylight_ml.robustness`.

    python -m earlylight_ml.figures --results docs/results --out docs/figures
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from earlylight_ml.report import GRID, INK, MUTED, SETS

NAMES = {
    "breast": "Breast ultrasound",
    "brain": "Brain MRI (withdrawn)",
    "skin": "Skin photograph",
    "colon": "Colon tissue",
    "lymph": "Lymph node tissue (held back)",
    "cervix": "Cervical smear (held back)",
    "thyroid": "Thyroid ultrasound (held back)",
    "mammogram": "Mammogram (held back)",
    "mouth": "Mouth tissue slide (held back)",
}


def plotting():
    import matplotlib

    matplotlib.use("Agg")
    matplotlib.rcParams.update(
        {"svg.hashsalt": "earlylight", "svg.fonttype": "none", "font.size": 10, "text.color": INK,
         "axes.edgecolor": GRID, "axes.labelcolor": MUTED, "xtick.color": MUTED, "ytick.color": INK,
         "axes.spines.top": False, "axes.spines.right": False, "legend.frameon": False}
    )  # fmt: skip
    import matplotlib.pyplot as plt

    return plt


def save(plt, figure, path: Path) -> None:
    figure.savefig(path, facecolor="white", bbox_inches="tight", metadata={"Date": None})
    plt.close(figure)


def forest(plt, results: dict, key: str, label: str, limits: tuple, path: Path, scale: float = 1) -> None:
    """One line a model: the figure with its 95% interval, on unseen cases and at an unseen hospital."""
    tasks = [t for t in NAMES if t in results]
    figure, axes = plt.subplots(figsize=(7.5, 0.7 * len(tasks) + 1))
    for side, offset in (("test", -0.16), ("outside", 0.16)):
        colour, name = SETS[side]
        found = [
            (i, results[t]["splits"][side][key]) for i, t in enumerate(tasks) if side in results[t]["splits"]
        ]
        values = [v[0] * scale for _, v in found]
        errors = [[(v[0] - v[1]) * scale for _, v in found], [(v[2] - v[0]) * scale for _, v in found]]
        rows = [i + offset for i, _ in found]
        axes.errorbar(values, rows, xerr=errors, fmt="o", color=colour, capsize=3, markersize=5, label=name)
        for value, row, (_, v) in zip(values, rows, found, strict=True):
            text = f"{value:.3f}" if scale == 1 else f"{value:.1f}%"
            axes.annotate(text, (v[2] * scale, row), xytext=(6, 0), textcoords="offset points", va="center",
                          fontsize=8, color=MUTED)  # fmt: skip
    axes.set_yticks(range(len(tasks)), [NAMES[t] for t in tasks])
    axes.invert_yaxis()
    axes.set_xlim(*limits)
    axes.set_xlabel(label)
    axes.grid(axis="x", color=GRID, linewidth=0.8)
    axes.legend(loc="lower center", bbox_to_anchor=(0.5, 1.0), ncol=2)
    save(plt, figure, path)


def panels(plt, results: dict, path: Path, draw, xlabel: str, ylabel: str) -> None:
    """A small chart for each model, both sides on it, with the diagonal for reference."""
    tasks = [t for t in NAMES if t in results]
    figure, grid = plt.subplots(1, len(tasks), figsize=(3 * len(tasks), 3.2), sharey=True, squeeze=False)
    for axes, task in zip(grid[0], tasks, strict=True):
        axes.plot([0, 1], [0, 1], color=MUTED, linewidth=1, linestyle="--")
        for side, part in results[task]["splits"].items():
            colour, name = SETS[side]
            draw(axes, part, colour, name)
        axes.set_title(NAMES[task], fontsize=10)
        axes.set_xlabel(xlabel)
        axes.set_aspect("equal")
        axes.set_xlim(-0.02, 1.02)
        axes.set_ylim(-0.02, 1.02)
    grid[0][0].set_ylabel(ylabel)
    figure.legend(
        *grid[0][0].get_legend_handles_labels(), loc="lower center", bbox_to_anchor=(0.5, 0.95), ncol=2
    )
    save(plt, figure, path)


def curve(axes, part: dict, colour: str, name: str) -> None:
    axes.plot(*zip(*part["roc"], strict=True), color=colour, linewidth=2, label=name)


def reliability(axes, part: dict, colour: str, name: str) -> None:
    """Dots sized by the cases in each tenth; on the diagonal, "70% likely" happens 70% of the time."""
    bins = part["calibration"]
    most = max(b["n"] for b in bins)
    axes.plot([b["said"] for b in bins], [b["happened"] for b in bins], color=colour, linewidth=1, label=name)
    sizes = [12 + 80 * b["n"] / most for b in bins]
    axes.scatter([b["said"] for b in bins], [b["happened"] for b in bins], s=sizes, color=colour)


def colour_alone(plt, table: dict, path: Path) -> None:
    """The model against a regression that sees only colour and brightness: near together means a shortcut."""
    tasks = [t for t in NAMES if t in table]
    figure, grid = plt.subplots(1, 2, figsize=(9, 0.55 * len(tasks) + 1.2), sharey=True)
    for axes, side in zip(grid, ("test", "outside"), strict=True):
        for i, task in enumerate(tasks):
            pair = table[task].get(side)
            if not pair:
                continue
            model, colour = pair
            if colour is None:
                axes.plot(model, i, "o", color=SETS["test"][0])
                continue
            axes.plot([colour, model], [i, i], color=GRID, linewidth=3, zorder=1)
            axes.plot(colour, i, "s", color=MUTED, zorder=2)
            axes.plot(model, i, "o", color=SETS["test"][0], zorder=3)
        axes.set_title(SETS[side][1], fontsize=10)
        axes.set_xlim(0.4, 1.02)
        axes.axvline(0.5, color=MUTED, linewidth=1, linestyle="--")
        axes.set_xlabel("AUC")
    grid[0].set_yticks(range(len(tasks)), [NAMES[t] for t in tasks])
    grid[0].invert_yaxis()
    shapes = (("o", SETS["test"][0], "The model"), ("s", MUTED, "Colour and brightness alone"))
    marks = [plt.Line2D([], [], marker=m, linestyle="", color=c, label=name) for m, c, name in shapes]
    figure.legend(handles=marks, loc="lower center", bbox_to_anchor=(0.5, 0.95), ncol=2)
    save(plt, figure, path)


def damaged(plt, found: dict, path: Path) -> None:
    """Cancers called harmless under each kind of damage: a row a kind, a column a check and side. A cell also
    says what share was refused, since a refused picture is not a missed cancer."""
    columns = [(t, side) for t in NAMES if t in found for side in found[t]["sides"]]
    kinds = list(found[columns[0][0]]["sides"][columns[0][1]])
    figure, axes = plt.subplots(figsize=(1.15 * len(columns) + 1.8, 0.46 * len(kinds) + 1.4))
    shades = plt.get_cmap("Blues")
    for x, (task, side) in enumerate(columns):
        for y, kind in enumerate(kinds):
            cell = found[task]["sides"][side][kind]
            missed, refused = cell["harmful_called_harmless"][0] * 100, cell["refused"][0] * 100
            mostly_refused = refused >= 50
            colour = GRID if mostly_refused else shades(min(missed / 60, 1))
            axes.add_patch(plt.Rectangle((x, y), 0.96, 0.92, color=colour))
            text = f"{refused:.0f}% refused" if mostly_refused else f"{missed:.0f}%"
            if not mostly_refused and refused >= 5:
                text += f"\n{refused:.0f}% refused"
            ink = "white" if missed > 33 and not mostly_refused else INK
            axes.text(x + 0.48, y + 0.46, text, ha="center", va="center", fontsize=8, color=ink)
    axes.set_xlim(0, len(columns))
    axes.set_ylim(len(kinds), 0)
    axes.set_yticks([y + 0.46 for y in range(len(kinds))], kinds)
    heads = [
        f"{NAMES[t].split()[0]}\n{'unseen patients' if side == 'test' else 'elsewhere'}"
        for t, side in columns
    ]
    axes.set_xticks([x + 0.48 for x in range(len(columns))], heads, fontsize=8)
    axes.xaxis.tick_top()
    said = "Share of cancers (brain: tumours) called harmless. Grey: half or more refused."
    axes.set_xlabel(said, color=INK)
    axes.tick_params(length=0)
    for spine in axes.spines.values():
        spine.set_visible(False)
    save(plt, figure, path)


def draw_all(results: Path, out: Path) -> list[str]:
    plt = plotting()
    out.mkdir(parents=True, exist_ok=True)
    found = {
        t: json.loads((results / f"{t}.json").read_text(encoding="utf-8"))
        for t in NAMES
        if (results / f"{t}.json").exists() and "(" not in NAMES[t]  # released only
    }
    forest(plt, found, "auc", "AUC, 95% interval", (0.7, 1.05), out / "auc.svg")
    forest(
        plt, found, "harmful_called_harmless", "Cancer (or worse) called harmless, 95% interval",
        (-1, 40), out / "missed.svg", scale=100,
    )  # fmt: skip
    panels(plt, found, out / "roc.svg", curve, "Harmless called harmful", "Harmful found")
    panels(plt, found, out / "calibration.svg", reliability, "Said", "Happened")
    table = results / "colour-alone.json"
    if table.exists():
        colour_alone(plt, json.loads(table.read_text(encoding="utf-8")), out / "colour-alone.svg")
    robust = {
        t: json.loads((results / "robustness" / f"{t}.json").read_text(encoding="utf-8"))
        for t in NAMES
        if (results / "robustness" / f"{t}.json").exists()
    }
    if robust:
        damaged(plt, robust, out / "robustness.svg")
    return sorted(p.name for p in out.glob("*.svg"))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--results", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    print(*draw_all(args.results, args.out))


if __name__ == "__main__":
    main()
