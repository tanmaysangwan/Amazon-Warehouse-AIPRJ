"""Tests for live replanning (warehouse/live.py)."""
import unittest

from warehouse.conflicts import find_conflicts
from warehouse.coop_astar import bfs_distances
from warehouse.grid import make_scenario, make_warehouse
from warehouse.live import LiveSim


def full_paths(sim):
    """Paths of robots alive from step 0, indexed by absolute time."""
    return [r.path for r in sim.robots if r.born == 0]


def valid(grid, path):
    return all(a == b or b in grid.neighbors(a) for a, b in zip(path, path[1:]))


class LiveReplanning(unittest.TestCase):
    def setUp(self):
        self.grid = make_warehouse()
        self.sim = LiveSim(self.grid, make_scenario(self.grid, 10, 3))

    def busy_cell(self, k):
        """A floor cell some robot will drive over after step k, not anyone's goal."""
        goals = {r.goal for r in self.sim.robots}
        here = {r.pos(k) for r in self.sim.robots} | {r.pos(k - 1) for r in self.sim.robots}
        for r in self.sim.robots:
            for s in range(k + 2, r.end_time):
                c = r.pos(s)
                if c not in goals and c not in here:
                    return c
        self.fail("no busy cell")

    def test_initial_plan_is_collision_free(self):
        self.assertEqual(self.sim.conflicts, [])
        for r in self.sim.robots:
            self.assertEqual(r.path[-1], r.goal)

    def test_crate_mid_run_keeps_history_and_is_avoided(self):
        k = 4
        before = {r.id: r.path[:k + 1] for r in self.sim.robots}
        cell = self.busy_cell(k)
        ok, _ = self.sim.toggle_obstacle(cell, k - 0.4)  # takes effect at step k
        self.assertTrue(ok)
        for r in self.sim.robots:
            self.assertEqual(r.path[:k + 1], before[r.id], "the past must not change")
            self.assertNotIn(cell, r.path[k:], f"robot {r.id} drives through the crate")
            self.assertTrue(valid(self.sim.grid, r.path[k:]))
        self.assertEqual(self.sim.conflicts, [])
        self.assertEqual(find_conflicts(full_paths(self.sim)), [])

    def test_refuses_crate_on_robot_goal_or_shelf(self):
        r = self.sim.robots[0]
        self.assertFalse(self.sim.toggle_obstacle(r.goal, 0)[0])
        self.assertFalse(self.sim.toggle_obstacle(r.pos(0), 0)[0])
        self.assertFalse(self.sim.toggle_obstacle(next(iter(self.grid.blocked)), 0)[0])
        self.assertEqual(self.sim.obstacles, {})

    def test_crate_toggles_off(self):
        cell = self.busy_cell(2)
        self.sim.toggle_obstacle(cell, 2)
        self.sim.toggle_obstacle(cell, 3)
        self.assertEqual(self.sim.obstacles, {})

    def test_new_goal(self):
        r = self.sim.robots[2]
        target = next(c for c in self.grid.free_cells()
                      if all(c != o.goal and c != o.pos(5) for o in self.sim.robots))
        self.assertTrue(self.sim.set_goal(r.id, target, 5)[0])
        self.assertEqual(r.path[-1], target)
        self.assertEqual(self.sim.conflicts, [])

    def test_goal_taken_is_refused(self):
        a, b = self.sim.robots[:2]
        self.assertFalse(self.sim.set_goal(a.id, b.goal, 0)[0])

    def test_add_and_remove_robot(self):
        free = next(c for c in self.grid.free_cells()
                    if all(c != o.pos(6) and c != o.pos(5) and c != o.goal for o in self.sim.robots))
        self.assertTrue(self.sim.add_robot(free, 5.5)[0])
        new = self.sim.robots[-1]
        self.assertEqual((new.id, new.born, new.path[0]), (11, 6, free))
        self.assertEqual(new.path[-1], new.goal)
        self.assertEqual(self.sim.conflicts, [])
        self.assertTrue(self.sim.remove_robot(3, 7)[0])
        self.assertIsNone(self.sim.robot(3))
        self.assertEqual([r.id for r in self.sim.robots], [1, 2, 4, 5, 6, 7, 8, 9, 10, 11])

    def test_naive_after_switch_can_collide_cooperative_never(self):
        sim = LiveSim(self.grid, make_scenario(self.grid, 15, 1), "Naive A*")
        self.assertTrue(sim.conflicts)
        sim.set_planner("Cooperative A*", 0)
        self.assertEqual(sim.conflicts, [])

    def test_editing_the_past_rewrites_the_future(self):
        cell = self.busy_cell(8)
        self.sim.toggle_obstacle(cell, 8)
        self.sim.toggle_obstacle(self.busy_cell(2), 2)  # stepped back to 2 and edited again
        self.assertEqual(self.sim.obstacles[cell], 2)  # the later crate now exists from step 2
        self.assertEqual(self.sim.conflicts, [])

    def test_explain_waiting_robot(self):
        for seed in range(30):
            sim = LiveSim(self.grid, make_scenario(self.grid, 15, seed))
            for r in sim.robots:
                for s in range(r.born, r.end_time):
                    if r.pos(s) == r.pos(s + 1) and r.pos(s) != r.goal:
                        lines = sim.explain(r.id, s)
                        self.assertTrue(any(line.startswith("Waiting") for line in lines), lines)
                        self.assertTrue(lines[0].startswith("Priority"))
                        return
        self.fail("no waiting robot found")



class DriveMode(unittest.TestCase):
    def setUp(self):
        self.grid = make_warehouse()
        self.sim = LiveSim(self.grid, make_scenario(self.grid, 12, 4))
        self.me = self.sim.robots[0]
        self.sim.take_control(self.me.id, 0)

    def test_driven_robot_follows_the_keys_and_nobody_hits_it(self):
        moves = ["right", "right", "down", "down", "left", None, "up", "right"] * 4
        for n, move in enumerate(moves):
            here = self.me.pos(n)
            self.sim.tick(n, move)
            nxt = self.me.pos(n + 1)
            if self.sim.bump is None and move is not None:
                dx, dy = {"up": (0, -1), "down": (0, 1), "left": (-1, 0), "right": (1, 0)}[move]
                self.assertEqual(nxt, (here[0] + dx, here[1] + dy))
            else:
                self.assertEqual(nxt, here)
            self.assertEqual(self.sim.conflicts, [], f"step {n}")

    def test_release_restores_autopilot(self):
        goal = self.sim.human_goal
        self.sim.tick(0, "right")
        self.assertTrue(self.sim.release_control(1)[0])
        self.assertIsNone(self.sim.human)
        self.assertEqual(self.me.goal, goal)
        self.assertEqual(self.me.path[-1], goal)

    def test_naive_robots_ignore_the_driver(self):
        sim = LiveSim(self.grid, make_scenario(self.grid, 12, 4), "Naive A*")
        me = sim.robots[0]
        sim.take_control(me.id, 0)
        for n in range(40):  # park on the busiest cell next to us and wait
            sim.tick(n, None)
        others = [r for r in sim.robots if r.id != me.id]
        crossing = any(me.pos(0) in r.path for r in others)
        hit_me = [c for c in sim.conflicts if me.id in c.agents]
        self.assertEqual(bool(hit_me), crossing)


class OrderMode(unittest.TestCase):
    def test_orders_get_delivered_without_collisions(self):
        grid = make_warehouse()
        sim = LiveSim(grid, make_scenario(grid, 10, 2))
        sim.start_orders(0)
        shelf = sorted(grid.blocked)[30]
        self.assertTrue(sim.add_order(shelf, 0)[0])
        self.assertFalse(sim.add_order(shelf, 0)[0], "one open order per shelf")
        self.assertFalse(sim.add_order((0, 0), 0)[0], "orders go on shelves")
        for n in range(300):
            sim.tick(n)
            self.assertEqual(sim.conflicts, [], f"step {n}")
            goals = [r.goal for r in sim.robots]
            self.assertEqual(len(goals), len(set(goals)), f"step {n}")
        first = sim.orders.orders[0]
        self.assertEqual(first.stage, "done")
        self.assertGreater(sim.orders.delivered, 10)

    def test_nearest_idle_robot_is_assigned(self):
        grid = make_warehouse()
        sim = LiveSim(grid, make_scenario(grid, 6, 5))
        sim.start_orders(0)
        sim.orders.auto = False
        shelf = sorted(grid.blocked)[50]
        sim.add_order(shelf, 0)
        sim.tick(0)
        order = sim.orders.orders[0]
        dist = bfs_distances(sim.grid, order.pick)
        chosen = dist[sim.robot(order.robot).pos(0)]
        self.assertEqual(chosen, min(dist[r.pos(0)] for r in sim.robots))

    def test_removed_robot_returns_its_order_to_the_queue(self):
        grid = make_warehouse()
        sim = LiveSim(grid, make_scenario(grid, 6, 5))
        sim.start_orders(0)
        sim.orders.auto = False
        sim.add_order(sorted(grid.blocked)[50], 0)
        sim.tick(0)
        rid = sim.orders.orders[0].robot
        sim.remove_robot(rid, 1)
        self.assertEqual(sim.orders.orders[0].stage, "queued")


class SearchReplay(unittest.TestCase):
    def test_replayed_search_matches_every_plan(self):
        grid = make_warehouse()
        for planner in ("Cooperative A*", "Naive A*"):
            for seed in range(8):
                sim = LiveSim(grid, make_scenario(grid, 14, seed), planner)
                sim.toggle_obstacle(next(c for c in grid.free_cells() if 9 <= c[0] <= 15 and c[1] == 5
                                         and all(c not in (r.goal, r.pos(3), r.pos(2)) for r in sim.robots)), 2.5)
                for r in sim.robots:
                    tr = sim.search_trace(r.id)
                    if tr is None:
                        continue
                    self.assertEqual(tr["path"], r.path[tr["k"] - r.born:] if planner == "Cooperative A*"
                                     else _trim(r.path[tr["k"] - r.born:]))
                    self.assertTrue(tr["expanded"])


def _trim(path):
    while len(path) > 1 and path[-1] == path[-2]:
        path = path[:-1]
    return path


class PlannerOptions(unittest.TestCase):
    def test_fixed_robot_is_avoided_and_its_goal_owner_waits(self):
        from warehouse.grid import Scenario
        from warehouse.planners import plan_cooperative
        grid = make_warehouse()
        sc = make_scenario(grid, 8, 1)
        parked = sc.goals[3]
        free = next(c for c in grid.neighbors(parked) if c not in sc.starts and c not in sc.goals)
        fixed = {0: [free, parked]}  # robot 0 is driven onto robot 3's goal
        r = plan_cooperative(grid, Scenario([free] + sc.starts[1:], sc.goals, 1), fixed=fixed)
        self.assertEqual(r.paths[0], [free, parked])
        self.assertIn(3, r.failed)
        self.assertEqual(r.conflicts, [])

    def test_quick_fail_gives_identical_plans(self):
        from warehouse.planners import plan_cooperative
        grid = make_warehouse()
        for seed in range(3):
            sc = make_scenario(grid, 90, seed)
            a, b = plan_cooperative(grid, sc), plan_cooperative(grid, sc, quick_fail=True)
            self.assertEqual((a.paths, a.failed), (b.paths, b.failed))


class EditingThePast(unittest.TestCase):
    def test_live_modes_start_after_stepping_back_past_a_new_robot(self):
        grid = make_warehouse()
        for start in ("orders", "drive"):
            sim = LiveSim(grid, make_scenario(grid, 6, 1))
            free = next(c for c in grid.free_cells()
                        if all(c not in (r.pos(9), r.pos(10), r.goal) for r in sim.robots))
            sim.add_robot(free, 10)          # robot 7 appears at step 10
            if start == "orders":
                self.assertTrue(sim.start_orders(3)[0])  # stepped back to 3, then started orders
            else:
                self.assertTrue(sim.take_control(1, 3)[0])
            self.assertTrue(all(r.pos(3) is not None for r in sim.robots))
            for n in range(3, 40):
                sim.tick(n, "left" if start == "drive" else None)
                self.assertEqual(sim.conflicts, [])


if __name__ == "__main__":
    unittest.main()
