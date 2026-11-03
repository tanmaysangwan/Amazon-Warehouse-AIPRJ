# Warehouse Robots: Multi-Agent Path Finding

A grid warehouse where robots travel from start cells to goal cells without
colliding. Built for CSE3705 Artificial Intelligence.

## Status
- [x] Phase 1: grid, single-robot A*, Pygame visualizer (naive baseline: robots plan independently, so collisions show up in red)
- [x] Phase 2: Cooperative A* (space-time reservation table, priority ordering, retry repair), planner toggle in the visualizer
- [x] Phase 3: experiments and charts (`experiments.py`, output in `results/`)
- [ ] Phase 4+: CBS (stretch), report

## Result
On 50 random scenarios per robot count (5 to 50 robots), Naive A* collides in almost every scenario,
while Cooperative A* produces no collisions at a cost of up to +28% total path length and almost no
change in the time until the last robot arrives. Full write-up: [report/REPORT.md](report/REPORT.md).

![Cooperative A*](screenshots/p2_coop.png)

## Run
```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python visualizer.py --robots 8 --seed 1
```

Keys: SPACE play/pause, LEFT/RIGHT step, R restart, N new scenario,
P switch planner, UP/DOWN speed, [ ] robot count, ESC quit. All of these also have buttons.

## Layout
- `warehouse/grid.py`: map, shelves and random scenarios
- `warehouse/astar.py`: A* with Manhattan heuristic
- `warehouse/coop_astar.py`: reservation table and space-time A* with a true-distance heuristic
- `warehouse/planners.py`: naive and cooperative planners, plus the metrics
- `experiments.py`: runs the planner comparisons and ablations, writes `results/*.csv` and `results/*.png`
- `tests/`: `.venv/bin/python -m unittest discover -s tests -v`
- `warehouse/conflicts.py`: vertex and swap collision detection
- `visualizer.py`: Pygame animation and control panel
