# Collision-Free Multi-Robot Path Planning in a Warehouse using Cooperative A*

**Course:** CSE3705 Artificial Intelligence (2026-27), BML Munjal University
**Student:** [Your name] · **Roll no.:** [Your roll number] · **Programme:** B.Tech CSE (AI & ML), 3rd year
**Code:** https://github.com/tanmaysangwan/Amazon-Warehouse-AIPRJ

> **Tools declaration:** [Write here, as your course's unfair-means policy requires, which tools you used to help build this project and how.]

---

## Abstract

Warehouse robots must move to their destinations without colliding with each other. This project builds a simulator for that problem on a grid warehouse and compares two planners. The baseline gives every robot its own shortest path using A* and ignores the others. The main method, **Cooperative A***, plans robots one at a time with A* over *(cell, time)* and records every finished path in a shared reservation table, so later robots wait or detour around earlier ones. On 50 random scenarios per robot count (5 to 50 robots), the baseline collided in 98% of scenarios at 10 robots and in every scenario from 15 robots upwards (107 collisions per scenario on average at 50 robots), whereas Cooperative A* produced **no collisions and left no robot unsolved** in any scenario. The price is longer total travel (+3.6% at 5 robots, +28% at 50) and more planning time (55 ms at 50 robots), while the time until the last robot arrives barely changes (+1%). We also test two design choices (the heuristic and the planning order) and report where the method fails: it is not complete, and a 100-robot scenario leaves 21 robots unsolved. A Pygame visualizer replays the same scenario under either planner so the difference can be seen directly.

---

## 1. Problem definition

### 1.1 Motivation

In automated warehouses, hundreds of mobile robots carry goods between storage shelves and packing stations (Wurman et al., 2008). Robots share narrow aisles, so their routes must be planned together. If each robot just takes its shortest route, they meet head-on in aisles, converge on the same cell, and block each other. This is the **Multi-Agent Path Finding (MAPF)** problem, a standard problem in AI planning (Stern et al., 2019).

### 1.2 Formal statement

The warehouse is an undirected grid graph *G = (V, E)* whose vertices are free cells and whose edges join cells that are horizontally or vertically adjacent. Shelf cells are not vertices. There are *k* robots, and robot *i* has a start vertex *s_i* and a goal vertex *g_i*.

Time is discrete. In each step, every robot either **moves to an adjacent cell or waits** where it is. A *plan* gives each robot a path *π_i = (π_i(0), π_i(1), …)* with *π_i(0) = s_i*, ending at *g_i*. After arriving, a robot stays at its goal.

A plan is **valid** if there are no conflicts. Two kinds are forbidden (Stern et al., 2019):

- **Vertex conflict:** two robots in the same cell at the same time step.
- **Swap (edge) conflict:** two robots exchange cells in one step (robot *i* goes *a→b* while robot *j* goes *b→a*). They would pass through each other.

A robot that has finished still occupies its goal, so another robot driving through that cell is also a vertex conflict.

### 1.3 Objectives

Two standard quality measures, both in time steps:

- **Sum of costs (SOC):** the total of all path lengths. It measures total distance and waiting.
- **Makespan:** the time until the *last* robot arrives. It measures how fast the whole job finishes.

The goal is a valid plan with low SOC and low makespan. Finding the *optimal* valid plan is NP-hard in general (Yu & LaValle, 2013), which is why practical planners, including the one here, settle for good plans.

### 1.4 Assumptions

Moves are synchronous and take one time step; there are no speeds, acceleration or turning. Robots are point-sized and fully obey the plan. One planner computes everything in advance with full knowledge (centralized planning). Each robot has one start and one goal (a one-shot problem, not a stream of orders).

---

## 2. The robot as an intelligent agent (PEAS)

| | |
|---|---|
| **Performance measure** | No collisions; all robots reach their goals; low sum of costs; low makespan; short planning time |
| **Environment** | A 25 × 19 grid warehouse with shelves, narrow aisles, and loading and packing docks, shared by all robots |
| **Actuators** | Move up, down, left or right by one cell, or wait |
| **Sensors** | The map, and the other robots' planned positions over time (read from the reservation table) |

**Agent type:** a goal-based planning agent. It searches for an action sequence that reaches its goal rather than reacting to the current state. **Environment properties:** fully observable (the planner knows everything), deterministic (moves always succeed), static between planning and execution, discrete, sequential, and **multi-agent and cooperative**: the robots share one objective rather than competing.

---

## 3. Background and related work

**A\*** (Hart et al., 1968) finds a least-cost path by expanding the node with the smallest *f = g + h*, where *g* is the cost so far and *h* is a heuristic estimate of the remaining cost. If *h* never overestimates (it is **admissible**), the path found is optimal. This is covered in the course under informed search (Russell & Norvig).

**MAPF approaches.** Coupling all robots into one search is optimal but its state space grows exponentially with the number of robots. Two families of practical methods follow:

- **Decoupled planning.** Plan robots one at a time. **Cooperative A\*** (Silver, 2005) does this by searching in *space-time* and recording earlier robots' paths in a *reservation table*; later robots treat reserved (cell, time) pairs as obstacles. It is fast and simple, but it is neither optimal nor complete, and the result depends on the planning order.
- **Optimal search over conflicts.** **Conflict-Based Search (CBS)** (Sharon et al., 2015) plans each robot independently, detects a conflict, and branches on forbidding it for one of the two robots. It is complete and optimal but can be slow with many robots. Standley (2010) gives other optimal solvers (operator decomposition and independence detection) that make the coupled search cheaper.

**Warehouses.** Wurman et al. (2008) describe the Kiva system, the origin of Amazon's warehouse robots, which is the application setting of this project.

This project implements the first family (Cooperative A*) and uses plain A* as a baseline. CBS is listed as future work (Section 8).

---

## 4. Data preparation

There is no external dataset. Inputs are generated, so experiments are reproducible.

**Warehouse map** (`warehouse/grid.py`). A 25 × 19 grid with 331 free cells and 144 shelf cells. Shelves form 2-wide, 4-tall blocks separated by **one-cell-wide aisles**, with wider cross-aisles and 3-column dock areas on the left (loading) and right (packing). One-cell aisles are deliberate: they are where robots meet head-on, so they stress the planners. Every free cell is reachable from every other.

**Scenarios.** A scenario with *k* robots draws *k* distinct random start cells and *k* distinct goal cells, with no goal equal to any start, using a seeded random number generator. A seed therefore fully determines the problem, so the planners can be compared on identical inputs.

**Validity checks.** Tests confirm that every path starts and ends correctly and only makes legal moves.

---

## 5. Method

### 5.1 Baseline: independent A*

Each robot runs A* from its start to its goal on the grid with the **Manhattan distance** heuristic and ignores all other robots. Paths are individually optimal but nothing prevents collisions. (`warehouse/astar.py`)

### 5.2 Space-time A*

To avoid other robots, a robot must reason about *when* it is where. The search state is therefore **(cell, t)**.

| Element | Definition |
|---|---|
| State | (cell, time step *t*) |
| Actions | Move to a free neighbouring cell, or wait; each costs 1 and advances time by 1 |
| Forbidden | A move that lands on a reserved (cell, *t+1*), or that swaps places with a reserved move |
| Goal | The robot's goal cell, at a time after which no other robot uses that cell |
| Heuristic *h* | Exact shortest distance from the cell to the goal, ignoring other robots |

Waiting is just another action, so the search can choose to wait in a side cell until an aisle clears. The goal condition has an extra clause: because the robot will stay at its goal forever, it must not arrive before another robot has finished passing through that cell. (`warehouse/coop_astar.py`)

**Reservation table.** After a robot's path is found, the table records (a) each (cell, time) it occupies, (b) each move it makes (for swap detection), and (c) that its goal cell is occupied from its arrival time onwards. A later robot's move *a → b* at time *t* is allowed only if (b, *t+1*) is free and nobody is moving *b → a* at time *t*.

### 5.3 The heuristic

*h(cell)* is the true shortest-path distance to the goal, computed once per robot by a breadth-first search *backwards* from the goal. It is **admissible** (it ignores other robots, so it can only underestimate the real cost) and **consistent**: neighbouring cells differ by at most 1, and every action costs 1, so *h* never drops by more than the cost of a step. A* with a consistent heuristic returns a shortest path to the goal in the space-time graph, so **each robot's path is optimal given the reservations already made** (within the time horizon of 3·(width + height) + 2·*k* steps). The breadth-first search is also used to detect unreachable goals.

### 5.4 Cooperative A* (the planner)

```
order robots by priority
for each robot r in that order:
    path_r = space_time_A*(start_r, goal_r, reservation_table, h_r)
    if a path exists: add path_r to the reservation table
    else:             repair (Section 5.5)
```

### 5.5 Priority and repair

The result depends on the order in which robots are planned, and a robot that parks in a one-cell aisle can block later robots.

- **Ordering.** By default, robots with the **longest trips are planned first**, so they get unconstrained shortest paths and short trips fit around them. Alternatives are "shortest first" and robot-number order (compared in Section 7.3).
- **Repair.** If a robot finds no path, it is **promoted to the front of the queue** and everything is replanned, up to 10 times. If it still fails, it is declared **unsolved**: it stays at its start cell, that cell is reserved *before* anyone else is planned, and the other robots plan around it. This guarantees that the output never contains a collision, even when some robots cannot be served.

### 5.6 Properties

| Property | Cooperative A* |
|---|---|
| Collision-free output | Yes, by construction (every move is checked against the table) |
| Optimal sum of costs | **No.** Each robot is optimal only relative to earlier robots |
| Complete | **No.** A bad order can leave a robot with no route, as in a 1-cell corridor where two robots must swap (a test case) |
| Cost | Up to |cells| × horizon states per robot, 5 successors each |

---

## 6. Implementation

Python 3 with Pygame (visualizer) and matplotlib (charts). About 1,200 lines including tests and experiments.

```
warehouse/grid.py          map, shelves, docks, scenarios
warehouse/astar.py         baseline A* (Manhattan heuristic)
warehouse/coop_astar.py    reservation table, BFS heuristic, space-time A*
warehouse/conflicts.py     vertex and swap conflict detection
warehouse/planners.py      naive and cooperative planners, result metrics
visualizer.py              Pygame animation and controls
experiments.py             comparisons and charts
tests/test_planners.py     12 unit tests
```

**Visualizer.** Robots are numbered coloured squares moving along their paths; trails show the remaining route and rings mark goals. Collisions flash red with a "!" badge; a green tick marks arrival and a red ✕ marks an unsolved robot. A side panel shows time step, arrivals, collisions, sum of costs, makespan, nodes expanded and planning time. Controls: play, pause, step forwards and back, speed, robot count, new random scenario, and **switch planner** (key P) to replay the *same* scenario under either planner.

| Naive A* (collision flagged) | Cooperative A* (same scenario) |
|---|---|
| ![Naive A*](../screenshots/p2_naive.png) | ![Cooperative A*](../screenshots/p2_coop.png) |

**Testing.** 12 unit tests cover conflict detection, the space-time search (waiting and detouring), 75 random warehouse scenarios with 4 to 20 robots (no collisions, correct endpoints, legal moves), the baseline colliding, impossible cases (unreachable goal, unsolvable corridor swap, a 100-robot overload that must still be collision-free) and option validation. During development the planners were also cross-checked with throwaway scripts (not kept in the repository): A* path lengths against an independent breadth-first search on 2,000 random pairs, space-time A* with an empty table on 500 pairs, and a separate brute-force collision checker on 210 cooperative plans and 200 baseline plans. All agreed.

---

## 7. Experiments and results

### 7.1 Setup

All numbers are means over **50 random scenarios** (seeds 0 to 49) per robot count; both planners solve the *same* scenarios. A "collision" is one conflict event (a vertex or swap conflict at one time step). Run `.venv/bin/python experiments.py` to regenerate `results/`. Planning times were measured on the author's laptop and will vary by machine.

### 7.2 Naive vs Cooperative A*

| Robots | Naive collisions | Naive: scenarios with a collision | Coop. collisions | Coop. unsolved robots | SOC naive → coop | Makespan naive → coop | Coop. planning time |
|---:|---:|---:|---:|---:|---|---|---:|
| 5 | 1.2 | 60% | 0 | 0 | 77.0 → 79.8 (+3.6%) | 24.6 → 24.6 | 1.7 ms |
| 10 | 4.0 | 98% | 0 | 0 | 156.7 → 168.9 (+7.8%) | 28.7 → 28.7 | 4.0 ms |
| 15 | 9.3 | 100% | 0 | 0 | 238.3 → 263.5 (+10.6%) | 29.6 → 29.6 | 6.4 ms |
| 20 | 16.9 | 100% | 0 | 0 | 312.3 → 354.7 (+13.6%) | 31.2 → 31.2 | 10.9 ms |
| 30 | 39.0 | 100% | 0 | 0 | 471.0 → 560.2 (+19.0%) | 32.1 → 32.1 | 17.0 ms |
| 40 | 69.8 | 100% | 0 | 0 | 645.2 → 798.2 (+23.7%) | 33.2 → 33.3 | 29.0 ms |
| 50 | 107.2 | 100% | 0 | 0 | 794.4 → 1018.3 (+28.2%) | 34.0 → 34.4 (+1.1%) | 55.0 ms |

![Collisions per scenario](../results/collisions.png)

**Collisions.** Independent A* collides more as the warehouse fills: from 10 robots upwards almost every scenario has a collision, and the count grows faster than linearly (107 per scenario at 50 robots). Cooperative A* had **zero collisions and zero unsolved robots** in all 350 scenarios.

![Price of coordination](../results/overhead.png)

**Price of coordination.** Avoiding collisions costs extra travel: total path length rises steadily with crowding, to +28% at 50 robots, because robots wait and detour. But **makespan is almost unchanged** (+1% at worst). The last robot to arrive is typically one with a long trip, planned first, so it is not delayed.

![Planning time](../results/runtime.png)

**Planning time.** Cooperative A* takes longer than the baseline (55 ms vs 2.9 ms at 50 robots) because later robots search a space cluttered with reservations; nodes expanded grow from about 200 (5 robots) to about 23,500 (50 robots). Planning time grows faster than linearly (about 33 times higher for 10 times the robots) but stays fast enough for planning in advance over this range.

### 7.3 Design choices (40 robots, 50 scenarios)

| Variant | SOC | Makespan | Nodes expanded | Replans per scenario |
|---|---:|---:|---:|---:|
| Longest first, exact distance (**default**) | 798.2 | **33.3** | 10,544 | 0.14 |
| Longest first, Manhattan heuristic | 797.8 | 33.3 | 10,761 | 0.12 |
| Shortest first, exact distance | **715.6** (−10.4%) | 39.2 (+17.7%) | 14,399 (+36.6%) | 0.22 |
| Robot-number order, exact distance | 767.9 (−3.8%) | 35.4 (+6.4%) | **8,186** (−22.4%) | 0.08 |

![Design choices](../results/ablation.png)

- **Heuristic.** The exact-distance heuristic and Manhattan distance gave the same plan quality (SOC within 0.1%) and almost the same search effort (2% fewer nodes with exact distance). On this fairly open layout, Manhattan distance is already close to the true distance, so the sharper heuristic gains little. We do not claim a meaningful advantage here.
- **Planning order is a trade-off.** "Shortest first" minimises total travel (−10%) but the last robot arrives 18% later and the search does more work; "longest first" gives the earliest finish. We chose longest first as the default because, in a warehouse, finishing the whole batch sooner matters more than a few percent of total distance. A plausible explanation, which we did not test, is that short trips are easier to fit around long ones than the reverse.
- **Caveat.** Every comparison uses means of 50 scenarios without confidence intervals; differences of a fraction of a percent (such as the heuristic's effect on SOC) should be read as no difference.

---

## 8. Limitations and future work

**Limitations**

- **Not complete or optimal.** On crowded layouts the method can fail to serve some robots. With 100 robots on the same map (seed 1), 21 are left unsolved (still with zero collisions), and planning takes about 3 seconds. Our experiments stop at 50 robots, about 15% of the free cells.
- **One map.** All results are on a single layout. Other layouts, especially ones with more dead ends, could behave differently.
- **Simplified world.** Synchronous unit-time moves, no robot size or kinematics, no execution delays or failures, and random start and goal cells rather than real orders and shelf-carrying.
- **Timing.** Python run times depend on the machine; only the trends are meaningful.

**Future work**

- **Conflict-Based Search (CBS)** to obtain optimal plans and measure how far Cooperative A* is from optimal on the same scenarios.
- **Lifelong planning**, where robots receive a new task when they finish one.
- Other map layouts, confidence intervals, and larger robot counts.

---

## 9. Conclusion

Planning each warehouse robot independently with A* produces collisions in almost every non-trivial scenario. Planning in space-time with a shared reservation table (Cooperative A*) removes all collisions in our experiments (350 scenarios, up to 50 robots) at a moderate price: up to +28% total travel, essentially no change in the time to finish, and tens of milliseconds of planning. The method is simple and explainable but incomplete, and the planning order matters, as our design-choice study shows. The visualizer makes the difference between the two planners visible on identical scenarios.

---

## 10. How to reproduce

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python -m unittest discover -s tests -v   # 12 tests
.venv/bin/python visualizer.py --robots 14 --seed 3   # press SPACE, then P to switch planner
.venv/bin/python experiments.py                       # regenerates results/
```

---

## References

1. P. E. Hart, N. J. Nilsson and B. Raphael, "A formal basis for the heuristic determination of minimum cost paths," *IEEE Trans. Systems Science and Cybernetics*, 4(2), 100–107, 1968.
2. D. Silver, "Cooperative pathfinding," *Proc. AIIDE*, 117–122, 2005.
3. G. Sharon, R. Stern, A. Felner and N. R. Sturtevant, "Conflict-based search for optimal multi-agent pathfinding," *Artificial Intelligence*, 219, 40–66, 2015.
4. R. Stern et al., "Multi-agent pathfinding: Definitions, variants, and benchmarks," *Proc. SoCS*, 151–158, 2019.
5. P. R. Wurman, R. D'Andrea and M. Mountz, "Coordinating hundreds of cooperative, autonomous vehicles in warehouses," *AI Magazine*, 29(1), 9–19, 2008.
6. J. Yu and S. M. LaValle, "Structure and intractability of optimal multi-robot path planning on graphs," *Proc. AAAI*, 2013.
7. T. Standley, "Finding optimal solutions to cooperative pathfinding problems," *Proc. AAAI*, 2010.
8. S. Russell and P. Norvig, *Artificial Intelligence: A Modern Approach*, Pearson.
