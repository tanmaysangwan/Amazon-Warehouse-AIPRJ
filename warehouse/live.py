"""Live simulation: the world can change while the robots are moving.

The planners in planners.py solve a scenario once, from time 0. Here the user
can drop a crate, give a robot a new goal, or add and remove robots at any
moment. Each change happens at the next whole time step k:

  1. every robot keeps the route it already drove up to step k,
  2. its cell at step k becomes its new start,
  3. the selected planner solves the new problem from step k,
  4. the new routes are joined onto the old ones.

Robots keep stable ids (1, 2, 3, ...) so removing one does not renumber the
others. Collisions that already happened stay in the history.

If the user edits at a step earlier than the latest change (after stepping
back), the timeline after that step is rewritten: crates and robots added
later are moved to the edit step when there is room, or dropped otherwise.
"""
import math
import random
from dataclasses import dataclass, field

from .astar import astar
from .conflicts import Conflict
from .coop_astar import ReservationTable, bfs_distances, space_time_astar
from .grid import Cell, Grid, Scenario
from .orders import OrderManager
from .planners import PLANNERS

MOVES = {"up": (0, -1), "down": (0, 1), "left": (-1, 0), "right": (1, 0)}

MAX_ROBOTS = 30
MAX_EVENTS = 200
# Fewer repair attempts than the offline planner (10), so that a boxed-in robot
# cannot freeze the animation; it is retried anyway at the next change.
LIVE_RETRIES = 3


@dataclass
class Robot:
    id: int
    goal: Cell
    born: int           # time step the robot appeared
    path: list[Cell]    # path[i] is the robot's cell at time born + i
    failed: bool = False

    def pos(self, t: int) -> Cell | None:
        if t < self.born:
            return None
        return self.path[min(t - self.born, len(self.path) - 1)]

    @property
    def end_time(self) -> int:
        return self.born + len(self.path) - 1

    def arrived(self, t: float) -> bool:
        return self.path[-1] == self.goal and t >= self.end_time


@dataclass
class Event:
    t: int
    text: str
    kind: str = "info"  # info | replan | warn | error


@dataclass
class ReplanReport:
    k: int
    changed: list[tuple[int, int]] = field(default_factory=list)  # (robot id, change in arrival time)
    runtime_ms: float = 0.0
    failed: list[int] = field(default_factory=list)               # robot ids with no route


class LiveSim:
    def __init__(self, grid: Grid, scenario: Scenario, planner: str = "Cooperative A*"):
        self.base = grid
        self.planner_name = planner
        self.obstacles: dict[Cell, int] = {}  # crate cell -> step it was placed
        self.robots = [Robot(i + 1, g, 0, [s]) for i, (s, g) in enumerate(zip(scenario.starts, scenario.goals))]
        self.next_id = len(self.robots) + 1
        self.conflicts: list[Conflict] = []   # agents are robot ids, times are absolute
        self.events: list[Event] = []
        self.order: list[int] = []            # robot ids in planning priority (cooperative only)
        self.replans = 0
        self.expanded = 0
        self.last_ms = 0.0
        self.rng = random.Random(scenario.seed)
        self.human: int | None = None         # robot the user is driving
        self.human_goal: Cell | None = None   # its goal before the user took over
        self.orders: OrderManager | None = None
        self.last_k = 0                       # step of the latest replan
        self.bump: str | None = None          # why the driven robot could not move
        report = self._replan(0)
        self.last_report = report
        self.log(0, f"{planner}: planned {len(self.robots)} robots in {report.runtime_ms:.1f} ms", "replan")

    # ------------------------------------------------------------ queries
    @property
    def grid(self) -> Grid:
        return Grid(self.base.width, self.base.height, self.base.blocked | set(self.obstacles))

    @property
    def total_time(self) -> int:
        return max((r.end_time for r in self.robots), default=0)

    @property
    def sum_of_costs(self) -> int:
        return sum(len(r.path) - 1 for r in self.robots)

    def robot(self, rid: int) -> Robot | None:
        return next((r for r in self.robots if r.id == rid), None)

    def robot_at(self, cell: Cell, t: float) -> Robot | None:
        """The robot drawn on this cell at (fractional) time t."""
        step = int(round(t))
        return next((r for r in self.robots if r.pos(step) == cell), None)

    def visible_obstacles(self, t: float) -> list[Cell]:
        return [c for c, placed in self.obstacles.items() if placed <= math.ceil(t - 1e-6)]

    def log(self, t: int, text: str, kind: str = "info") -> None:
        self.events.append(Event(t, text, kind))
        del self.events[:-MAX_EVENTS]

    @staticmethod
    def commit_step(t: float) -> int:
        """The whole time step a change made at time t takes effect."""
        return max(0, math.ceil(t - 1e-6))

    def _occupied(self, cell: Cell, t: float, ignore: int | None = None) -> Robot | None:
        """Robot on this cell now or at the commit step."""
        for step in {int(t), self.commit_step(t)}:
            for r in self.robots:
                if r.id != ignore and r.pos(step) == cell:
                    return r
        return None

    def _goal_owner(self, cell: Cell, ignore: int | None = None) -> Robot | None:
        return next((r for r in self.robots if r.goal == cell and r.id not in (ignore, self.human)), None)

    @property
    def live(self) -> bool:
        """True while time keeps running on its own: a robot is driven or orders are on."""
        return self.human is not None or self.orders is not None

    # ------------------------------------------------------------ actions
    # Each action returns (ok, message). The message is also written to the log.
    def toggle_obstacle(self, cell: Cell, t: float) -> tuple[bool, str]:
        k = self.commit_step(t)
        if not self.base.in_bounds(cell) or cell in self.base.blocked:
            return self._refuse(k, "Crates go on the floor, not on shelves")
        if cell in self.obstacles:
            del self.obstacles[cell]
            return self._apply(k, f"Crate removed at {_c(cell)}")
        if (r := self._goal_owner(cell)) is not None:
            return self._refuse(k, f"Can't block {_c(cell)}: it is Robot {r.id}'s goal")
        if (r := self._occupied(cell, t)) is not None:
            return self._refuse(k, f"Can't drop a crate on Robot {r.id}")
        self.obstacles[cell] = k
        return self._apply(k, f"Crate dropped at {_c(cell)}")

    def set_goal(self, rid: int, cell: Cell, t: float) -> tuple[bool, str]:
        k = self.commit_step(t)
        r = self.robot(rid)
        if r is None:
            return self._refuse(k, f"Robot {rid} no longer exists")
        if not self.grid.passable(cell):
            return self._refuse(k, f"{_c(cell)} is blocked, pick a floor cell")
        if cell == r.goal:
            return self._refuse(k, f"Robot {rid} is already going to {_c(cell)}")
        if rid == self.human:
            return self._refuse(k, f"You are driving Robot {rid}: steer it with the arrow keys")
        if (o := self._goal_owner(cell, ignore=rid)) is not None:
            return self._refuse(k, f"{_c(cell)} is already Robot {o.id}'s goal")
        if self.orders is not None:
            self.orders.release(rid, k, f"Robot {rid} was sent elsewhere")
        r.goal = cell
        return self._apply(k, f"Robot {rid} sent to {_c(cell)}")

    def add_robot(self, cell: Cell, t: float, goal: Cell | None = None) -> tuple[bool, str]:
        k = self.commit_step(t)
        if len(self.robots) >= MAX_ROBOTS:
            return self._refuse(k, f"At most {MAX_ROBOTS} robots")
        if not self.grid.passable(cell):
            return self._refuse(k, f"{_c(cell)} is blocked, pick a floor cell")
        if (r := self._occupied(cell, t)) is not None:
            return self._refuse(k, f"Robot {r.id} is already there")
        if goal is None:
            goal = self._random_goal(cell, k)
            if goal is None:
                return self._refuse(k, "No free goal cell left for a new robot")
        rid = self.next_id
        self.next_id += 1
        self.robots.append(Robot(rid, goal, k, [cell]))
        return self._apply(k, f"Robot {rid} added at {_c(cell)}, goal {_c(goal)}")

    def remove_robot(self, rid: int, t: float) -> tuple[bool, str]:
        k = self.commit_step(t)
        r = self.robot(rid)
        if r is None:
            return self._refuse(k, f"Robot {rid} no longer exists")
        if self.orders is not None:
            self.orders.release(rid, k, f"Robot {rid} was removed")
        if rid == self.human:
            self.human = None
        self.robots.remove(r)
        self.order = [i for i in self.order if i != rid]
        return self._apply(k, f"Robot {rid} removed")

    def set_planner(self, name: str, t: float) -> tuple[bool, str]:
        k = self.commit_step(t)
        self.planner_name = name
        return self._apply(k, f"Switched to {name}")

    # ------------------------------------------------------------ drive mode
    def take_control(self, rid: int, t: float) -> tuple[bool, str]:
        """The user drives this robot; the planner treats it as a moving obstacle."""
        k = self.commit_step(t)
        self._rebase(k)
        r = self.robot(rid)
        if r is None or r.pos(k) is None:
            return self._refuse(k, "Click a robot to drive it")
        if self.human == rid:
            return self._refuse(k, f"You are already driving Robot {rid}")
        if self.human is not None:
            self._release(k)
        if self.orders is not None:
            self.orders.release(rid, k, f"you took over Robot {rid}")
        self.human, self.human_goal = rid, r.goal
        r.path = [r.pos(s) for s in range(r.born, k + 1)]
        r.goal, r.failed = r.pos(k), False
        return self._apply(k, f"You are driving Robot {rid}")

    def release_control(self, t: float) -> tuple[bool, str]:
        k = self.commit_step(t)
        if self.human is None:
            return self._refuse(k, "You are not driving a robot")
        rid = self._release(k)
        return self._apply(k, f"Robot {rid} is back on autopilot")

    def _release(self, k: int) -> int:
        r = self.robot(self.human)
        self.human = None
        goal = self.human_goal
        if goal is None or not self.grid.passable(goal) or self._goal_owner(goal, ignore=r.id):
            goal = self._random_goal(r.pos(k), k) or r.pos(k)
        r.goal = goal
        return r.id

    # ------------------------------------------------------------ live steps
    def tick(self, n: int, move: str | None = None) -> ReplanReport | None:
        """Called once for every whole step n while the simulation is live, as the
        animation reaches it. Decides the driven robot's move n -> n+1, advances
        orders, and replans everyone from step n if anything changed."""
        changed = False
        if self.orders is not None:
            changed |= self.orders.on_step(n)
        self.bump = None
        r = self.robot(self.human) if self.human is not None else None
        if r is not None and r.pos(n) is not None:
            here = r.pos(n)
            target = here
            if move in MOVES:
                dx, dy = MOVES[move]
                cell = (here[0] + dx, here[1] + dy)
                blocker = next((o for o in self.robots if o.id != r.id and o.pos(n) == cell), None)
                if not self.grid.passable(cell):
                    self.bump = "There is a wall or crate there"
                elif blocker is not None:
                    self.bump = f"Brake! Robot {blocker.id} is in the way"
                else:
                    target = cell
            new = [r.pos(s) for s in range(r.born, n + 1)] + ([target] if target != here else [])
            if _trimmed(new) != _trimmed(r.path):
                r.path, r.goal = new, target
                changed = True
        if not changed:
            return None
        report = self._replan(n)
        self.last_report = report
        moved = [(rid, d) for rid, d in report.changed if rid != self.human]
        if self.human is not None and moved and any(d for _, d in moved):
            names = ", ".join(f"R{rid} {d:+d}" if d else f"R{rid}" for rid, d in moved[:4])
            self.log(n, f"Dodging you: {names}", "replan")
        return report

    def start_orders(self, t: float) -> tuple[bool, str]:
        k = self.commit_step(t)
        if self.orders is not None:
            return self._refuse(k, "Order mode is already on")
        self._rebase(k)  # robots added after step k must exist at k before they get goals
        self.orders = OrderManager(self, k)
        for r in self.robots:
            if r.id != self.human:
                park = self.orders._parking(r, k)
                if park is not None:
                    r.goal = park
                    self.orders.homing.add(r.id)
        return self._apply(k, "Order mode on: robots return to the loading dock and wait for orders")

    def stop_orders(self, t: float) -> tuple[bool, str]:
        k = self.commit_step(t)
        if self.orders is None:
            return self._refuse(k, "Order mode is off")
        done = self.orders.delivered
        self.orders = None
        self.log(k, f"Order mode off after {done} deliveries", "info")
        return True, "Order mode off"

    def add_order(self, shelf: Cell, t: float) -> tuple[bool, str]:
        k = self.commit_step(t)
        if self.orders is None:
            return self._refuse(k, "Turn on order mode first")
        ok, text = self.orders.add(shelf, k)
        if not ok:
            return self._refuse(k, text)
        return True, text

    # ------------------------------------------------------------ search view
    def search_trace(self, rid: int) -> dict | None:
        """Re-run the search that planned this robot at the latest replan, recording
        every state it expanded. Returns None for a robot the user drives or one
        with no route. The recorded path is the robot's actual plan."""
        r = self.robot(rid)
        k = self.last_k
        if r is None or rid == self.human or r.failed or r.pos(k) is None:
            return None
        grid = self.grid
        start = r.pos(k)
        trace = {"k": k, "start": start, "goal": r.goal, "planner": self.planner_name}
        if self.planner_name == "Naive A*":
            cells: list[Cell] = []
            path, _ = astar(grid, start, r.goal, trace=cells)
            trace["expanded"] = [(c, None) for c in cells]
            trace["rejected"] = []
        else:
            table = ReservationTable()
            alive = [o for o in self.robots if o.pos(k) is not None]
            if self.human is not None:
                h = self.robot(self.human)
                table.reserve(h.path[k - h.born:] or [h.path[-1]])
            for o in alive:
                if o.failed:
                    table.reserve([o.pos(k)])
            for oid in self.order[:self.order.index(rid)] if rid in self.order else []:
                o = self.robot(oid)
                table.reserve(o.path[k - o.born:] or [o.path[-1]])
            max_time = 3 * (grid.width + grid.height) + 2 * len(alive)
            path, _ = space_time_astar(grid, start, r.goal, table, bfs_distances(grid, r.goal),
                                       max_time, trace=trace, quick_fail=True)
        trace["path"] = path or []
        return trace

    # ------------------------------------------------------------ explaining
    def explain(self, rid: int, t: float) -> list[str]:
        """Plain-language lines on what this robot is doing and why."""
        r = self.robot(rid)
        if r is None:
            return []
        if rid == self.human:
            return ["You are driving this robot (arrow keys or WASD).",
                    "The AI treats it as a moving obstacle and replans the others every step."]
        step = int(t)
        here = r.pos(step)
        if here is None:
            return [f"Appears at step {r.born}"]
        coop = self.planner_name == "Cooperative A*"
        lines = []
        if coop and rid in self.order:
            p = self.order.index(rid) + 1
            lines.append(f"Priority {p} of {len(self.order)}: planned {_ordinal(p)}, "
                         "so robots planned before it own their cells first")
        elif not coop:
            lines.append("Naive A*: plans alone and ignores every other robot")

        if self.orders is not None and (task := self.orders.describe(rid)):
            lines.append(task)
        dist = bfs_distances(self.grid, r.goal)
        if r.failed:
            lines.append("No collision-free route: it stays put and the others drive around it")
        elif r.arrived(t):
            lines.append(f"Arrived at its goal {_c(r.goal)} at step {r.end_time}")
        elif here == r.goal:
            lines.append(f"On its goal {_c(r.goal)}, but a robot planned earlier needs this cell later, "
                         f"so it will step aside and settle at step {r.end_time}")
        else:
            left = r.end_time - step
            best = dist.get(here)
            extra = f" (shortest possible {best}, +{left - best} for waiting/detours)" if best is not None else ""
            lines.append(f"{left} steps to goal {_c(r.goal)}{extra}")
            nxt = r.pos(step + 1)
            if nxt == here:
                lines.append(self._why_waiting(r, step, dist))
        hits = sum(rid in c.agents for c in self.conflicts if c.at <= t)
        if hits:
            lines.append(f"Collisions so far: {hits}")
        return lines

    def _why_waiting(self, r: Robot, step: int, dist: dict[Cell, int]) -> str:
        here = r.pos(step)
        if here not in dist:
            return "Waiting: its goal cannot be reached from here"
        wanted = [c for c in self.grid.neighbors(here) if dist.get(c) == dist[here] - 1]
        for cell in wanted:
            for o in self.robots:
                if o.id == r.id:
                    continue
                if o.pos(step + 1) == cell:
                    return f"Waiting: Robot {o.id} has {_c(cell)} reserved at step {step + 1}"
                if o.pos(step) == cell and o.pos(step + 1) == here:
                    return f"Waiting: Robot {o.id} is coming head-on through {_c(cell)}"
        return "Waiting: its shortest route is reserved further ahead, so it waits here instead"

    # ------------------------------------------------------------ internals
    def _refuse(self, k: int, text: str) -> tuple[bool, str]:
        self.log(k, text, "warn")
        return False, text

    def _apply(self, k: int, text: str) -> tuple[bool, str]:
        report = self._replan(k)
        self.last_report = report
        changed = len(report.changed)
        detail = ""
        if changed:
            shown = ", ".join(f"R{rid} {d:+d}" if d else f"R{rid}" for rid, d in report.changed[:4])
            more = f" +{changed - 4} more" if changed > 4 else ""
            detail = f" -> {changed} re-routed ({shown}{more})"
        else:
            detail = " -> no route changed"
        self.log(k, f"{text}{detail}, {report.runtime_ms:.1f} ms", "replan")
        for rid in report.failed:
            self.log(k, f"Robot {rid} has no collision-free route", "error")
        return True, text

    def _rebase(self, k: int) -> None:
        """Rewrite the timeline after step k (only matters when editing in the past)."""
        for r in [r for r in self.robots if r.born > k]:
            spawn = r.path[0]
            taken = any(o.born <= k and o.pos(k) == spawn for o in self.robots if o is not r)
            if taken or spawn in self.obstacles and self.obstacles[spawn] <= k:
                self.robots.remove(r)
                self.log(k, f"Robot {r.id} dropped: its spawn cell is taken at step {k}", "warn")
            else:
                r.born, r.path = k, [spawn]
        for cell, placed in list(self.obstacles.items()):
            if placed > k:
                if any(r.pos(k) == cell for r in self.robots):
                    del self.obstacles[cell]
                    self.log(k, f"Crate at {_c(cell)} dropped: a robot is there at step {k}", "warn")
                else:
                    self.obstacles[cell] = k
        self.conflicts = [c for c in self.conflicts if c.time < k]

    def _replan(self, k: int) -> ReplanReport:
        self._rebase(k)
        report = ReplanReport(k)
        if not self.robots:
            self.order = []
            return report
        fresh = {r.id for r in self.robots if r.born == k and len(r.path) == 1}  # just added
        old_end = {r.id: r.end_time for r in self.robots}
        old_future = {r.id: [r.pos(s) for s in range(k, r.end_time + 1)] for r in self.robots}
        starts = [r.pos(k) for r in self.robots]
        goals = [r.goal for r in self.robots]
        fixed = {i: (r.path[k - r.born:] or [r.path[-1]]) for i, r in enumerate(self.robots) if r.id == self.human}
        options = {"fixed": fixed}
        if self.planner_name == "Cooperative A*":
            options.update(max_retries=LIVE_RETRIES, quick_fail=True)
        result = PLANNERS[self.planner_name](self.grid, Scenario(starts, goals, 0), **options)

        for i, r in enumerate(self.robots):
            prefix = [r.pos(s) for s in range(r.born, k)]
            r.path = prefix + result.paths[i]
            r.failed = i in result.failed
            if r.id not in fresh and _trimmed(old_future[r.id]) != _trimmed(result.paths[i]):
                report.changed.append((r.id, r.end_time - old_end[r.id]))
        ids = [r.id for r in self.robots]
        self.conflicts += [Conflict(c.kind, (ids[c.agents[0]], ids[c.agents[1]]), c.time + k, c.cells)
                           for c in result.conflicts]
        self.order = [ids[i] for i in result.order]
        report.failed = [ids[i] for i in result.failed]
        report.runtime_ms = result.runtime_ms
        self.replans += 1
        self.last_k = k
        self.expanded += result.expanded
        self.last_ms = result.runtime_ms
        return report

    def _random_goal(self, start: Cell, k: int) -> Cell | None:
        dist = bfs_distances(self.grid, start)
        taken = {r.goal for r in self.robots} | {r.pos(k) for r in self.robots} | {start}
        options = [c for c in dist if c not in taken]
        return self.rng.choice(options) if options else None


def _c(cell: Cell) -> str:
    return f"({cell[0]},{cell[1]})"


def _trimmed(path: list[Cell]) -> list[Cell]:
    """A path without the trailing repeats of its last cell (parking)."""
    end = len(path)
    while end > 1 and path[end - 1] == path[end - 2]:
        end -= 1
    return path[:end]


def _ordinal(n: int) -> str:
    suffix = "th" if 10 <= n % 100 <= 20 else {1: "st", 2: "nd", 3: "rd"}.get(n % 10, "th")
    return f"{n}{suffix}"
