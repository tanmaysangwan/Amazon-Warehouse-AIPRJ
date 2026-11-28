# Presentation script: Warehouse Robots (Group 4, CSE-VI)

The website `docs/index.html` replaces the slides. Total time: about 15–17 minutes, then questions.

| Who | Speaks on | Website sections |
|---|---|---|
| **Prashast** | The problem, results, limits | 00 Intro, 01 Problem, 09 Results, 11 Limits & ethics |
| **Tanmay Kandwal** | The AI concepts, tied to the course handout | 02 Search space, 03 PEAS, 04 A*, 05 Space-time & CSP, 06 Cooperative A*, 12 Course map |
| **Tanmay Sangwan** | The demo and the software | 07 Live demo, 08 Python app, 10 Testing, plus driving the laptop throughout |
| **Everyone** | Course map and questions | 12, 13 |

---

## Before you walk in (10 minutes earlier)

1. **Open the site on the MacBook Air M4.** Use one of these:
   - Double-click `docs/index.html` (opens in Chrome or Safari, works offline).
   - Or, if GitHub Pages is on: `https://tanmaysangwan.github.io/Amazon-Warehouse-AIPRJ/`. To turn it on: repo → Settings → Pages → Source "Deploy from a branch" → `main` and `/docs`. This only works after `docs/` is committed and pushed.
2. **Go full screen.** Use Ctrl+Cmd+F, or F11 on Windows. Zoom to 100% with Cmd+0.
3. **Check the internet.** With internet, the fonts load properly. Without it, the page still works with system fonts.
4. **Keep the Pygame app ready** in a second window, as a backup and for section 08:
   ```bash
   .venv/bin/python visualizer.py
   ```
5. **Open `report/Viva_Prep_Guide.pdf`** on the Lenovo LOQ for the question round.
6. **Laptop driver:** Tanmay Sangwan controls the MacBook for the whole talk. When a speaker finishes, they say "next", and he presses **→**. The arrow keys jump between sections; **←** goes back.
7. **Speaker notes:** press **P** to show them in the bottom-left corner. They appear on the projector too, so keep them **off** while presenting. Rehearse with them on, and use this script on paper or a phone.

---

## The talk

### 00 · Intro (Prashast, 30 s)
Point at the moving robots behind the title.

> "Good morning, sir. We are Group 4: I'm Prashast, with Tanmay Sangwan and Tanmay Kandwal. Our project is about many robots in a warehouse moving at the same time without ever crashing. What you see behind the title is not a video: it is our algorithm running live in the browser right now, 24 robots, zero collisions."

→ next

### 01 · Problem (Prashast, 1.5 min)
> "The warehouse is a grid: shelves are walls, aisles are free cells. Each robot has a start and a goal. Moving one robot is easy, that's just A*. The difficulty is many robots at once. Two robots can never be in the same cell at the same time, and they can't swap places through each other. This is called Multi-Agent Path Finding, or MAPF."

Point at the corridor animation (Naive A* is selected):
> "Here's the smallest example. Robot A goes right, B goes left, one lane, one side pocket. If each robot plans alone with normal A*, they meet at step 3. That's a crash."

**Click "Cooperative A*".**
> "With our method, B already knows A's plan, so it pulls into the pocket, waits, and continues. No crash."

Read the numbers row:
> "At 10 robots, 98% of plans made the naive way contain a crash. With our method it is zero, every time, and the robots finish only 1.1% later. Tanmay Kandwal will explain why this needs AI search."

→ next

### 02 · Search space (Tanmay Kandwal, 1 min) · Topic 2, CO1–CO2
**Drag the slider** from 1 to 50.
> "If we treat all the robots as one big agent, a state is the position of every robot. With k robots on 331 free cells, that's 331 to the power k states: for 50 robots, a 1 followed by 126 zeros. This is the state-space idea from Topic 2 of our course. Searching that directly is impossible, and finding the optimal answer is NP-hard. So we use decoupled search: plan one robot at a time, each in a small space. Our method comes from Silver (2005), called Cooperative A*."

→ next

### 03 · Agent / PEAS (Tanmay Kandwal, 1 min) · Topic 5, CO1
> "From Topic 5, intelligent agents, here is our agent in PEAS form."

Read one line per card:
- **Performance:** zero collisions first, then short paths and quick planning.
- **Environment:** the warehouse grid.
- **Actuators:** up, down, left, right, wait.
- **Sensors:** the full map, plus where every robot is and is going.

> "The environment is fully observable, deterministic, multi-agent, sequential and discrete. It's a goal-based agent, and in live mode it also updates its model and replans when the world changes."

→ next

### 04 · A* (Tanmay Kandwal, 1.5 min) · Topic 2, CO2
> "Each robot uses A*. It always expands the cell with the smallest f = g + h. g is the steps so far, h is an estimate of the steps left. If h never overestimates, which means it is admissible, the path is optimal."

The goal G sits inside a cup of shelves. **Click Run** with Manhattan selected and wait for it to finish: about 89 cells expanded.
> "Manhattan thinks G is close, so A* digs into the wrong side of the wall first."

**Click "Exact (BFS)", then Run:** 23 cells expanded.
> "Same path length, about a quarter of the work. Manhattan distance ignores shelves. Instead, we run a BFS backwards from each goal, which gives the true distance. It's still admissible and consistent, and that's the heuristic every robot uses."

→ next

### 05 · Space-time & reservation table (Tanmay Kandwal, 1.5 min) · Topic 3, CO1–CO2
> "For several robots we add time to the state: a state is (cell, time), and 'wait' becomes a real action."

**Drag the slider slowly** from t = 0 to 8.
> "A is planned first, so all its cells are booked in this reservation table. When B is planned, every booked (cell, time) is a wall. At t = 4, B is in the pocket while A drives past."

Point at the three rules:
> "The table blocks three things: two robots in one cell at the same time (vertex conflict), two robots swapping through each other (edge conflict), and driving into a robot that has already parked on its goal."

Point at the CSP table:
> "From Topic 3, this is a constraint satisfaction problem. The variables are robot positions over time, the domains are free cells, and the constraints are no shared cell and no swap. Planning one robot at a time is variable ordering, and the reservation table works like forward checking."

→ next

### 06 · Cooperative A* (Tanmay Kandwal, 1 min) · Topics 2–4, CO2
Read the five steps briefly:
> "BFS heuristic. Order robots by longest trip first. Space-time A* for each robot. Reserve its path. If a robot gets stuck, move it to the front and try again."

Then the properties table:
> "It is always collision-free and it is fast. It is **not** optimal and **not** complete, and we show where it fails. Tanmay Sangwan will now show it live."

→ next

### 07 · Live demo (Tanmay Sangwan, 3–4 min) · CO2–CO3
Follow these steps in order:

1. **Click "Naive A*", then "Restart".** Let it play.
   > "Robots planning alone. Red circles are crashes; watch the collision counter."
2. **Click "Cooperative A*" while it's still running.**
   > "I switched planners mid-run. It replans from the current step and keeps the history. From here on there are no new collisions."
   (The crashes that already happened stay counted, which is correct.)
3. **Click "Restart".** Cooperative A* is selected, and Collisions stays at 0.
4. **Inspect mode:** click a robot that is standing still.
   > "The inspector explains its decision, e.g. 'Waiting: Robot 4 has (9,6) reserved at step 8'."
5. **Click "Drop crate", then click an empty aisle** in front of moving robots.
   > "A crate fell into the aisle. Amber rings mark the robots that got a new route. The log says how many were re-routed and how long it took, about a millisecond."
6. **Click "Set goal", click a robot, then click a far cell.**
   > "New order: everyone replans around it."
7. **Click "A* view", then click a robot.**
   > "This replays that robot's actual space-time search. Brighter cells were expanded more often, where the robot waited; red cells are moves the reservation table refused."
8. **Click + until 50 robots, then "New scenario".**
   > "50 robots, planned in a few tens of milliseconds, still zero collisions."

Close with:
> "This is a JavaScript copy of our Python planner. We checked that it gives identical paths on 126 test cases."

→ next

### 08 · Python app (Tanmay Sangwan, 45 s)
> "The real project is a Python and Pygame app with 7 modes. On top of what you saw, you can drive one robot yourself with the arrow keys, and an orders mode runs continuous pick-and-pack jobs."

If there is time, switch to the Pygame window and show drive mode for 20 seconds.

→ next (skip forward to 09)

### 09 · Results (Prashast, 1.5 min) · CO3
> "We ran both planners on 50 random scenarios for each size, from 5 to 50 robots."

Hover the charts as you talk:
- **Collisions:** naive grows roughly with the square of the robot count, 107 crashes per plan at 50 robots; ours stays at 0.
- **Sum of costs:** the price of safety is extra waiting, up to 28% more total steps at 50 robots.
- **But makespan,** the time when the last robot arrives, rises only 1.1%.
- **Time:** 55 ms for 50 robots on this laptop.
- **Ablation:** longest-first ordering gives the best finishing time; the BFS heuristic saves node expansions.

→ next

### 10 · Testing (Tanmay Sangwan, 45 s)
> "32 unit tests, all passing: conflict detection, waiting and detours, 75 random scenarios, impossible cases, and the interactive features. On top of that, stress tests: 1,402 random live edits and 15,000 steps of order mode with zero collisions."

→ next

### 11 · Limits & ethics (Prashast, 1 min) · Topic 9, CO3
> "Limits: it isn't optimal and it isn't complete. At 100 robots, 21 can't be placed. Real robots also have speed, turning and delays that a grid ignores."

> "Ethics, from Topic 9 on responsible AI: a planner bug near people is a safety risk, automation changes warehouse jobs, and robot tracking can turn into worker tracking. A real system needs emergency stops, human override, and transparency."

> "Next steps: Conflict-Based Search for optimal plans, and learning better priority orders."

→ next

### 12 · Course map (Tanmay Kandwal, with everyone, 1 min)
> "Finally, how the project maps to the CSE3705 handout."

Read the left column: Topics 1, 2, 3, 4, 5 and 9, plus outcomes CO1, CO2 and CO3. Then:
> "The last row is the project rubric: problem definition, literature review, data preparation, implementation and reporting, all in the repo."

→ next

### 13 · Thank you (everyone)
Prashast:
> "Thank you, sir. We're happy to take questions."

Tanmay Sangwan: scroll back to **07 Live demo** and leave it ready. Many questions are best answered by showing it.

---

## Question round: who answers what

| Question about | Answers | Show on screen |
|---|---|---|
| Why is it AI, state space, A*, heuristics, CSP, PEAS | Tanmay Kandwal | sections 02–06 |
| "What if a robot is blocked / a crate falls / goal changes?" | Tanmay Sangwan | do it live in 07 |
| Code, tests, how to run | Tanmay Sangwan | 10, or the terminal |
| Numbers, experiments, comparison | Prashast | 09 (hover charts) |
| Why not optimal, why not CBS, failures | Kandwal starts, Prashast adds | 06 table, 11 |

If you don't know an answer, say: "Good question. Our approach doesn't cover that; it's in our future work." Don't guess. The viva guide (`report/Viva_Prep_Guide.pdf`) has 72 questions with answers.

## If something goes wrong
- **Site looks plain (no fancy fonts):** there's no internet. Everything still works; carry on.
- **Demo stutters with 60 robots:** press − to go back to 20–30.
- **Browser crashes:** use the Pygame app (`.venv/bin/python visualizer.py`). It shows the same thing.
- **Keys don't jump between sections:** click once on an empty part of the page first, so the page has focus.
