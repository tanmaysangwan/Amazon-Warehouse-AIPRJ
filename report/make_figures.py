"""Draws the explanatory diagrams used in the Word report (report/figures/*.png).

The charts in results/ come from experiments.py; this script only draws
block diagrams and the worked corridor example. The corridor paths are
computed by the real planners, not typed in by hand.

Run: .venv/bin/python report/make_figures.py
"""
import os
import sys

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch, Rectangle

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from warehouse.grid import Grid, Scenario  # noqa: E402
from warehouse.planners import plan_cooperative, plan_naive  # noqa: E402

OUT = os.path.join(ROOT, "report", "figures")
os.makedirs(OUT, exist_ok=True)

plt.rcParams["font.family"] = "Times New Roman"
INK = "#333333"
EDGE = "#555555"
FILL = "#f3f3f3"
DARK = "#e4e4e4"
DPI = 220


def canvas(w, h):
    fig = plt.figure(figsize=(w, h))
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, w)
    ax.set_ylim(0, h)
    ax.axis("off")
    return fig, ax


def box(ax, x, y, w, h, title, sub=None, fill=FILL, size=12, subsize=10):
    """Box with its top-left corner at (x, y) (y measured from the top)."""
    H = ax.get_ylim()[1]
    ax.add_patch(Rectangle((x, H - y - h), w, h, facecolor=fill, edgecolor=EDGE, lw=1.0))
    cy = H - y - h / 2
    if sub:
        lines = sub.split("\n")
        n = len(lines)
        ax.text(x + w / 2, cy + 0.11 * (n + 0.2), title, ha="center", va="center",
                fontsize=size, fontweight="bold", color=INK)
        for i, line in enumerate(lines):
            ax.text(x + w / 2, cy + 0.11 * (n + 0.2) - 0.2 - 0.17 * i, line, ha="center",
                    va="center", fontsize=subsize, color=INK)
    else:
        ax.text(x + w / 2, cy, title, ha="center", va="center", fontsize=size,
                fontweight="bold", color=INK)
    return (x, y, w, h)


def arrow(ax, pts, label=None, lpos=None):
    """Orthogonal arrow through points given as (x, y-from-top)."""
    H = ax.get_ylim()[1]
    pts = [(px, H - py) for px, py in pts]
    for a, b in zip(pts[:-2], pts[1:-1]):
        ax.plot([a[0], b[0]], [a[1], b[1]], color=EDGE, lw=1.0)
    ax.add_patch(FancyArrowPatch(pts[-2], pts[-1], arrowstyle="-|>", mutation_scale=11,
                                 color=EDGE, lw=1.0, shrinkA=0, shrinkB=0))
    if label:
        lx, ly = lpos
        ax.text(lx, H - ly, label, fontsize=10, color=INK, ha="left", va="center")


def save(fig, name):
    fig.savefig(os.path.join(OUT, name), dpi=DPI, facecolor="white")
    plt.close(fig)


# Figure: system architecture
def architecture():
    fig, ax = canvas(7.6, 3.5)
    box(ax, 0.2, 0.2, 2.2, 0.75, "Warehouse model", "grid.py: map, shelves,\ndocks, scenarios")
    box(ax, 2.7, 0.2, 2.2, 0.75, "Planners", "Naive A* and\nCooperative A*")
    box(ax, 5.2, 0.2, 2.2, 0.75, "Plan and metrics", "paths, collisions,\ncost, makespan", fill=DARK)
    box(ax, 0.2, 1.35, 3.45, 0.75, "Live replanning engine",
        "live.py: crates, goals, robots, driving,\nsearch replay, explanations")
    box(ax, 3.95, 1.35, 3.45, 0.75, "Order manager",
        "orders.py: order stream and\nnearest-idle-robot allocation")
    box(ax, 0.2, 2.5, 3.45, 0.75, "Interactive visualizer",
        "visualizer.py: 7 modes, inspector,\nevent log (Pygame)", fill=DARK)
    box(ax, 3.95, 2.5, 3.45, 0.75, "Experiments and tests",
        "experiments.py, 32 unit tests,\nCSV results and charts", fill=DARK)
    arrow(ax, [(2.4, 0.575), (2.7, 0.575)])
    arrow(ax, [(4.9, 0.575), (5.2, 0.575)])
    arrow(ax, [(1.9, 1.35), (1.9, 1.15), (3.8, 1.15), (3.8, 0.95)])
    arrow(ax, [(5.65, 1.35), (5.65, 1.15), (3.8, 1.15)])
    arrow(ax, [(1.9, 2.1), (1.9, 2.5)])
    arrow(ax, [(3.95, 1.725), (3.65, 1.725)])
    arrow(ax, [(6.3, 0.95), (6.3, 1.2), (7.5, 1.2), (7.5, 2.3), (5.65, 2.3), (5.65, 2.5)])
    save(fig, "fig_architecture.png")


# Figure: planning workflow (offline and live)
def workflow():
    fig, ax = canvas(7.6, 3.25)
    box(ax, 2.2, 0.15, 3.2, 0.62, "Scenario or world change", "starts, goals, crates, robots")
    box(ax, 0.2, 1.15, 3.2, 0.62, "Offline experiment", "plan once at t = 0")
    box(ax, 4.2, 1.15, 3.2, 0.62, "Interactive demo", "replan at the next whole step k")
    box(ax, 1.4, 2.15, 4.8, 0.85, "Selected planner",
        "Naive: A* per robot, ignore others\nCooperative: space-time A* + reservation table", fill=DARK)
    arrow(ax, [(3.8, 0.77), (3.8, 0.96), (1.8, 0.96), (1.8, 1.15)])
    arrow(ax, [(3.8, 0.96), (5.8, 0.96), (5.8, 1.15)])
    arrow(ax, [(1.8, 1.77), (1.8, 2.15)])
    arrow(ax, [(5.8, 1.77), (5.8, 2.15)])
    save(fig, "fig_workflow.png")


# Figure: space-time search state and actions
def spacetime():
    fig, ax = canvas(7.6, 2.6)
    box(ax, 0.2, 0.9, 1.9, 0.8, "State (x, y, t)", "cell and time step", fill=DARK)
    names = [("Up", "(x, y-1, t+1)"), ("Down", "(x, y+1, t+1)"), ("Left", "(x-1, y, t+1)"),
             ("Right", "(x+1, y, t+1)"), ("Wait", "(x, y, t+1)")]
    for i, (n, s) in enumerate(names):
        y = 0.1 + i * 0.48
        box(ax, 3.0, y, 1.9, 0.4, n + "  " + s, size=10.5)
        arrow(ax, [(2.1, 1.3), (2.55, 1.3), (2.55, y + 0.2), (3.0, y + 0.2)])
    box(ax, 5.5, 0.55, 1.9, 1.5, "Allowed only if",
        "cell is free,\n(cell, t+1) not reserved,\nno head-on swap\nwith a reserved move")
    arrow(ax, [(4.9, 1.3), (5.5, 1.3)])
    save(fig, "fig_spacetime.png")


# Figure: Cooperative A* with priority and repair
def coop_flow():
    fig, ax = canvas(7.6, 4.3)
    box(ax, 0.6, 0.1, 4.4, 0.5, "Order robots: longest trip first")
    box(ax, 0.6, 0.85, 4.4, 0.5, "Next robot r: space-time A* against the table")
    box(ax, 0.6, 1.6, 4.4, 0.5, "Route found?")
    box(ax, 0.6, 2.4, 4.4, 0.5, "Reserve r's cells, moves and parked goal")
    box(ax, 5.4, 1.6, 2.0, 0.75, "Repair", "promote r to the front,\nreplan all (≤ 10 times)")
    box(ax, 5.4, 2.75, 2.0, 0.75, "Still no route", "r stays at start,\nreserved first: unsolved")
    box(ax, 0.6, 3.6, 4.4, 0.55, "Collision-free plan for all robots", fill=DARK)
    arrow(ax, [(2.8, 0.6), (2.8, 0.85)])
    arrow(ax, [(2.8, 1.35), (2.8, 1.6)])
    arrow(ax, [(2.8, 2.1), (2.8, 2.4)], "Yes", (2.9, 2.25))
    arrow(ax, [(5.0, 1.85), (5.4, 1.85)], "No", (5.05, 1.72))
    arrow(ax, [(6.4, 1.6), (6.4, 0.35), (5.0, 0.35)])
    arrow(ax, [(6.4, 2.35), (6.4, 2.75)], "after 10", (6.5, 2.55))
    arrow(ax, [(2.8, 2.9), (2.8, 3.6)], "all robots planned", (2.9, 3.25))
    arrow(ax, [(0.6, 2.65), (0.35, 2.65), (0.35, 1.1), (0.6, 1.1)])
    ax.text(0.2, ax.get_ylim()[1] - 1.875, "more robots", rotation=90, ha="center", va="center", fontsize=10, color=INK)
    arrow(ax, [(6.4, 3.5), (6.4, 3.87), (5.0, 3.87)])
    save(fig, "fig_coop_flow.png")


# Figure: online replanning at step k
def replanning():
    fig, ax = canvas(7.6, 1.6)
    steps = [("User edit at time t", "crate, goal, robot,\ndrive key, new order"),
             ("Commit step k", "t rounded up; keep\nevery route up to k"),
             ("Replan from k", "cell at k = new start,\ncrates added to map"),
             ("Join and report", "re-routed robots,\nplanning time, log")]
    for i, (t, s) in enumerate(steps):
        box(ax, 0.15 + i * 1.88, 0.3, 1.65, 1.0, t, s, fill=DARK if i == 2 else FILL, size=11)
        if i:
            arrow(ax, [(0.15 + i * 1.88 - 0.23, 0.8), (0.15 + i * 1.88, 0.8)])
    save(fig, "fig_replanning.png")


# Figure: drive mode cycle
def drive_cycle():
    fig, ax = canvas(7.6, 2.3)
    box(ax, 0.2, 0.15, 2.2, 0.8, "Human key press", "move chosen for\nstep n → n+1")
    box(ax, 2.7, 0.15, 2.2, 0.8, "Brake rule", "refuse the move if a\nrobot holds the cell")
    box(ax, 5.2, 0.15, 2.2, 0.8, "Reserve first", "human path written\nbefore anyone else")
    box(ax, 2.7, 1.35, 4.7, 0.8, "Replan all other robots from step n",
        "quick-fail if the goal is covered or walled off;\nthose robots wait instead", fill=DARK)
    box(ax, 0.2, 1.35, 2.2, 0.8, "Advance one step", "repeat every step")
    arrow(ax, [(2.4, 0.55), (2.7, 0.55)])
    arrow(ax, [(4.9, 0.55), (5.2, 0.55)])
    arrow(ax, [(6.3, 0.95), (6.3, 1.35)])
    arrow(ax, [(2.7, 1.75), (2.4, 1.75)])
    arrow(ax, [(1.3, 1.35), (1.3, 0.95)])
    save(fig, "fig_drive.png")


# Figure: order lifecycle
def orders():
    fig, ax = canvas(7.6, 2.2)
    st = [("Queued", "order on a shelf"), ("To pick", "nearest idle robot\n(BFS distance)"),
          ("To drop", "carry parcel to\npacking dock"), ("Done", "robot returns to\nloading dock")]
    for i, (t, s) in enumerate(st):
        box(ax, 0.15 + i * 1.88, 0.15, 1.65, 0.85, t, s, fill=DARK if i == 1 else FILL)
        if i:
            arrow(ax, [(0.15 + i * 1.88 - 0.23, 0.575), (0.15 + i * 1.88, 0.575)])
    arrow(ax, [(6.62, 1.0), (6.62, 1.22), (2.25, 1.22), (2.25, 1.0)])
    ax.text(4.4, ax.get_ylim()[1] - 1.32, "idle again: ready for the next order", ha="center",
            va="center", fontsize=10, color=INK)
    box(ax, 0.15, 1.5, 7.29, 0.5, "Every new destination triggers a Cooperative A* replan of all robots")
    save(fig, "fig_orders.png")


# Figure: PEAS
def peas():
    fig, ax = canvas(7.6, 3.05)
    box(ax, 0.2, 0.1, 3.5, 0.8, "Performance", "no collisions, all robots arrive,\nlow cost and makespan, fast plans")
    box(ax, 3.9, 0.1, 3.5, 0.8, "Environment", "25 × 19 warehouse grid, shelves,\naisles, docks, other robots")
    box(ax, 0.2, 1.05, 3.5, 0.8, "Actuators", "move up, down, left, right,\nor wait one step")
    box(ax, 3.9, 1.05, 3.5, 0.8, "Sensors", "map, reservation table,\nhuman robot's next move")
    box(ax, 0.2, 2.15, 2.1, 0.75, "Perceive", "map, robots, changes")
    box(ax, 2.75, 2.15, 2.1, 0.75, "Reason", "space-time A* search", fill=DARK)
    box(ax, 5.3, 2.15, 2.1, 0.75, "Act", "follow the planned moves")
    arrow(ax, [(2.3, 2.525), (2.75, 2.525)])
    arrow(ax, [(4.85, 2.525), (5.3, 2.525)])
    save(fig, "fig_peas.png")


# Worked corridor instance, computed with the real planners
def corridor(pocket_x, name):
    grid = Grid(7, 2, {(x, 0) for x in range(7) if x != pocket_x})
    sc = Scenario([(0, 1), (6, 1)], [(5, 1), (1, 1)], 0)
    naive, coop = plan_naive(grid, sc), plan_cooperative(grid, sc)

    fig, axes = plt.subplots(2, 1, figsize=(6.4, 3.6))
    for ax, res, title in ((axes[0], naive, "Naive A*"), (axes[1], coop, "Cooperative A*")):
        ax.set_xlim(-0.1, 7.1)
        ax.set_ylim(-0.1, 2.1)
        ax.set_aspect("equal")
        ax.axis("off")
        for x in range(7):
            for y in range(2):
                blocked = (x, y) in grid.blocked
                ax.add_patch(Rectangle((x, 1 - y), 1, 1, facecolor="#9a9a9a" if blocked else "white",
                                       edgecolor="#777777", lw=0.8))
        colours = ["#d9822b", "#2f6f9f"]
        for i, path in enumerate(res.paths):
            xs = [c[0] + 0.5 + (i * 0.12 - 0.06) for c in path]
            ys = [1 - c[1] + 0.5 + (i * 0.12 - 0.06) for c in path]
            ax.plot(xs, ys, color=colours[i], lw=2)
            sx, sy = sc.starts[i]
            ax.text(sx + 0.5, 1 - sy + 0.5, "AB"[i], ha="center", va="center", fontsize=11,
                    fontweight="bold", color="white",
                    bbox=dict(boxstyle="round,pad=0.25", fc=colours[i], ec="none"))
            gx, gy = sc.goals[i]
            ax.add_patch(plt.Circle((gx + 0.5, 1 - gy + 0.5), 0.3, fill=False, ec=colours[i], lw=1.6))
        for c in res.conflicts:
            for cx, cy in c.cells:
                ax.text(cx + 0.5, 1 - cy + 0.5, "✕", ha="center", va="center", fontsize=18, color="#c62828", fontfamily="DejaVu Sans")
        info = f"SOC {res.sum_of_costs}, makespan {res.makespan}, collisions {len(res.conflicts)}"
        if res.failed:
            info += f", unsolved {len(res.failed)}"
        ax.set_title(f"{title}: {info}", fontsize=10.5, color=INK)
    fig.tight_layout()
    fig.savefig(os.path.join(OUT, name), dpi=DPI, facecolor="white")
    plt.close(fig)
    return naive, coop


if __name__ == "__main__":
    architecture()
    workflow()
    spacetime()
    coop_flow()
    replanning()
    drive_cycle()
    orders()
    peas()
    for p, n in ((4, "fig_corridor.png"), (3, "fig_corridor_fail.png")):
        nv, cp = corridor(p, n)
        print(n, "naive", nv.paths, nv.conflicts)
        print(n, "coop", cp.paths, "failed", cp.failed, "expanded", cp.expanded)
    print("figures written to", OUT)
