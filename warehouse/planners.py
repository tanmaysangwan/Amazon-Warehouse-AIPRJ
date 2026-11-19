"""The two planners the visualizer compares, plus the metrics both report."""
import time
from dataclasses import dataclass, field

from .astar import astar, manhattan
from .conflicts import Conflict, find_conflicts
from .coop_astar import ReservationTable, bfs_distances, space_time_astar
from .grid import Cell, Grid, Scenario


ORDERS = ("longest_first", "shortest_first", "index")
HEURISTICS = ("true_distance", "manhattan")


@dataclass
class PlanResult:
    name: str
    paths: list[list[Cell]]
    goals: list[Cell]
    expanded: int
    runtime_ms: float
    failed: list[int] = field(default_factory=list)   # robots that found no route
    retries: int = 0
    conflicts: list[Conflict] = field(default_factory=list)
    order: list[int] = field(default_factory=list)    # planning priority (cooperative only)

    @property
    def makespan(self) -> int:
        """Time until the last robot arrives."""
        return max(len(p) - 1 for p in self.paths)

    @property
    def sum_of_costs(self) -> int:
        return sum(len(p) - 1 for p in self.paths)

    def reached(self, i: int) -> bool:
        return self.paths[i][-1] == self.goals[i]


def plan_naive(grid: Grid, scenario: Scenario, fixed: dict[int, list[Cell]] | None = None) -> PlanResult:
    """Baseline: each robot runs plain A* and ignores everyone else.
    Robots in fixed (index -> path) are not planned; they follow the given path."""
    fixed = fixed or {}
    t0 = time.perf_counter()
    paths, failed, expanded = [], [], 0
    for i, (start, goal) in enumerate(zip(scenario.starts, scenario.goals)):
        if i in fixed:
            paths.append(list(fixed[i]))
            continue
        path, n = astar(grid, start, goal)
        expanded += n
        if path is None:
            failed.append(i)
        paths.append(path or [start])
    result = PlanResult("Naive A*", paths, scenario.goals, expanded,
                        (time.perf_counter() - t0) * 1000, failed)
    result.conflicts = find_conflicts(paths)
    return result


def plan_cooperative(
    grid: Grid,
    scenario: Scenario,
    order: str = "longest_first",
    heuristic: str = "true_distance",
    max_retries: int = 10,
    fixed: dict[int, list[Cell]] | None = None,
    quick_fail: bool = False,
) -> PlanResult:
    """Cooperative A*: plan robots one by one in priority order, each avoiding
    the reservation table built from the robots planned before it.

    order      "longest_first" (default) minimises the time until the last robot arrives,
               "shortest_first" minimises total path length, "index" uses robot numbers.
    heuristic  "true_distance" (exact distance ignoring other robots) or "manhattan".

    Priority matters: a robot parked in a narrow aisle can block later robots,
    so the method is not complete. Repair strategy when a robot finds no route:
      1. promote it to the front of the queue and replan (up to max_retries);
      2. if that still fails, declare it unsolved. It stays at its start cell,
         and that cell is reserved *before* anyone else is planned so the other
         robots drive around it instead of through it.

    fixed      index -> path for robots that are not planned (a robot the user
               drives). Their paths are reserved first, and they are assumed to
               stay on their last cell afterwards.
    quick_fail passed to space_time_astar (see there); same plans, faster failures."""
    if order not in ORDERS or heuristic not in HEURISTICS:
        raise ValueError(f"order must be one of {ORDERS}, heuristic one of {HEURISTICS}")
    fixed = fixed or {}
    t0 = time.perf_counter()
    n = len(scenario.starts)
    dists = [bfs_distances(grid, g) for g in scenario.goals]
    if heuristic == "manhattan":
        h_tables = [{c: manhattan(c, g) for c in dists[i]} for i, g in enumerate(scenario.goals)]
    else:
        h_tables = dists
    max_time = 3 * (grid.width + grid.height) + 2 * n

    # a goal in a different part of the map can never be reached
    unsolved = {i for i in range(n) if scenario.starts[i] not in dists[i] and i not in fixed}
    # nor a goal that a fixed robot is parked on, or one walled off by parked fixed robots
    # (checked cheaply here, instead of letting space-time A* search every time step)
    parked = {path[-1] for path in fixed.values()}
    if parked:
        walled = Grid(grid.width, grid.height, grid.blocked | parked)
        for i in range(n):
            if i in fixed or i in unsolved:
                continue
            if scenario.goals[i] in parked or scenario.starts[i] not in bfs_distances(walled, scenario.goals[i]):
                unsolved.add(i)

    priority = [i for i in range(n) if i not in fixed]
    if order != "index":
        trip_length = lambda i: dists[i].get(scenario.starts[i], 0)  # noqa: E731
        priority.sort(key=trip_length, reverse=order == "longest_first")

    expanded = 0
    retries = 0
    while True:
        table = ReservationTable()
        paths: list[list[Cell] | None] = [None] * n
        for r, path in fixed.items():
            paths[r] = list(path)
            table.reserve(paths[r])
        for r in sorted(unsolved):  # unsolved robots sit still, so plan around them
            paths[r] = [scenario.starts[r]]
            table.reserve(paths[r])
        newly_failed = None
        for r in priority:
            if r in unsolved:
                continue
            path, e = space_time_astar(grid, scenario.starts[r], scenario.goals[r],
                                       table, h_tables[r], max_time, quick_fail=quick_fail)
            expanded += e
            if path is None:
                newly_failed = r
                break
            table.reserve(path)
            paths[r] = path
        if newly_failed is None:
            break
        if retries < max_retries:
            priority.remove(newly_failed)
            priority.insert(0, newly_failed)
            retries += 1
        else:
            unsolved.add(newly_failed)  # give up on it and replan around it

    result = PlanResult("Cooperative A*", paths, scenario.goals, expanded,
                        (time.perf_counter() - t0) * 1000, sorted(unsolved), retries)
    result.order = [r for r in priority if r not in unsolved]
    result.conflicts = find_conflicts(paths)
    return result


PLANNERS = {
    "Cooperative A*": plan_cooperative,
    "Naive A*": plan_naive,
}
