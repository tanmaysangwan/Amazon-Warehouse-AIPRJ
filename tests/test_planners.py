"""Run with:  .venv/bin/python -m unittest discover -s tests -v"""
import unittest

from warehouse.coop_astar import ReservationTable, bfs_distances, space_time_astar
from warehouse.conflicts import find_conflicts
from warehouse.grid import Grid, Scenario, make_scenario, make_warehouse
from warehouse.planners import plan_cooperative, plan_naive


def valid_moves(grid, path):
    return all(a == b or b in grid.neighbors(a) for a, b in zip(path, path[1:]))


class ConflictDetection(unittest.TestCase):
    def test_swap_detected(self):
        self.assertEqual(find_conflicts([[(0, 0), (1, 0)], [(1, 0), (0, 0)]])[0].kind, "swap")

    def test_vertex_detected(self):
        self.assertEqual(find_conflicts([[(0, 0), (1, 0)], [(2, 0), (1, 0)]])[0].kind, "vertex")

    def test_parked_robot_blocks(self):
        # robot 1 parks on (1,0); robot 0 drives through it later
        self.assertTrue(find_conflicts([[(0, 0), (1, 0), (2, 0)], [(1, 0)]]))


class SpaceTimeAStar(unittest.TestCase):
    def test_goal_held_by_parked_robot_is_unreachable(self):
        grid = Grid(3, 1)
        table = ReservationTable()
        table.reserve([(1, 0), (1, 0), (2, 0)])  # a robot sits on the middle cell for t=0,1
        path, _ = space_time_astar(grid, (0, 0), (2, 0), table, bfs_distances(grid, (2, 0)), 20)
        self.assertIsNone(path)  # boxed in a corridor: it parks at (2,0) from t=2, blocking the goal

    def test_detours_around_blocker(self):
        grid = Grid(3, 2)
        table = ReservationTable()
        table.reserve([(1, 0)] * 3 + [(1, 1)])
        path, _ = space_time_astar(grid, (0, 0), (2, 0), table, bfs_distances(grid, (2, 0)), 20)
        self.assertEqual(path[0], (0, 0))
        self.assertEqual(path[-1], (2, 0))
        self.assertTrue(valid_moves(grid, path))
        self.assertTrue(all(not table.occupied(c, t) for t, c in enumerate(path)))


class WarehousePlanning(unittest.TestCase):
    def test_cooperative_is_collision_free(self):
        grid = make_warehouse()
        for n in (4, 8, 12, 16, 20):
            for seed in range(15):
                sc = make_scenario(grid, n, seed)
                r = plan_cooperative(grid, sc)
                self.assertEqual(r.failed, [], f"n={n} seed={seed}")
                self.assertEqual(r.conflicts, [], f"n={n} seed={seed}")
                for i, p in enumerate(r.paths):
                    self.assertEqual((p[0], p[-1]), (sc.starts[i], sc.goals[i]))
                    self.assertTrue(valid_moves(grid, p))

    def test_naive_has_collisions_somewhere(self):
        grid = make_warehouse()
        total = sum(len(plan_naive(grid, make_scenario(grid, 12, s)).conflicts) for s in range(10))
        self.assertGreater(total, 0)

    def test_cooperative_cost_not_below_naive(self):
        # naive paths are shortest possible per robot, so coordination can only cost more
        grid = make_warehouse()
        sc = make_scenario(grid, 12, 3)
        self.assertGreaterEqual(plan_cooperative(grid, sc).sum_of_costs, plan_naive(grid, sc).sum_of_costs)


class ImpossibleCases(unittest.TestCase):
    def test_unreachable_goal_does_not_crash(self):
        grid = Grid(3, 3, {(1, 0), (1, 1), (1, 2)})  # a wall splits the map
        r = plan_cooperative(grid, Scenario([(0, 0)], [(2, 0)], 0))
        self.assertEqual(r.failed, [0])
        self.assertFalse(r.reached(0))

    def test_unsolvable_swap_is_reported_without_collisions(self):
        grid = Grid(6, 1)  # two robots must pass each other in a 1-wide corridor
        r = plan_cooperative(grid, Scenario([(0, 0), (5, 0)], [(5, 0), (0, 0)], 0))
        # each goal is the other robot's start, so neither can finish; what matters is
        # that this is reported and nobody drives through anybody
        self.assertEqual(r.failed, [0, 1])
        self.assertEqual(r.conflicts, [])

    def test_unknown_options_are_rejected(self):
        grid = make_warehouse()
        sc = make_scenario(grid, 3, 0)
        with self.assertRaises(ValueError):
            plan_cooperative(grid, sc, order="longest")
        with self.assertRaises(ValueError):
            plan_cooperative(grid, sc, heuristic="euclid")

    def test_overcrowded_warehouse_never_collides(self):
        grid = make_warehouse()
        r = plan_cooperative(grid, make_scenario(grid, 100, 1))
        self.assertEqual(r.conflicts, [])
        solved = [i for i in range(100) if i not in r.failed]
        self.assertTrue(all(r.reached(i) for i in solved))


if __name__ == "__main__":
    unittest.main()
