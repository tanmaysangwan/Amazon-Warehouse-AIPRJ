# Warehouse Robots: Multi-Agent Path Finding

A grid warehouse where robots travel from start cells to goal cells without
colliding. Built for CSE3705 Artificial Intelligence, BML Munjal University.

**Team (Group 4, CSE-VI):** Tanmay Sangwan (240669), Tanmay Kandwal (240670), Prashast (240586) · **Instructor:** Dr. Saurabh Mishra

## Status
- [x] Phase 1: grid, single-robot A*, Pygame visualizer (naive baseline: robots plan independently, so collisions show up in red)
- [x] Phase 2: Cooperative A* (space-time reservation table, priority ordering, retry repair), planner toggle in the visualizer
- [x] Phase 3: experiments and charts (`experiments.py`, output in `results/`)
- [x] Phase 4: report ([Word](report/Warehouse_Robots_AI_Project_Report.docx), [PDF](report/Warehouse_Robots_AI_Project_Report.pdf), [Markdown](report/REPORT.md))
- [x] Phase 5 (Tier 1): interactive demo with live replanning (crates, new goals, add/remove robots, robot inspector, event log)
- [x] Phase 6 (Tier 2): drive a robot yourself, watch A* search step by step, continuous order mode
- [ ] Stretch: CBS

## Result
On 50 random scenarios per robot count (5 to 50 robots), Naive A* collides in almost every scenario,
while Cooperative A* produces no collisions at a cost of up to +28% total path length and almost no
change in the time until the last robot arrives. Full write-up: [project report (Word)](report/Warehouse_Robots_AI_Project_Report.docx).

![Cooperative A*](screenshots/p2_coop.png)

## Run
```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python visualizer.py --robots 8 --seed 1
```

Keys: SPACE play/pause, LEFT/RIGHT step, R restart (same scenario from step 0, edits cleared), N new scenario,
P switch planner, UP/DOWN speed, [ ] robot count, 1-7 mode, DEL remove selected robot,
ESC deselect (press again to quit). In Drive mode the arrow keys (or WASD) steer your robot;
in Orders mode O switches automatic orders on and off. All of these also have buttons.

### Interactive modes (mode bar under the floor)
The planner replans from the current step every time you change something, while playing or paused.

| Mode | Click does |
|---|---|
| 1 Inspect | Select a robot: its priority, steps left vs shortest route, and *why it is waiting* |
| 2 Crates | Drop or pick up a crate on a floor cell; affected robots re-route (amber ring) |
| 3 Set goal | Click a robot, then the cell it should drive to |
| 4 Robots | Click an empty cell to add a robot, click a robot to remove it (right-click removes in any mode) |
| 5 A\* view | Click a robot to replay the search that planned it: explored (cell, time) states light up, red crosses mark cells reserved by other robots, then the route appears |
| 6 Drive | Click a robot and steer it with the arrow keys / WASD. The AI treats you as a moving obstacle and replans everyone else every step |
| 7 Orders | Continuous Amazon-style picking: orders appear on shelves, the nearest idle robot picks the item and carries it to packing. Click a shelf to add an order, O toggles automatic orders, 7 again stops |

The event log in the side panel lists every change, which robots were re-routed and how long replanning took.

| Live replanning | A\* view | Drive | Orders |
|---|---|---|---|
| ![crates](screenshots/p5_live_replan.png) | ![A* view](screenshots/p6_astar_view.png) | ![drive](screenshots/p6_drive.png) | ![orders](screenshots/p6_orders.png) |

**Demo in 3 minutes:** start with Naive A\* (press P) and play: red collisions. Switch to Cooperative A\*: none.
Drop a crate in a busy aisle (mode 2) and watch the amber rings mark re-routed robots. Click a waiting robot (mode 1)
to see *why* it waits, then replay its search (mode 5). Hand someone the keyboard in Drive mode (6), then end with
Orders (7) running on its own.

## Layout
- `warehouse/grid.py`: map, shelves and random scenarios
- `warehouse/astar.py`: A* with Manhattan heuristic
- `warehouse/coop_astar.py`: reservation table and space-time A* with a true-distance heuristic
- `warehouse/planners.py`: naive and cooperative planners, plus the metrics
- `warehouse/live.py`: replans from the current step when the world changes, drive mode, search replay, and explanations
- `warehouse/orders.py`: order stream and nearest-idle-robot task allocation
- `experiments.py`: runs the planner comparisons and ablations, writes `results/*.csv` and `results/*.png`
- `tests/`: `.venv/bin/python -m unittest discover -s tests -v` (32 tests)
- `warehouse/conflicts.py`: vertex and swap collision detection
- `visualizer.py`: interactive Pygame animation, mode bar and control panel
- `docs/`: presentation website with a live in-browser demo (open `docs/index.html`, or publish with GitHub Pages from `/docs`); `docs/js/planner.js` is a JavaScript port of the planners
- `report/`: project report (Word, PDF, Markdown); `make_figures.py` redraws its diagrams, `build_docx.js` rebuilds the Word file
