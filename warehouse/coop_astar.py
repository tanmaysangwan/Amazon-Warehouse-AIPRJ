"""Cooperative A*: A* search over (cell, time) with a shared reservation table.

Idea (Silver, 2005): robots are planned one at a time in priority order. Each
finished path is written into a reservation table. Every later robot searches
the *space-time* graph and treats reserved (cell, time) pairs as obstacles, so
it learns to wait or detour instead of colliding.

Search problem for one robot:
  state    (cell, t)
  actions  move up/down/left/right or wait, each costing 1 time step
  goal     reach the goal cell and stay there forever without being in anyone's way
  h(n)     true shortest-path distance to the goal ignoring other robots
           (BFS from the goal). It never overestimates, so A* stays optimal
           for this one robot, and it is sharper than Manhattan distance
           around shelves.
"""
import heapq
import itertools
from collections import deque

from .grid import Cell, Grid


class ReservationTable:
    """What higher-priority robots have already claimed."""

    def __init__(self):
        self.vertex: set[tuple[Cell, int]] = set()      # (cell, t): occupied at time t
        self.edge: set[tuple[Cell, Cell, int]] = set()  # (a, b, t): moves a->b during t..t+1
        self.parked: dict[Cell, int] = {}               # cell -> time its robot parks there for good
        self.last_visit: dict[Cell, int] = {}           # cell -> last time any robot is on it

    def reserve(self, path: list[Cell]) -> None:
        for t, cell in enumerate(path):
            self.vertex.add((cell, t))
            self.last_visit[cell] = max(self.last_visit.get(cell, -1), t)
        for t, (a, b) in enumerate(zip(path, path[1:])):
            if a != b:
                self.edge.add((a, b, t))
        self.parked[path[-1]] = len(path) - 1  # the robot waits at its goal forever

    def occupied(self, cell: Cell, t: int) -> bool:
        if (cell, t) in self.vertex:
            return True
        return cell in self.parked and t >= self.parked[cell]

    def move_allowed(self, a: Cell, b: Cell, t: int) -> bool:
        """Can a robot go from a (at time t) to b (at time t+1)?
        Blocks sharing a cell and swapping places head-on."""
        if self.occupied(b, t + 1):
            return False
        return (b, a, t) not in self.edge

    def free_forever_from(self, cell: Cell) -> int:
        """Earliest time after which nobody else uses this cell (so a robot may park)."""
        return self.last_visit.get(cell, -1) + 1


def bfs_distances(grid: Grid, goal: Cell) -> dict[Cell, int]:
    """Exact distance from every reachable cell to the goal (the heuristic table)."""
    dist = {goal: 0}
    queue = deque([goal])
    while queue:
        cell = queue.popleft()
        for nxt in grid.neighbors(cell):
            if nxt not in dist:
                dist[nxt] = dist[cell] + 1
                queue.append(nxt)
    return dist


def space_time_astar(
    grid: Grid,
    start: Cell,
    goal: Cell,
    table: ReservationTable,
    dist: dict[Cell, int],
    max_time: int,
) -> tuple[list[Cell] | None, int]:
    """Return (path indexed by time step, states expanded). Path is None if
    no conflict-free route exists within max_time."""
    if start not in dist:  # goal unreachable from here
        return None, 0
    counter = itertools.count()
    h0 = dist[start]
    open_heap = [(h0, h0, next(counter), start, 0)]
    parent: dict[tuple[Cell, int], tuple[Cell, int] | None] = {(start, 0): None}
    closed: set[tuple[Cell, int]] = set()
    can_park_from = table.free_forever_from(goal)
    expanded = 0

    while open_heap:
        _, _, _, cell, t = heapq.heappop(open_heap)
        if (cell, t) in closed:
            continue
        closed.add((cell, t))
        expanded += 1

        if cell == goal and t >= can_park_from:
            path = []
            state: tuple[Cell, int] | None = (cell, t)
            while state is not None:
                path.append(state[0])
                state = parent[state]
            return path[::-1], expanded

        if t >= max_time:
            continue
        # waiting in place is one of the actions
        for nxt in [cell, *grid.neighbors(cell)]:
            state = (nxt, t + 1)
            if state in parent or not table.move_allowed(cell, nxt, t):
                continue
            parent[state] = (cell, t)
            h = dist[nxt]
            # every action costs 1, so g = t + 1; ties prefer states nearer the goal
            heapq.heappush(open_heap, (t + 1 + h, h, next(counter), nxt, t + 1))

    return None, expanded
