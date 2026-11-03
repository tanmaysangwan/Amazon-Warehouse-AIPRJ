"""Warehouse grid: a 2D map of free cells and blocked shelf cells."""
import random
from dataclasses import dataclass

Cell = tuple[int, int]  # (x, y), x grows right, y grows down

DOCK_WIDTH = 3  # free loading columns at the left and right edges


class Grid:
    def __init__(self, width: int, height: int, blocked: set[Cell] | None = None):
        self.width = width
        self.height = height
        self.blocked: set[Cell] = set(blocked or ())

    def in_bounds(self, cell: Cell) -> bool:
        x, y = cell
        return 0 <= x < self.width and 0 <= y < self.height

    def passable(self, cell: Cell) -> bool:
        return self.in_bounds(cell) and cell not in self.blocked

    def neighbors(self, cell: Cell) -> list[Cell]:
        """Free cells reachable in one move (up, down, left, right)."""
        x, y = cell
        candidates = [(x, y - 1), (x, y + 1), (x - 1, y), (x + 1, y)]
        return [c for c in candidates if self.passable(c)]

    def free_cells(self) -> list[Cell]:
        return [
            (x, y)
            for y in range(self.height)
            for x in range(self.width)
            if (x, y) not in self.blocked
        ]


def make_warehouse(width: int = 25, height: int = 19) -> Grid:
    """Shelf blocks (2 wide x 4 tall) separated by one-cell aisles, with free
    dock areas on the left and right. One-cell aisles make head-on meetings
    between robots likely, which is exactly what the project needs to solve."""
    blocked = set()
    for y in range(height):
        for x in range(DOCK_WIDTH, width - DOCK_WIDTH - 1):
            if x % 3 in (1, 2) and y % 6 in (1, 2, 3, 4):
                blocked.add((x, y))
    return Grid(width, height, blocked)


@dataclass
class Scenario:
    starts: list[Cell]
    goals: list[Cell]
    seed: int


def make_scenario(grid: Grid, n_robots: int, seed: int) -> Scenario:
    """Random distinct start cells and distinct goal cells (never a start cell)."""
    rng = random.Random(seed)
    free = grid.free_cells()
    starts = rng.sample(free, n_robots)
    taken = set(starts)
    goals = rng.sample([c for c in free if c not in taken], n_robots)
    return Scenario(starts, goals, seed)
