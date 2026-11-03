"""Detect collisions between robot paths.

Every path is indexed by time step. A robot that has reached its goal keeps
sitting on it, so other robots driving through it still count as a collision."""
from dataclasses import dataclass

from .grid import Cell


@dataclass(frozen=True)
class Conflict:
    kind: str  # "vertex": same cell at the same time, "swap": passing head-on
    agents: tuple[int, int]
    time: int
    cells: tuple[Cell, ...]  # one cell for vertex, two cells for swap

    @property
    def at(self) -> float:
        """Moment the collision happens (a swap happens mid-step)."""
        return self.time + (0.5 if self.kind == "swap" else 0.0)


def _pos(path: list[Cell], t: int) -> Cell:
    return path[min(t, len(path) - 1)]


def find_conflicts(paths: list[list[Cell]]) -> list[Conflict]:
    horizon = max(len(p) for p in paths)
    found = []
    for t in range(horizon):
        for i in range(len(paths)):
            for j in range(i + 1, len(paths)):
                a, b = _pos(paths[i], t), _pos(paths[j], t)
                if a == b:
                    found.append(Conflict("vertex", (i, j), t, (a,)))
                a2, b2 = _pos(paths[i], t + 1), _pos(paths[j], t + 1)
                if a != b and a == b2 and b == a2:
                    found.append(Conflict("swap", (i, j), t, (a, b)))
    return found
