"""Single-robot A* search on the warehouse grid (ignores other robots)."""
import heapq
import itertools

from .grid import Cell, Grid


def manhattan(a: Cell, b: Cell) -> int:
    """Admissible heuristic: with 4-directional moves, never overestimates."""
    return abs(a[0] - b[0]) + abs(a[1] - b[1])


def astar(grid: Grid, start: Cell, goal: Cell, trace: list | None = None) -> tuple[list[Cell] | None, int]:
    """Return (path from start to goal inclusive, nodes expanded).
    The path is None when the goal is unreachable. If a list is passed as
    trace, the expanded cells are appended to it in order."""
    counter = itertools.count()  # breaks ties so cells are never compared
    open_heap = [(manhattan(start, goal), 0, next(counter), start)]
    g_cost = {start: 0}
    parent: dict[Cell, Cell | None] = {start: None}
    closed: set[Cell] = set()
    expanded = 0

    while open_heap:
        _, g, _, cell = heapq.heappop(open_heap)
        if cell in closed:
            continue
        closed.add(cell)
        expanded += 1
        if trace is not None:
            trace.append(cell)

        if cell == goal:
            path = []
            node: Cell | None = cell
            while node is not None:
                path.append(node)
                node = parent[node]
            return path[::-1], expanded

        for nxt in grid.neighbors(cell):
            new_g = g + 1
            if new_g < g_cost.get(nxt, float("inf")):
                g_cost[nxt] = new_g
                parent[nxt] = cell
                f = new_g + manhattan(nxt, goal)
                heapq.heappush(open_heap, (f, new_g, next(counter), nxt))

    return None, expanded
