"""Experiments for the report: compare the planners and test design choices.

Run:  .venv/bin/python experiments.py
Writes CSV tables and PNG charts to results/. Every row averages the same
random scenarios (seeds 0..SEEDS-1), so the planners see identical problems.
"""
import csv
from pathlib import Path
from statistics import fmean

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

from warehouse.grid import make_scenario, make_warehouse  # noqa: E402
from warehouse.planners import plan_cooperative, plan_naive  # noqa: E402

SEEDS = 50
ROBOT_COUNTS = [5, 10, 15, 20, 30, 40, 50]
ABLATION_ROBOTS = 40
OUT = Path("results")

# chart styling: one categorical slot per planner, fixed across every chart
BLUE, ORANGE, AQUA = "#2a78d6", "#eb6834", "#1baf7a"
SURFACE, INK, INK_2, GRID = "#fcfcfb", "#0b0b0b", "#52514e", "#e4e3df"
COLORS = {"Naive A*": ORANGE, "Cooperative A*": BLUE}

ABLATION_VARIANTS = {
    "Longest first, exact distance (default)": dict(order="longest_first", heuristic="true_distance"),
    "Longest first, Manhattan": dict(order="longest_first", heuristic="manhattan"),
    "Shortest first, exact distance": dict(order="shortest_first", heuristic="true_distance"),
    "Robot-number order, exact distance": dict(order="index", heuristic="true_distance"),
}


def summarize(results):
    """Average one planner's PlanResults over many scenarios."""
    return {
        "collisions": fmean(len(r.conflicts) for r in results),
        "scenarios_with_collision_pct": 100 * fmean(bool(r.conflicts) for r in results),
        "unsolved_robots": fmean(len(r.failed) for r in results),
        "sum_of_costs": fmean(r.sum_of_costs for r in results),
        "makespan": fmean(r.makespan for r in results),
        "runtime_ms": fmean(r.runtime_ms for r in results),
        "nodes_expanded": fmean(r.expanded for r in results),
        "replans": fmean(r.retries for r in results),
    }


def scalability(grid):
    rows = []
    for n in ROBOT_COUNTS:
        scenarios = [make_scenario(grid, n, seed) for seed in range(SEEDS)]
        for name, plan in (("Naive A*", plan_naive), ("Cooperative A*", plan_cooperative)):
            rows.append({"robots": n, "planner": name, **summarize([plan(grid, s) for s in scenarios])})
    return rows


def ablation(grid):
    scenarios = [make_scenario(grid, ABLATION_ROBOTS, seed) for seed in range(SEEDS)]
    return [
        {"variant": name, **summarize([plan_cooperative(grid, s, **opts) for s in scenarios])}
        for name, opts in ABLATION_VARIANTS.items()
    ]


def write_csv(rows, path):
    with open(path, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows({k: round(v, 2) if isinstance(v, float) else v for k, v in row.items()} for row in rows)


# ---------------------------------------------------------------- charts
def style_axes(ax, grid_axis="y"):
    ax.set_facecolor(SURFACE)
    for side in ("top", "right", "left"):
        ax.spines[side].set_visible(False)
    ax.spines["bottom"].set_color(GRID)
    ax.grid(axis=grid_axis, color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)
    ax.tick_params(colors=INK_2, length=0)


def add_titles(fig, title, subtitle):
    fig.text(0.06, 0.95, title, fontsize=13, fontweight="bold", color=INK, ha="left", va="top")
    fig.text(0.06, 0.885, subtitle, fontsize=9.5, color=INK_2, ha="left", va="top")


def new_axes(title, subtitle, ylabel):
    fig, ax = plt.subplots(figsize=(7.2, 4.4), facecolor=SURFACE)
    style_axes(ax)
    ax.set_ylabel(ylabel, color=INK_2)
    add_titles(fig, title, subtitle)
    fig.subplots_adjust(top=0.78, left=0.11, right=0.86, bottom=0.14)
    return fig, ax


def line_chart(rows, field, title, ylabel, path, log=False):
    fig, ax = new_axes(title, f"Mean over {SEEDS} random scenarios per robot count", ylabel)
    for name, color in COLORS.items():
        series = [r for r in rows if r["planner"] == name]
        xs = [r["robots"] for r in series]
        ys = [r[field] for r in series]
        ax.plot(xs, ys, color=color, linewidth=2, marker="o", markersize=6,
                markeredgecolor=SURFACE, markeredgewidth=1.5, label=name)
        ax.annotate(name, (xs[-1], ys[-1]), xytext=(8, 0), textcoords="offset points",
                    color=INK_2, fontsize=9, va="center")
    if log:
        ax.set_yscale("log")
    ax.set_xticks(ROBOT_COUNTS)
    ax.set_xlabel("Number of robots", color=INK_2)
    ax.legend(frameon=False, labelcolor=INK_2, loc="upper left")
    fig.savefig(path, dpi=200, facecolor=SURFACE)
    plt.close(fig)


def overhead_chart(rows, path):
    fig, ax = new_axes("Price of coordination",
                       f"Extra cost of Cooperative A* over Naive A*; mean of {SEEDS} scenarios per count",
                       "Increase over naive (%)")
    by = {(r["robots"], r["planner"]): r for r in rows}
    for field, label, color in (("sum_of_costs", "Total path cost", BLUE), ("makespan", "Time until last arrival", AQUA)):
        ys = [100 * (by[n, "Cooperative A*"][field] / by[n, "Naive A*"][field] - 1) for n in ROBOT_COUNTS]
        ax.plot(ROBOT_COUNTS, ys, color=color, linewidth=2, marker="o", markersize=6,
                markeredgecolor=SURFACE, markeredgewidth=1.5, label=label)
        ax.annotate(label, (ROBOT_COUNTS[-1], ys[-1]), xytext=(8, 0), textcoords="offset points",
                    color=INK_2, fontsize=9, va="center")
    ax.set_xticks(ROBOT_COUNTS)
    ax.set_xlabel("Number of robots", color=INK_2)
    ax.legend(frameon=False, labelcolor=INK_2, loc="upper left")
    fig.subplots_adjust(right=0.78)  # room for the end-of-line labels
    fig.savefig(path, dpi=200, facecolor=SURFACE)
    plt.close(fig)


def ablation_chart(rows, path):
    fig, axes = plt.subplots(1, 3, figsize=(11, 3.9), facecolor=SURFACE, sharey=True)
    add_titles(fig, "What each design choice changes",
               f"Cooperative A*, {ABLATION_ROBOTS} robots, mean of {SEEDS} scenarios; lower is better")
    labels = list(ABLATION_VARIANTS)
    for ax, (field, label) in zip(axes, (("sum_of_costs", "Total path cost"),
                                         ("makespan", "Time until last arrival"),
                                         ("nodes_expanded", "Search nodes expanded"))):
        style_axes(ax, grid_axis="x")
        values = [r[field] for r in rows]
        bars = ax.barh(labels, values, color=BLUE, height=0.55)
        for bar, value in zip(bars, values):
            ax.annotate(f"{value:,.1f}" if field == "makespan" else f"{value:,.0f}",
                        (value, bar.get_y() + bar.get_height() / 2), xytext=(4, 0),
                        textcoords="offset points", va="center", color=INK_2, fontsize=8.5)
        ax.set_xlim(0, max(values) * 1.18)
        ax.set_title(label, loc="left", fontsize=10, color=INK)
        ax.invert_yaxis()
    fig.subplots_adjust(top=0.72, left=0.25, right=0.98, bottom=0.08, wspace=0.1)
    fig.savefig(path, dpi=200, facecolor=SURFACE)
    plt.close(fig)


def main():
    OUT.mkdir(exist_ok=True)
    grid = make_warehouse()

    rows = scalability(grid)
    write_csv(rows, OUT / "scalability.csv")
    line_chart(rows, "collisions", "Collisions per scenario", "Collisions", OUT / "collisions.png")
    line_chart(rows, "runtime_ms", "Planning time", "Milliseconds (log scale)", OUT / "runtime.png", log=True)
    overhead_chart(rows, OUT / "overhead.png")

    ablate = ablation(grid)
    write_csv(ablate, OUT / "ablation.csv")
    ablation_chart(ablate, OUT / "ablation.png")

    for r in rows:
        print(f"{r['robots']:>3} robots  {r['planner']:<15} collisions {r['collisions']:6.1f}  "
              f"unsolved {r['unsolved_robots']:4.2f}  cost {r['sum_of_costs']:7.1f}  "
              f"makespan {r['makespan']:5.1f}  {r['runtime_ms']:7.1f} ms")
    for r in ablate:
        print(f"{r['variant']:<42} cost {r['sum_of_costs']:7.1f}  nodes {r['nodes_expanded']:9.0f}  "
              f"replans {r['replans']:.2f}  unsolved {r['unsolved_robots']:.2f}")


if __name__ == "__main__":
    main()
