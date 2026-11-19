"""Order mode: a continuous stream of picking jobs, like a real fulfilment centre.

An order names a shelf. The nearest idle robot (true driving distance, found
with BFS) is assigned to it, drives to the aisle cell next to the shelf, picks
the item, carries it to a free cell in the packing dock, and then returns to
the loading dock to wait for the next order. Every time a robot is given a new
destination, the whole team is replanned from the current step (lifelong
multi-agent path finding).

Task allocation is greedy: orders are served first come, first served, each
by the closest idle robot. It is simple and explainable, not optimal.
"""
from dataclasses import dataclass

from .coop_astar import bfs_distances
from .grid import DOCK_WIDTH, Cell

AUTO_RATE = 0.35  # chance per step that a new order arrives while the queue is short


@dataclass
class Order:
    id: int
    shelf: Cell
    created: int
    robot: int | None = None
    stage: str = "queued"  # queued -> to_pick -> to_drop -> done
    pick: Cell | None = None
    drop: Cell | None = None
    done_at: int | None = None


class OrderManager:
    def __init__(self, sim, start: int, auto: bool = True):
        self.sim = sim
        self.rng = sim.rng
        self.auto = auto
        self.started = start
        self.orders: list[Order] = []
        self.next_id = 1
        self.delivered = 0
        self.homing: set[int] = set()  # idle robots driving back to the loading dock

    # ------------------------------------------------------------ queries
    @property
    def queued(self) -> list[Order]:
        return [o for o in self.orders if o.stage == "queued"]

    @property
    def active(self) -> list[Order]:
        return [o for o in self.orders if o.stage in ("to_pick", "to_drop")]

    def task(self, rid: int) -> Order | None:
        return next((o for o in self.active if o.robot == rid), None)

    def open_shelves(self) -> set[Cell]:
        return {o.shelf for o in self.orders if o.stage != "done"}

    def rate(self, n: int) -> float:
        """Orders delivered per 100 steps."""
        return 100 * self.delivered / max(1, n - self.started)

    def describe(self, rid: int) -> str | None:
        o = self.task(rid)
        if o is None:
            return "Idle: heading to the loading dock to wait for an order" if rid in self.homing else "Idle: waiting for an order"
        if o.stage == "to_pick":
            return f"Order #{o.id}: driving to shelf ({o.shelf[0]},{o.shelf[1]}) to pick the item"
        return f"Order #{o.id}: carrying the item to the packing dock"

    # ------------------------------------------------------------ actions
    def add(self, shelf: Cell, n: int) -> tuple[bool, str]:
        if shelf not in self.sim.base.blocked:
            return False, "Click a shelf to place an order"
        if shelf in self.open_shelves():
            return False, "That shelf already has an open order"
        if not self._pick_spots(shelf):
            return False, "That shelf has no free aisle cell next to it"
        o = Order(self.next_id, shelf, n)
        self.next_id += 1
        self.orders.append(o)
        self.sim.log(n, f"Order #{o.id} placed at shelf ({shelf[0]},{shelf[1]})", "info")
        return True, f"Order #{o.id} placed"

    def release(self, rid: int, n: int, why: str) -> None:
        """Put a robot's order back in the queue (robot removed, driven, or re-sent)."""
        self.homing.discard(rid)
        o = self.task(rid)
        if o is None:
            return
        o.robot, o.stage, o.pick, o.drop = None, "queued", None, None
        self.sim.log(n, f"Order #{o.id} back in the queue: {why}", "warn")

    def on_step(self, n: int) -> bool:
        """Advance orders at step n. Returns True if any robot got a new goal."""
        changed = False
        sim = self.sim
        for o in self.active:
            r = sim.robot(o.robot)
            if r is None or r.id == sim.human:
                self.release(o.robot, n, "its robot is gone")
                continue
            target = o.pick if o.stage == "to_pick" else o.drop
            if r.pos(n) != target or r.end_time > n:
                continue
            if o.stage == "to_pick":
                o.stage = "to_drop"
                o.drop = self._choose(self._drop_cells(), target, r.id)
                if o.drop is None:  # packing dock full: wait at the shelf
                    o.stage = "to_pick"
                    continue
                r.goal = o.drop
                sim.log(n, f"Robot {r.id} picked order #{o.id}, heading to packing", "info")
            else:
                o.stage, o.done_at = "done", n
                self.delivered += 1
                park = self._parking(r, n)
                if park is not None:
                    r.goal = park
                    self.homing.add(r.id)
                sim.log(n, f"Robot {r.id} delivered order #{o.id} ({n - o.created} steps after it was placed)", "info")
            changed = True

        for rid in list(self.homing):
            r = sim.robot(rid)
            if r is None or r.arrived(n):
                self.homing.discard(rid)

        if self.auto and len(self.queued) < max(1, len(sim.robots) // 3) and self.rng.random() < AUTO_RATE:
            shelves = [c for c in sim.base.blocked if c not in self.open_shelves() and self._pick_spots(c)]
            if shelves:
                self.add(self.rng.choice(sorted(shelves)), n)

        for o in self.queued:
            changed |= self._assign(o, n)
        return changed

    # ------------------------------------------------------------ internals
    def _assign(self, o: Order, n: int) -> bool:
        sim = self.sim
        busy = {x.robot for x in self.active}
        idle = [r for r in sim.robots
                if r.id not in busy and r.id != sim.human and not r.failed and r.pos(n) is not None]
        if not idle:
            return False
        spots = self._pick_spots(o.shelf)
        if not spots:
            return False
        best = None
        for spot in spots:
            dist = bfs_distances(sim.grid, spot)
            for r in idle:
                d = dist.get(r.pos(n))
                if d is not None and (best is None or d < best[0]):
                    best = (d, r, spot)
        if best is None:
            return False
        d, r, spot = best
        o.robot, o.stage, o.pick = r.id, "to_pick", spot
        r.goal = spot
        self.homing.discard(r.id)
        sim.log(n, f"Order #{o.id} -> Robot {r.id} (nearest idle robot, {d} steps away)", "replan")
        return True

    def _goals(self, ignore: int | None = None) -> set[Cell]:
        return {r.goal for r in self.sim.robots if r.id != ignore}

    def _pick_spots(self, shelf: Cell) -> list[Cell]:
        taken = self._goals()
        return [c for c in self.sim.grid.neighbors(shelf) if c not in taken]

    def _drop_cells(self) -> list[Cell]:
        w = self.sim.base.width
        return [c for c in self.sim.grid.free_cells() if c[0] >= w - DOCK_WIDTH]

    def _choose(self, cells: list[Cell], near: Cell, rid: int) -> Cell | None:
        taken = self._goals(ignore=rid)
        dist = bfs_distances(self.sim.grid, near)
        options = [c for c in cells if c not in taken and c in dist]
        return min(options, key=lambda c: (dist[c], c)) if options else None

    def _parking(self, r, n: int) -> Cell | None:
        """Nearest free loading-dock cell (the robot waits there for the next order)."""
        cells = [c for c in self.sim.grid.free_cells() if c[0] < DOCK_WIDTH]
        others = {o.pos(n) for o in self.sim.robots if o.id != r.id}
        return self._choose([c for c in cells if c not in others], r.pos(n), r.id)
