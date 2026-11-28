// Builds the Word project report (needs: npm install docx).
// Usage: node report/build_docx.js <repoRoot> <out.docx> [tocPages.json]
// tocPages.json maps heading text to page number; without it the contents page shows 0.
const fs = require("fs");
const path = require("path");
const {
  Document, Packer, Paragraph, TextRun, ImageRun, Table, TableRow, TableCell, AlignmentType,
  WidthType, ShadingType, BorderStyle, Footer, PageNumber, TabStopType, LevelFormat,
  HeadingLevel, VerticalAlign, TableLayoutType,
} = require("docx");

const ROOT = process.argv[2];
const OUT = process.argv[3];
const TOC_PAGES = process.argv[4] && fs.existsSync(process.argv[4]) ? JSON.parse(fs.readFileSync(process.argv[4])) : {};
const LOGO = process.env.LOGO || path.join(ROOT, "report", "figures", "bmu_logo.png");

const FONT = "Times New Roman";
const TEXT_W = 9026; // A4 width 11906 minus 2 x 1440
const PX_PER_IN = 96;

// ---------- numbering of figures and tables (document order) ----------
const FIGS = ["arch", "workflow", "spacetime", "coopflow", "replan", "drive", "orders", "peas",
  "corridor", "corridorFail", "naive", "coop", "liveShot", "astarShot", "driveShot", "ordersShot",
  "collisions", "overhead", "runtime", "ablation"];
const TABS = ["course", "lit", "compare", "reservation", "envprops", "states", "spacesize", "csp",
  "timeline", "modules", "modes", "scal", "ablation", "tests", "cases"];
const F = (k) => { const i = FIGS.indexOf(k); if (i < 0) throw new Error("fig " + k); return `Figure ${i + 1}`; };
const T = (k) => { const i = TABS.indexOf(k); if (i < 0) throw new Error("tab " + k); return `Table ${i + 1}`; };

// ---------- inline markup: **bold**, *italic* ----------
function runs(text, base = {}) {
  const out = [];
  const re = /(\*\*[^*]+\*\*|\^\{[^}]+\})/g;
  let last = 0, m;
  while ((m = re.exec(text))) {
    if (m.index > last) out.push(new TextRun({ text: text.slice(last, m.index), font: FONT, ...base }));
    const tok = m[0];
    if (tok.startsWith("**")) out.push(new TextRun({ text: tok.slice(2, -2), font: FONT, ...base, bold: true }));
    else out.push(new TextRun({ text: tok.slice(2, -1), font: FONT, ...base, superScript: true }));
    last = m.index + tok.length;
  }
  if (last < text.length) out.push(new TextRun({ text: text.slice(last), font: FONT, ...base }));
  return out;
}

const body = [];
const toc = [];

function P(text, opts = {}) {
  body.push(new Paragraph({
    alignment: opts.align || AlignmentType.JUSTIFIED,
    spacing: { line: 360, before: 0, after: opts.after ?? 140 },
    keepNext: opts.keepNext,
    indent: opts.indent,
    children: runs(text, { size: opts.size || 24 }),
  }));
}
function H1(text) {
  toc.push({ level: 1, text });
  body.push(new Paragraph({ heading: HeadingLevel.HEADING_1, pageBreakBefore: true, alignment: AlignmentType.LEFT, children: [new TextRun({ text, font: FONT })] }));
}
function H2(text) {
  toc.push({ level: 2, text });
  body.push(new Paragraph({ heading: HeadingLevel.HEADING_2, children: [new TextRun({ text, font: FONT })] }));
}
function H3(text) {
  toc.push({ level: 3, text });
  body.push(new Paragraph({ heading: HeadingLevel.HEADING_3, children: [new TextRun({ text, font: FONT })] }));
}
function bullets(items, ref = "bullets") {
  items.forEach((t) => body.push(new Paragraph({
    numbering: { reference: ref, level: 0 }, alignment: AlignmentType.JUSTIFIED,
    spacing: { line: 336, after: 80 }, children: runs(t, { size: 24 }),
  })));
}
let numberedInstance = 0;
function numbered(items) {
  numberedInstance++;
  items.forEach((t) => body.push(new Paragraph({
    numbering: { reference: "numbers", level: 0, instance: numberedInstance }, alignment: AlignmentType.JUSTIFIED,
    spacing: { line: 336, after: 80 }, children: runs(t, { size: 24 }),
  })));
}
function caption(text, before = 60, after = 200, keepNext = false) {
  body.push(new Paragraph({ alignment: AlignmentType.CENTER, keepNext, spacing: { before, after },
    children: runs(text, { size: 22 }) }));
}

function pngSize(file) {
  const b = fs.readFileSync(file);
  return { w: b.readUInt32BE(16), h: b.readUInt32BE(20) };
}
function figure(key, file, widthIn, text) {
  const full = path.join(ROOT, file);
  const { w, h } = pngSize(full);
  const width = Math.round(widthIn * PX_PER_IN);
  const height = Math.round(width * h / w);
  body.push(new Paragraph({ alignment: AlignmentType.CENTER, keepNext: true, spacing: { before: 120, after: 0 },
    children: [new ImageRun({ type: "png", data: fs.readFileSync(full), transformation: { width, height },
      altText: { title: text, description: text, name: key } })] }));
  caption(`${F(key)}. ${text}`, 60, 220);
}

const thin = { style: BorderStyle.SINGLE, size: 4, color: "7F7F7F" };
const borders = { top: thin, bottom: thin, left: thin, right: thin };
function table(key, title, headers, rows, widths, opts = {}) {
  const total = widths.reduce((a, b) => a + b, 0);
  caption(`${T(key)}. ${title}`, 120, 100, true);
  const size = opts.size || 20;
  const keep = rows.length <= 9;
  const mkCell = (text, w, header, shade, bold) => new TableCell({
    borders, width: { size: w, type: WidthType.DXA },
    shading: shade ? { fill: shade, type: ShadingType.CLEAR, color: "auto" } : undefined,
    margins: { top: 60, bottom: 60, left: 90, right: 90 },
    verticalAlign: opts.vcenter ? VerticalAlign.CENTER : VerticalAlign.TOP,
    children: String(text).split("\n").map((line, i) => new Paragraph({
      alignment: opts.alignCols && !header && opts.alignCols[i === 0 ? 0 : 0] ? opts.alignCols : AlignmentType.LEFT,
      spacing: { line: 252, before: 0, after: 0 }, keepNext: keep,
      children: runs(line, { size, bold: header || bold }),
    })),
  });
  const trs = [new TableRow({ tableHeader: true, cantSplit: true,
    children: headers.map((h, i) => mkCell(h, widths[i], true, "DCE6F1")) })];
  rows.forEach((r, ri) => trs.push(new TableRow({ cantSplit: true,
    children: r.map((c, i) => {
      const align = opts.align && opts.align[i];
      const shade = opts.zebra && ri % 2 === 0 ? "EEF3FA" : (opts.highlightRow === ri ? "F2F2F2" : undefined);
      const cell = mkCell(c, widths[i], false, shade, opts.boldFirst && i === 0);
      if (align) cell.options = cell.options; // alignment handled below
      return align ? new TableCell({
        borders, width: { size: widths[i], type: WidthType.DXA },
        shading: shade ? { fill: shade, type: ShadingType.CLEAR, color: "auto" } : undefined,
        margins: { top: 60, bottom: 60, left: 90, right: 90 },
        children: String(c).split("\n").map((line) => new Paragraph({ alignment: align,
          spacing: { line: 252, before: 0, after: 0 }, keepNext: keep, children: runs(line, { size, bold: opts.boldFirst && i === 0 }) })),
      }) : cell;
    }) })));
  body.push(new Table({ width: { size: total, type: WidthType.DXA }, columnWidths: widths,
    alignment: AlignmentType.CENTER, layout: TableLayoutType.FIXED, rows: trs }));
  body.push(new Paragraph({ spacing: { before: 0, after: 120 }, children: [] }));
}
const R = AlignmentType.RIGHT, C = AlignmentType.CENTER, L = AlignmentType.LEFT;

// =====================================================================
// CONTENT
// =====================================================================

// ---------- Abstract ----------
body.push(new Paragraph({ pageBreakBefore: true, spacing: { after: 120 }, children: [new TextRun({ text: "Abstract", font: FONT, bold: true, size: 28 })] }));
P("Robots in an automated warehouse share narrow aisles, so a route that is shortest for one robot can run straight into another. This project builds a warehouse simulator for this Multi-Agent Path Finding (MAPF) problem and compares two planners on identical inputs. The baseline gives every robot its own A* shortest path and ignores the others. The main method, Cooperative A*, plans robots one at a time with A* over (cell, time) states and records each finished route in a shared reservation table, so later robots wait or detour around earlier ones. A longest-trip-first priority order and a promote-and-retry repair step complete the planner.");
P("On 50 random scenarios per robot count (5 to 50 robots, 350 scenarios in total), the baseline collided in 98% of scenarios at 10 robots and in every scenario from 15 robots upwards, with 107 collisions per scenario on average at 50 robots. Cooperative A* produced no collisions and left no robot unsolved in any of these scenarios. The cost was longer total travel (+3.6% at 5 robots, +28.2% at 50) and about 55 ms of planning at 50 robots, while the time until the last robot arrives rose by at most 1.1%. The planner is not complete: on a 100-robot scenario it leaves 21 robots unsolved, still without collisions.");
P("An interactive Pygame visualizer turns the planner into a live system. Users can drop obstacles, change goals, add or remove robots, drive one robot by hand, replay the A* search behind any route, ask why a robot is waiting, and run a continuous order-picking operation with task allocation. Every change triggers replanning from the current time step. Thirty-two unit tests and randomised stress tests check that the live system stays collision-free.");
P("Keywords: multi-agent path finding, A* search, Cooperative A*, reservation table, constraint satisfaction, intelligent agents, warehouse robotics.", { after: 0 });

// ---------- Introduction ----------
H1("1. Introduction");
H2("1.1 What is the Warehouse Robots Project?");
P("Warehouse Robots is a simulator and planner for a fleet of mobile robots on a grid warehouse floor. Each robot has a start cell and a goal cell. The planner computes a timed route for every robot so that no two robots ever occupy the same cell or pass through each other. A visualizer animates the plan, shows collisions, and lets the user change the warehouse while the robots are moving.");
H2("1.2 Problem Statement");
P("In an automated fulfilment centre, robots carry goods between storage racks and packing stations along aisles that are often one robot wide. If each robot follows its own shortest route, robots meet head-on in aisles, converge on the same cell, or block each other at their destinations. The problem is to plan routes for all robots together so that they reach their goals without any collision while keeping total travel and completion time low. In a real warehouse the situation also changes during execution: obstacles appear, new orders arrive, and people move through the same space. The planner must therefore be able to replan quickly from the current state.");
H2("1.3 Project Objectives");
P("The project has six objectives.", { after: 60 });
numbered([
  "Model a warehouse as a grid graph with shelves, one-cell aisles and docks, and generate reproducible robot scenarios.",
  "Implement single-robot A* as a baseline and show how often independent planning leads to collisions.",
  "Implement Cooperative A* with space-time search, a reservation table, a priority order and a repair step that guarantees collision-free output.",
  "Measure the cost of coordination (total path length, makespan, planning time) against the baseline and test the main design choices.",
  "Make the planner interactive: replan from the current step when the user changes the world, lets a person drive a robot, or adds orders.",
  "Explain the agent's decisions to the user and verify the system with unit tests and stress tests.",
]);
H2("1.4 Motivation");
P("Goods-to-person warehouses use hundreds of robots in one building [4]. Coordinating them is a classic AI planning problem: finding an optimal collision-free plan is NP-hard [16], so practical systems rely on heuristic search and good decompositions. The problem also connects most of the topics of the course: state-space search, heuristics, planning, constraint satisfaction, knowledge representation and intelligent agents.");
H2("1.5 Significance");
P("The project shows, on identical scenarios, how a simple coordination mechanism removes collisions that independent planning cannot avoid, and at what price. The interactive mode shows the same planner reacting to changes in real time, which is closer to how warehouse robots are actually operated.");
H2("1.6 Challenges");
P("The joint search space grows exponentially with the number of robots. Decoupled planning is fast but incomplete and depends on the planning order. Robots that stay at their goals become permanent obstacles. Live replanning must remain fast enough for a smooth animation, and a human-driven robot cannot be predicted beyond its next move.");
H2("1.7 Project Contribution");
P("The project delivers a tested Python implementation of Naive A* and Cooperative A*, an experimental comparison over 350 scenarios with an ablation of the heuristic and the priority order, and an interactive demonstrator with seven modes: Inspect, Crates, Set goal, Robots, A* view, Drive and Orders. The demonstrator explains in plain language why a robot waits, replays the search behind any route, and handles a continuous stream of orders.");
H2("1.8 Alignment with the Course");
P(`${T("course")} maps the units of CSE3705 Artificial Intelligence [17] to the parts of the project that apply them, together with the course outcomes they support.`, { keepNext: true });
table("course", "Mapping of course units and outcomes to the project.",
  ["Course unit", "Where it appears in the project", "CO"],
  [
    ["Introduction to AI", "Warehouse robot coordination as an AI problem; AI versus non-AI solution (fixed traffic rules versus search-based planning).", "CO1"],
    ["Search and problem solving", "State-space formulation; breadth-first search for exact distances; A* with Manhattan and exact-distance heuristics; admissibility, consistency and optimality.", "CO1, CO2"],
    ["Planning and constraint satisfaction", "MAPF as multi-agent planning; space-time planning; CSP formulation with vertex and swap constraints; worked instance.", "CO1, CO2"],
    ["Knowledge representation and reasoning", "Reservation table as a shared knowledge base; inference of why a robot waits; quick-fail reasoning about blocked goals.", "CO2"],
    ["Intelligent agents and expert systems", "PEAS description; goal-based planning agents; cooperative multi-agent environment; human-in-the-loop control.", "CO1"],
    ["Responsible AI", "Safety guarantees, transparency of decisions, human oversight and limits of the model.", "CO3"],
    ["Experiential project", "Working prototype, experiments, uncertainty from a dynamic environment and a human driver.", "CO3"],
  ], [2300, 5826, 900], { zebra: true, boldFirst: true });

// ---------- Literature Review ----------
H1("2. Literature Review");
P(`The studies below cover single-agent heuristic search, optimal and bounded-suboptimal MAPF solvers, prioritized planning, lifelong planning for warehouses, and learning-based approaches. ${T("lit")} summarizes what each study set out to do, how, what it found, and where its evidence or scope is limited.`);
table("lit", "Comparison of 14 studies on heuristic search and multi-agent path finding.",
  ["Paper / Authors", "Research Objective", "Methodology", "Setup", "Key Findings", "Research Gap / Future Scope"],
  [
    ["**A Formal Basis for the Heuristic Determination of Minimum Cost Paths**\nHart, Nilsson and Raphael (1968) [1]", "Find least-cost paths efficiently.", "Best-first search on f = g + h with an admissible heuristic h.", "Formal analysis on graphs.", "A* returns an optimal path when h never overestimates.", "Single agent; no other moving agents or time dimension."],
    ["**On Multiple Moving Objects**\nErdmann and Lozano-Pérez (1987) [2]", "Plan motions for several objects together.", "Prioritized planning in configuration-time space.", "Simulated objects and robot arms.", "Each object can be planned around higher-priority moving obstacles.", "Incomplete; results depend on the priority order."],
    ["**Cooperative Pathfinding**\nSilver (2005) [3]", "Coordinate many units on game maps.", "CA*, HCA* and WHCA* with a space-time reservation table.", "Grid maps from games.", "Reservations remove collisions at modest extra cost.", "Not complete or optimal; order-dependent."],
    ["**Coordinating Hundreds of Cooperative, Autonomous Vehicles in Warehouses**\nWurman, D'Andrea and Mountz (2008) [4]", "Describe the Kiva goods-to-person system.", "Mobile robots carry shelving pods to stations under central coordination.", "Deployed fulfilment centres.", "Robot fleets of hundreds of vehicles are practical in warehouses.", "Planning algorithms not published in detail; no open benchmark."],
    ["**Finding Optimal Solutions to Cooperative Pathfinding Problems**\nStandley (2010) [5]", "Solve MAPF optimally at larger scale.", "Operator decomposition and independence detection for coupled A*.", "Random grid instances.", "Solves much larger optimal instances than plain coupled A*.", "Still exponential when agents are tightly coupled."],
    ["**The Increasing Cost Tree Search for Optimal Multi-Agent Pathfinding**\nSharon et al. (2013) [6]", "Optimal MAPF with less search.", "Two-level search over per-agent path costs.", "Grids and game maps.", "Often faster than A*-based optimal solvers.", "Slows down when many agents must deviate."],
    ["**Conflict-Based Search for Optimal Multi-Agent Pathfinding**\nSharon et al. (2015) [7]", "Optimal MAPF by resolving conflicts.", "High-level tree over conflict constraints; low-level single-agent A*.", "Grids and game maps.", "Complete and optimal; strong in bottleneck maps.", "Run time grows quickly with dense agents."],
    ["**Suboptimal Variants of the Conflict-Based Search Algorithm**\nBarer et al. (2014) [8]", "Trade optimality for speed.", "Focal search at both CBS levels (ECBS).", "Grids and game maps.", "Much faster than CBS within a user-set cost bound.", "Dense, crowded instances remain hard."],
    ["**Lifelong Multi-Agent Path Finding for Online Pickup and Delivery Tasks**\nMa et al. (2017) [9]", "Assign a stream of tasks and plan paths continuously.", "Token Passing and Token Passing with Task Swaps.", "Simulated warehouse grids with task streams.", "Handles many agents and thousands of tasks in simulation.", "Assumes well-formed instances with parking endpoints."],
    ["**Searching with Consistent Prioritization for Multi-Agent Path Finding**\nMa et al. (2019) [10]", "Choose priority orders automatically.", "Priority-Based Search over partial priority orders.", "Grids including warehouse-like maps.", "Solves instances where fixed orders fail, with near-optimal cost.", "Incomplete in general."],
    ["**PRIMAL: Pathfinding via Reinforcement and Imitation Multi-Agent Learning**\nSartoretti et al. (2019) [11]", "Decentralized MAPF with learned policies.", "Reinforcement and imitation learning on local observations.", "Random grid worlds.", "Scales to many agents with decentralized execution.", "No guarantees; weaker in dense corridors than planners."],
    ["**Lifelong Multi-Agent Path Finding in Large-Scale Warehouses**\nLi et al. (2021) [12]", "High-throughput lifelong planning.", "Rolling-horizon collision resolution within a time window.", "Large simulated warehouse and sorting-centre maps.", "Better throughput and scalability than full-horizon replanning.", "Windowed plans can deadlock beyond the horizon."],
    ["**Priority Inheritance with Backtracking for Iterative Multi-Agent Path Finding**\nOkumura et al. (2022) [13]", "Very fast iterative MAPF.", "Plans one step at a time with priority inheritance and backtracking.", "Grid maps, one-shot and lifelong.", "Extremely fast and scalable to large agent counts.", "Solution quality is not optimal."],
    ["**Multi-Agent Pathfinding: Definitions, Variants, and Benchmarks**\nStern et al. (2019) [14]", "Unify MAPF terminology.", "Survey with a taxonomy of conflicts and objectives.", "Public grid benchmark maps.", "Standard definitions of vertex and swap conflicts, sum of costs and makespan.", "Defines the problem; proposes no new solver."],
  ], [1900, 1250, 1430, 1150, 1450, 1450], { zebra: true, size: 18 });

H2("2.1 Comparative Discussion");
P(`The reviewed approaches differ mainly in what they guarantee and how they scale. ${T("compare")} compares their design choices with this project. Reported run times across papers cannot be compared directly because maps, agent counts and hardware differ.`);
table("compare", "Comparison of reviewed approaches and the approach used in this project.",
  ["Approach", "Main technique", "Guarantees", "Key limitation", "This project"],
  [
    ["Coupled optimal search [5]", "A* over joint states", "Optimal, complete", "Exponential in the number of robots", "Explains why we decouple (Chapter 4)."],
    ["Conflict-based optimal [6], [7]", "Search over conflicts or costs", "Optimal, complete", "Slow in dense scenes", "Listed as future work for an optimality gap study."],
    ["Bounded-suboptimal [8]", "Focal search", "Within a cost bound", "Hard in very dense scenes", "Not used."],
    ["Prioritized planning [2], [3], [10]", "Plan robots in order with reservations", "Collision-free if all succeed", "Incomplete, order-dependent", "Implemented: Cooperative A* with longest-first order and promote-and-retry repair."],
    ["Lifelong and rolling-horizon [9], [12], [13]", "Replan as tasks arrive", "Mostly none", "Deadlocks, greedy allocation", "Order mode replans all robots whenever a destination changes."],
    ["Learning-based [11]", "Learned local policies", "None", "No safety guarantee", "Not used; search is explainable and verifiable."],
  ], [1750, 1700, 1300, 1700, 2576], { zebra: true, boldFirst: true });
P("Cooperative A* was chosen because it is the simplest method that guarantees collision-free output, fits the course's focus on heuristic search, runs in milliseconds for the robot counts studied, and can be explained step by step. Its known weaknesses, incompleteness and dependence on the planning order, are measured rather than hidden (Sections 8.6 and 9.2).");

// ---------- Methodology ----------
H1("3. Methodology");
H2("3.1 System Design");
P(`${F("arch")} shows the main components. The warehouse model produces maps and scenarios. The planners turn a scenario into timed paths and metrics. The live replanning engine and the order manager reuse the same planners when the world changes during execution. The visualizer and the experiment scripts consume the results.`);
figure("arch", "report/figures/fig_architecture.png", 6.0, "System architecture and data flow.");
H2("3.2 Planning Workflow");
P(`The same planners serve two uses (${F("workflow")}). In the offline experiments a scenario is solved once, before any robot moves, so both planners can be compared on identical inputs. In the interactive demo every change, such as a crate, a new goal, a key press in drive mode or a new order, starts a replan from the next whole time step.`);
figure("workflow", "report/figures/fig_workflow.png", 5.6, "Offline and interactive use of the same planners.");
H2("3.3 Artificial Intelligence Techniques Used");
P("The sections below follow the planner from the problem definition to the explanation shown to the user.");
H3("3.3.1 Problem Formulation as Multi-Agent Path Finding");
P("The warehouse is an undirected grid graph G = (V, E). Vertices are free cells and edges join horizontally or vertically adjacent free cells; shelf cells are not vertices. There are k robots, and robot i has a start s(i) and a goal g(i). Time is discrete. In each step every robot either moves to an adjacent cell or waits. A plan gives each robot a path that starts at s(i) and ends at g(i); after arriving, a robot stays at its goal.");
P("A plan is valid if it has no **vertex conflict** (two robots in the same cell at the same time) and no **swap conflict** (two robots exchanging cells in one step) [14]. Quality is measured by the **sum of costs** (total of all path lengths, including waits) and the **makespan** (time until the last robot arrives).");
H3("3.3.2 Uninformed Search: Breadth-First Search");
P("Breadth-first search (BFS) from a goal computes the exact number of moves from every free cell to that goal. Because all moves cost one, BFS distances are shortest-path distances. The project uses BFS three ways: as the exact-distance heuristic for space-time A*, to detect unreachable goals before searching, and to measure the driving distance from each idle robot to a new order in order mode.");
H3("3.3.3 Heuristic Search: A*");
P("A* expands the node with the smallest f = g + h, where g is the cost so far and h estimates the remaining cost [1], as covered under informed search in the course textbook [15]. The baseline planner runs A* for each robot on the static grid with the Manhattan distance heuristic and ignores all other robots. Each path is individually optimal, but nothing prevents collisions.");
H3("3.3.4 Heuristic Design: Admissibility and Consistency");
P("The cooperative planner uses the exact BFS distance to the goal as h. It is **admissible** because it ignores other robots and so can never overestimate the true cost. It is **consistent** because neighbouring cells differ by at most one in distance and every action costs one. With a consistent heuristic, A* returns a shortest path in the space-time graph, so each robot's path is optimal given the reservations already made, within a horizon of 3(width + height) + 2k steps. The Manhattan distance is also admissible and consistent but less informed; Section 8.6 compares the two.");
H3("3.3.5 Space-Time A*");
P(`To avoid other robots, a robot must reason about when it is where. The search state is therefore (cell, t). ${F("spacetime")} shows the five actions: four moves and wait. Each costs one and advances time by one. Waiting is an ordinary action, so the search can choose to wait in a side cell until an aisle clears. A robot may only finish at its goal at a time after which no other robot uses that cell, because it will stay there.`);
figure("spacetime", "report/figures/fig_spacetime.png", 6.0, "Space-time search state, actions and the reservation check.");
H3("3.3.6 Knowledge Representation: the Reservation Table");
P(`The reservation table is the shared knowledge base of the planner. It stores facts about the future that later robots must respect (${T("reservation")}). Before generating a successor, space-time A* queries the table; a move a → b at time t is allowed only if (b, t+1) is free and no robot is moving b → a at time t.`);
table("reservation", "Facts stored in the reservation table after a robot's path is fixed.",
  ["Fact", "Meaning", "Prevents"],
  [
    ["Vertex reservation (cell, t)", "A robot occupies the cell at time step t.", "Vertex conflicts"],
    ["Edge reservation (a → b, t)", "A robot moves from a to b between t and t+1.", "Swap (head-on) conflicts"],
    ["Parked goal (cell, from t)", "A robot stays on its goal from its arrival time onwards.", "Driving through a parked robot"],
  ], [2700, 4126, 2200], { zebra: true, boldFirst: true });
H3("3.3.7 Cooperative A*: Priority and Repair");
P(`Cooperative A* [3] plans robots one at a time against the reservation table (${F("coopflow")}). By default the robots with the **longest trips are planned first**, so they receive unconstrained shortest paths and short trips fit around them. If a robot finds no route, it is **promoted to the front of the queue** and all robots are replanned, up to ten times. If it still fails, it is declared **unsolved**: it stays at its start cell, that cell is reserved before anyone else is planned, and the remaining robots plan around it. This guarantees that the output never contains a collision, even when some robots cannot be served.`);
figure("coopflow", "report/figures/fig_coop_flow.png", 5.8, "Cooperative A* with longest-first priority and promote-and-retry repair.");
H3("3.3.8 Online Replanning in a Dynamic Environment");
P(`In the interactive demo the user can change the problem while robots are moving (${F("replan")}). A change made at time t takes effect at the next whole step k (t rounded up), so no robot is caught between two cells. Every robot keeps its route up to step k, its cell at step k becomes its new start, and the selected planner solves the new problem with any crates added to the map. The new routes are joined to the old ones, and the event log reports which robots changed route, by how many steps, and how long planning took. Because Cooperative A* replans all robots from their current cells, the result after every change is again collision-free by construction.`);
figure("replan", "report/figures/fig_replanning.png", 6.0, "Replanning from the commit step after a change.");
H3("3.3.9 Human in the Loop: Drive Mode");
P(`A person can take over one robot and steer it with the keyboard. The planner cannot predict a human, so the driven robot becomes a **moving obstacle with a one-step forecast** (${F("drive")}). At every step the chosen move is written into the reservation table before any other robot is planned, and the driven robot is assumed to stay where it ends up. All other robots are then replanned. A **brake rule** refuses the human's move if another robot holds the target cell. A robot whose goal is covered by the human, or whose route is walled off, waits instead of searching in vain (a quick-fail check). Under the naive planner nothing reserves the human's cell, so robots drive into it, which shows the difference between the planners in a new way.`);
figure("drive", "report/figures/fig_drive.png", 6.0, "One step of the drive-mode cycle.");
H3("3.3.10 Lifelong Planning and Task Allocation: Order Mode");
P(`Order mode turns the one-shot problem into a **lifelong** one, closer to a real fulfilment centre [9], [12]. Orders appear on random shelves or where the user clicks. Each order passes through the stages in ${F("orders")}. **Task allocation** is greedy: the oldest unassigned order goes to the idle robot with the shortest BFS driving distance to the shelf. The robot drives to the aisle cell next to the shelf, picks the item, carries it to a free cell in the packing dock, and then returns to the loading dock. Whenever any robot gets a new destination, all robots are replanned with Cooperative A*. Idle robots have the shortest trips, so they are planned last and step aside for working robots.`);
figure("orders", "report/figures/fig_orders.png", 6.0, "Order lifecycle and task allocation.");
H3("3.3.11 Explainable Decisions");
P("For a selected robot, the inspector reads the reservation table and states in plain language its planning priority, how many steps it still needs compared with the shortest possible route, and why it is waiting, for example \"Robot 3 has (10,5) reserved at step 14\". The A* view re-runs the exact search that produced the robot's route and replays it: expanded (cell, time) states light up in order, moves rejected by the reservation table are marked with red crosses, and the final route appears. The replay rebuilds the table from the robots planned before it, so the replayed route is identical to the actual plan; the tests check this for every robot.");
H3("3.3.12 Intelligent-Agent Perspective");
P(`${F("peas")} applies the PEAS framework. Each robot's planner is a **goal-based agent**: it searches for a sequence of actions that reaches its goal rather than reacting only to the current percept. The robots share one objective, so the environment is cooperative. ${T("envprops")} lists the environment properties.`);
figure("peas", "report/figures/fig_peas.png", 5.8, "PEAS description and the perceive-reason-act cycle.");
table("envprops", "Properties of the task environment.",
  ["Property", "Offline experiments", "Interactive demo"],
  [
    ["Observable", "Fully observable", "Fully observable; human intent visible one step ahead"],
    ["Deterministic", "Deterministic", "Deterministic moves; human choices are not predictable"],
    ["Static or dynamic", "Static between planning and execution", "Dynamic: crates, goals, robots and orders change"],
    ["Discrete", "Discrete cells and time steps", "Discrete cells and time steps"],
    ["Episodic", "Sequential", "Sequential and lifelong in order mode"],
    ["Agents", "Multi-agent, cooperative", "Multi-agent, cooperative, with one human agent"],
  ], [2000, 3200, 3826], { zebra: true, boldFirst: true });

// ---------- State-space search ----------
H1("4. Problem as State-Space Search");
H2("4.1 State, Actions and Transitions");
P(`For a single robot in space-time A*, a state is (cell, t). The initial state is (start, 0). The goal test is reaching the goal cell at a time after which the cell is free for good. ${T("states")} lists the elements of the formulation.`);
table("states", "Space-time search formulation for one robot.",
  ["Element", "Definition", "Notes"],
  [
    ["State", "(cell, time step t)", "Cell is a free grid cell."],
    ["Initial state", "(s(i), 0), or (cell at k, k) when replanning", "Replanning starts at the commit step k."],
    ["Actions", "Up, down, left, right, wait", "Each costs 1 and advances t by 1."],
    ["Transition", "(c, t) → (c', t+1) if c' is free and allowed by the table", "Swap with a reserved move is forbidden."],
    ["Goal test", "Cell = g(i) and no later reservation of g(i)", "The robot then parks there."],
    ["Path cost", "Number of steps, including waits", "Sum over robots gives the sum of costs."],
    ["Heuristic", "Exact BFS distance to g(i)", "Admissible and consistent."],
  ], [1800, 4026, 3200], { zebra: true, boldFirst: true });
H2("4.2 Size of the Search Space");
P(`The warehouse has 331 free cells. Searching for all robots at once would use joint states that hold every robot's cell, so the number of states grows as 331^{k} and the branching factor as 5^{k}. ${T("spacesize")} compares this with the decoupled space-time search that Cooperative A* performs for each robot.`);
table("spacesize", "Joint versus decoupled search space on the 25 × 19 warehouse.",
  ["Robots k", "Joint states (331^{k})", "Joint branching (5^{k})", "Space-time states per robot (331 × horizon)"],
  [
    ["1", "331", "5", "331 × 134 = 44,354"],
    ["10", "about 1.6 × 10^{25}", "9,765,625", "331 × 152 = 50,312"],
    ["50", "about 10^{126}", "about 8.9 × 10^{34}", "331 × 232 = 76,792"],
  ], [1300, 2600, 2300, 2826], { align: [C, C, C, C] });
P("The joint space is far beyond any search for even ten robots, while each decoupled search stays below 80,000 states. In practice A* with the exact-distance heuristic expands far fewer: about 200 nodes in total for 5 robots and about 23,500 for 50 robots (Section 8.5). This is why the project plans robots one at a time and accepts the loss of completeness and optimality that comes with it.");
H2("4.3 Search versus Planning");
P("The course distinguishes search from planning. Here each robot's search produces a plan, a timed sequence of actions, rather than a single decision. Cooperative A* is a form of decoupled multi-agent planning: the global plan is assembled from individual plans, and the reservation table carries the commitments of earlier plans into later searches. In the interactive mode planning and execution are interleaved: the system executes a plan, observes a change, and replans from the current state.");

// ---------- CSP ----------
H1("5. Problem as a Constraint Satisfaction Problem");
H2("5.1 Variables, Domains and Constraints");
P(`MAPF can also be written as a Constraint Satisfaction Problem (CSP): find a value for every variable from its domain so that all constraints hold. ${T("csp")} gives the formulation used to reason about the planner.`);
table("csp", "Constraint satisfaction formulation of the warehouse MAPF problem.",
  ["CSP element", "Representation", "Explanation"],
  [
    ["Variables", "X(i, t): the cell of robot i at time t, for t = 0 … H", "One variable per robot per time step up to the horizon H."],
    ["Domains", "The free cells V, minus crates in the live mode", "Shelf cells are never values."],
    ["Unary constraints", "X(i, 0) = s(i); X(i, t) = g(i) for all t ≥ arrival time", "Start and parking at the goal."],
    ["Movement constraint", "X(i, t+1) = X(i, t) or adjacent to it", "Robots move one cell or wait."],
    ["Vertex constraint", "X(i, t) ≠ X(j, t) for i ≠ j", "No two robots in one cell."],
    ["Swap constraint", "Not (X(i, t+1) = X(j, t) and X(j, t+1) = X(i, t))", "No passing through each other."],
    ["Objective", "Minimize the sum of costs (or makespan)", "Makes it a constraint optimization problem."],
  ], [1900, 3800, 3326], { zebra: true, boldFirst: true });
H2("5.2 Cooperative A* as Sequential Assignment");
P("Cooperative A* solves this CSP robot by robot. Planning robot i assigns all variables X(i, 0 … H) at once, using A* to find the cheapest assignment that is consistent with the variables already assigned. The reservation table is the record of those earlier assignments, and checking it before each move is constraint checking during search. The priority order plays the role of a variable-ordering heuristic: the longest trips, the most constrained robots in terms of distance, are assigned first.");
P("Unlike backtracking search, Cooperative A* never revises an earlier robot's path in response to a later failure, except through the repair step, which restarts the assignment with a new order. This is the reason it can fail on solvable instances (Chapter 6). A complete solver such as Conflict-Based Search [7] would branch on the conflicting constraint instead.");

// ---------- CSP instance ----------
H1("6. CSP for a Particular Instance");
P(`${F("corridor")} shows a small instance computed with the project's planners. A corridor of seven cells has one side pocket above the fifth cell. Robot A starts at the left end and must reach the sixth cell; robot B starts at the right end and must reach the second cell. Both shortest paths are five steps long and pass through each other.`);
figure("corridor", "report/figures/fig_corridor.png", 5.0, "Corridor instance: naive plans collide; Cooperative A* uses the pocket.");
P(`Naive A* assigns both robots their shortest paths. At t = 3 both are in cell (3, 1), which violates the vertex constraint X(A, 3) ≠ X(B, 3). Cooperative A* plans A first (the tie on trip length is broken by robot number) and reserves A's path. B's search then finds the cheapest consistent assignment: it drives to the cell below the pocket, waits one step, enters the pocket as A arrives, and continues once A has passed (${T("timeline")}). The plan has no conflict, a sum of costs of 13 instead of 10, and a makespan of 8 instead of 5. The search expanded 20 nodes.`);
table("timeline", "Cooperative A* assignment for the corridor instance (cells as (x, y)).",
  ["t", "0", "1", "2", "3", "4", "5", "6", "7", "8"],
  [
    ["Robot A", "(0,1)", "(1,1)", "(2,1)", "(3,1)", "(4,1)", "(5,1)", "(5,1)", "(5,1)", "(5,1)"],
    ["Robot B", "(6,1)", "(5,1)", "(4,1)", "(4,1)", "(4,0)", "(4,1)", "(3,1)", "(2,1)", "(1,1)"],
  ], [1100, 880, 880, 880, 880, 880, 880, 880, 880, 880], { align: [L, C, C, C, C, C, C, C, C, C], boldFirst: true });
P(`Moving the pocket one cell to the left changes the outcome (${F("corridorFail")}). A, planned first, still takes its straight path and reaches the pocket's entrance at t = 3, but B cannot reach the pocket before A blocks it, and A parks on its goal at t = 5, closing the corridor behind it. B finds no route even after ten repair attempts and is reported unsolved; the output stays collision-free. A valid plan exists if A waits one step for B, but a prioritized planner never delays a robot that has already been planned. This is the incompleteness discussed in Section 5.2.`);
figure("corridorFail", "report/figures/fig_corridor_fail.png", 5.0, "Same corridor with the pocket one cell to the left: B is left unsolved.");

// ---------- Implementation ----------
H1("7. Implementation");
H2("7.1 Tools and Code Structure");
P(`The project is written in Python 3 (tested with 3.13) and uses Pygame 2.6 for the visualizer and matplotlib for charts; it has no other dependencies. ${T("modules")} lists the modules. The code totals about 2,800 lines including tests and experiments. The repository is public on GitHub [18].`);
table("modules", "Project modules.",
  ["File", "Lines", "Responsibility"],
  [
    ["warehouse/grid.py", "64", "Grid graph, shelf layout, docks and seeded random scenarios"],
    ["warehouse/astar.py", "49", "Baseline A* with the Manhattan heuristic"],
    ["warehouse/coop_astar.py", "146", "Reservation table, BFS distances, space-time A* with quick-fail"],
    ["warehouse/conflicts.py", "39", "Vertex and swap conflict detection"],
    ["warehouse/planners.py", "160", "Naive and Cooperative planners, priority orders, repair, metrics"],
    ["warehouse/live.py", "511", "Online replanning, drive mode, search replay and explanations"],
    ["warehouse/orders.py", "186", "Order stream and nearest-idle-robot task allocation"],
    ["visualizer.py", "1,092", "Interactive Pygame animation, mode bar, inspector, event log"],
    ["experiments.py", "185", "Planner comparison and ablation, CSV results and charts"],
    ["tests/", "367", "32 unit tests for planners and the interactive layer"],
  ], [2700, 900, 5426], { zebra: true, align: [L, R, L] });
H2("7.2 Warehouse Model and Scenarios");
P("The warehouse is a 25 × 19 grid with 331 free cells and 144 shelf cells. Shelves form blocks two cells wide and four cells tall separated by one-cell aisles, with wider cross-aisles and three-column docks on the left (loading) and right (packing). The one-cell aisles are deliberate: they are where robots meet head-on, so they stress the planners. Every free cell is reachable from every other.");
P("There is no external dataset. A scenario with k robots draws k distinct start cells and k distinct goal cells, never a goal on a start, from a seeded random number generator. A seed fully determines the problem, so both planners are compared on identical inputs and every experiment can be reproduced.");
H2("7.3 Planners and Metrics");
P("Both planners return a common result: the timed paths, the goals, the number of nodes expanded, the planning time, the unsolved robots, the number of repair attempts and the planning order. A separate conflict checker scans all paths for vertex and swap conflicts, treating parked robots as occupying their goals, and is used on both planners' output. The cooperative planner supports three priority orders (longest first, shortest first, robot number) and two heuristics (exact distance, Manhattan) for the ablation study.");
H2("7.4 Live Replanning Engine");
P("The live engine stores every robot's full timed route, the time it was added, and any crates. Each action, such as toggling a crate, setting a goal, adding or removing a robot, switching planner, taking or releasing control, or advancing a step in drive and order modes, commits at the next whole step, rebuilds the scenario from the robots' cells at that step, and replans. Editing after stepping back in time first rebases the history to that step. Refused edits, such as a crate on a robot or on a goal, return a reason instead of changing the world.");
H2("7.5 Order Manager");
P("The order manager keeps a queue of orders with their shelf, assigned robot and stage. On every step it releases new random orders when automatic orders are on, advances robots that reached their pick or drop cell, assigns queued orders to the nearest idle robots, and sends finished robots back to a free parking cell in the loading dock. If a robot carrying an order is removed, the order returns to the queue.");
H2("7.6 Interactive Visualizer");
P(`The visualizer draws a top-down warehouse floor with pallet racks, docks behind hazard stripes, numbered robots with a front light in the direction of travel, remaining routes and goal rings. A side panel shows the status, time step, arrivals, collisions, sum of costs, makespan, replans and planning time, together with the robot inspector and the event log. The planner can be switched at any time to run the same scenario under either planner. ${T("modes")} lists the seven interaction modes.`);
table("modes", "Interaction modes of the visualizer (keys 1 to 7).",
  ["Mode", "What a click or key does", "AI concept shown"],
  [
    ["1 Inspect", "Select a robot and read its priority, remaining steps and why it waits", "Explainability, reservation table"],
    ["2 Crates", "Drop or remove a crate; affected robots re-route and flash an amber ring", "Replanning in a dynamic environment"],
    ["3 Set goal", "Pick a robot, then its new destination", "Goal-based agent"],
    ["4 Robots", "Add a robot on an empty cell or remove one", "Scalability, repair"],
    ["5 A* view", "Replay the search behind a robot's route", "Heuristic search, node expansion"],
    ["6 Drive", "Steer one robot with the arrow keys or WASD", "Human in the loop, uncertainty"],
    ["7 Orders", "Continuous picking; click a shelf to add an order, O toggles automatic orders", "Lifelong planning, task allocation"],
  ], [1400, 4826, 2800], { zebra: true, boldFirst: true });
H2("7.7 Responsiveness");
P("Two measures keep the live modes smooth without changing any plan. Live replanning allows three repair attempts instead of ten. An optional quick-fail check in space-time A* returns \"no route\" at once when another robot is parked on the goal for good, or when robots parked from the start wall the goal off. Before this, such searches explored every time step up to the horizon and could freeze the animation for about a second. On 18 crowded scenarios (60 to 100 robots, 66 stuck robots) the plans with and without quick-fail were identical. The offline experiments use neither change, so their results are unaffected.");
H2("7.8 Reproducibility");
P("Running the experiment script regenerates all CSV files and charts in the results folder, and the figure script regenerates the diagrams in this report. The commands are listed in the repository README. Planning times depend on the machine; only the trends are meaningful.");

// ---------- Results ----------
H1("8. Results and Performance");
H2("8.1 Visual Demonstration");
P(`${F("naive")} and ${F("coop")} show the same 14-robot scenario (seed 3) shortly after the first collision under Naive A*. With independent planning, robots 5 and 6 occupy the same cell in the bottom aisle at step 7 (red badge), the first of several collisions in this scenario. With Cooperative A* the same robots wait or detour and no collision occurs.`);
figure("naive", "screenshots/p2_naive.png", 5.3, "Naive A*: a collision flagged in the bottom aisle (seed 3, 14 robots).");
figure("coop", "screenshots/p2_coop.png", 5.3, "Cooperative A* on the same scenario: no collisions.");
H2("8.2 Interactive Demonstration");
P(`${F("liveShot")} to ${F("ordersShot")} show the interactive modes. Dropping crates in busy aisles re-routes the affected robots and marks them with amber rings. The A* view shows the explored (cell, time) states and the moves rejected by reservations. In drive mode the other robots plan around the human-driven robot. In order mode robots pick parcels from shelves and deliver them to the packing dock while the panel tracks deliveries, queue length and throughput.`);
figure("liveShot", "screenshots/p5_live_replan.png", 5.3, "Live replanning after crates were dropped; re-routed robots are ringed.");
figure("astarShot", "screenshots/p6_astar_view.png", 5.3, "A* view: explored states and red crosses where reservations block a move.");
figure("driveShot", "screenshots/p6_drive.png", 5.3, "Drive mode: a person steers one robot and the others replan around it.");
figure("ordersShot", "screenshots/p6_orders.png", 5.3, "Order mode: continuous picking with nearest-idle-robot allocation.");
H2("8.3 Experimental Setup");
P("All numbers are means over 50 random scenarios (seeds 0 to 49) for each robot count from 5 to 50. Both planners solve the same scenarios. A collision is one conflict event, a vertex or swap conflict at one time step. Planning times were measured on a MacBook Air (Apple M4) and will vary by machine; the project was also developed and run on a Lenovo LOQ laptop.");
H2("8.4 Naive versus Cooperative A*");
P(`${T("scal")} and ${F("collisions")} summarize the comparison. Independent A* collides more as the warehouse fills: from 10 robots upwards almost every scenario has a collision, and the count grows faster than linearly, to 107 collisions per scenario at 50 robots. Cooperative A* had **zero collisions and zero unsolved robots in all 350 scenarios**.`);
table("scal", "Naive versus Cooperative A* (means over 50 scenarios per row).",
  ["Robots", "Naive collisions", "Naive: scenarios with a collision", "Coop. collisions", "Coop. unsolved", "Sum of costs naive → coop.", "Makespan naive → coop.", "Coop. planning time"],
  [
    ["5", "1.2", "60%", "0", "0", "77.0 → 79.8 (+3.6%)", "24.6 → 24.6", "1.7 ms"],
    ["10", "4.0", "98%", "0", "0", "156.7 → 168.9 (+7.8%)", "28.7 → 28.7", "4.0 ms"],
    ["15", "9.3", "100%", "0", "0", "238.3 → 263.5 (+10.6%)", "29.6 → 29.6", "6.4 ms"],
    ["20", "16.9", "100%", "0", "0", "312.3 → 354.7 (+13.6%)", "31.2 → 31.2", "10.9 ms"],
    ["30", "39.0", "100%", "0", "0", "471.0 → 560.2 (+19.0%)", "32.1 → 32.1", "17.0 ms"],
    ["40", "69.8", "100%", "0", "0", "645.2 → 798.2 (+23.7%)", "33.2 → 33.3", "29.0 ms"],
    ["50", "107.2", "100%", "0", "0", "794.4 → 1018.3 (+28.2%)", "34.0 → 34.4 (+1.1%)", "55.0 ms"],
  ], [800, 1000, 1150, 950, 900, 1750, 1426, 1050], { align: [C, C, C, C, C, C, C, C], size: 19 });
figure("collisions", "results/collisions.png", 5.6, "Mean collisions per scenario against the number of robots.");
H2("8.5 Price of Coordination and Planning Time");
P(`Avoiding collisions costs extra travel because robots wait and detour: the sum of costs rises steadily with crowding, to +28.2% at 50 robots (${F("overhead")}). The makespan, however, is almost unchanged (at most +1.1%). The last robot to arrive is typically one with a long trip, planned first, so it is not delayed.`);
figure("overhead", "results/overhead.png", 5.6, "Extra sum of costs and makespan of Cooperative A* relative to Naive A*.");
P(`Cooperative A* takes longer to plan than the baseline, 55 ms against 2.9 ms at 50 robots, because later robots search a space cluttered with reservations (${F("runtime")}). Nodes expanded grow from about 200 for 5 robots to about 23,500 for 50. Planning time grows faster than linearly, about 33 times higher for 10 times the robots, but stays well within what is needed to plan ahead over this range.`);
figure("runtime", "results/runtime.png", 5.6, "Planning time against the number of robots.");
H2("8.6 Design Choices");
P(`${T("ablation")} and ${F("ablation")} compare variants of the cooperative planner on 50 scenarios with 40 robots.`);
table("ablation", "Ablation of the heuristic and the priority order (40 robots, 50 scenarios).",
  ["Variant", "Sum of costs", "Makespan", "Planning time", "Nodes expanded", "Repairs per scenario"],
  [
    ["Longest first, exact distance (default)", "798.2", "33.3", "29.9 ms", "10,544", "0.14"],
    ["Longest first, Manhattan heuristic", "797.8", "33.3", "32.2 ms", "10,761", "0.12"],
    ["Shortest first, exact distance", "715.6 (−10.4%)", "39.2 (+17.7%)", "36.9 ms", "14,399 (+36.6%)", "0.22"],
    ["Robot-number order, exact distance", "767.9 (−3.8%)", "35.4 (+6.4%)", "25.1 ms", "8,186 (−22.4%)", "0.08"],
  ], [2900, 1300, 1200, 1150, 1350, 1126], { align: [L, C, C, C, C, C], zebra: true });
figure("ablation", "results/ablation.png", 6.2, "Effect of the heuristic and the priority order.");
bullets([
  "**Heuristic.** The exact-distance and Manhattan heuristics gave the same plan quality (sum of costs within 0.1%) and almost the same search effort (2% fewer nodes with exact distance). On this fairly open layout Manhattan distance is already close to the true distance, so the sharper heuristic gains little.",
  "**Priority order is a trade-off.** Shortest first minimizes total travel (−10.4%) but the last robot arrives 17.7% later and the search does more work; longest first gives the earliest finish. Longest first is the default because finishing the whole batch sooner matters more in a warehouse than a few percent of total distance.",
  "**Caveat.** All comparisons are means of 50 scenarios without confidence intervals; differences below one percent should be read as no difference.",
]);
H2("8.7 Functional Verification");
P(`${T("tests")} summarizes the checks run on 20 November 2026 for revision f4c8927. The unit tests were rerun for this report; the stress tests were run during development with throwaway scripts that are not part of the repository.`);
table("tests", "Unit tests and stress tests.",
  ["Check", "Result", "Coverage"],
  [
    ["Planner unit tests", "12 passed, 0 failed", "Conflict detection, waiting and detouring, 75 random scenarios with 4 to 20 robots, baseline collisions, unreachable goals, corridor swap, 100-robot overload, option validation"],
    ["Interactive unit tests", "20 passed, 0 failed", "Replanning history, crates, refused edits, goals, adding and removing robots, rewinding, explanations, drive mode, orders, allocation, A* replay, quick-fail"],
    ["Cross-checks of the planners", "All agreed", "A* lengths against BFS on 2,000 random pairs; space-time A* with an empty table on 500 pairs; independent collision checker on 410 plans"],
    ["Live edit stress test", "No collision", "1,402 random edits on 60 scenarios, including edits after stepping back; slowest replan about 0.13 s"],
    ["Drive and order stress test", "No collision", "15,000 steps over 60 scenarios with driving, orders, crates and robot changes; 2,661 deliveries; slowest step 86 ms"],
    ["User-interface stress test", "No crash", "Over 200,000 frames of random clicks and key presses across all seven modes"],
  ], [2300, 1700, 5026], { zebra: true, boldFirst: true });
H2("8.8 Representative Cases");
table("cases", "Representative behaviour and the evidence for it.",
  ["Scenario", "Verified behaviour", "Evidence"],
  [
    ["Two robots meet head-on in a corridor with a pocket", "Naive collides at t = 3; Cooperative A* uses the pocket, no collision", "Corridor instance, Chapter 6"],
    ["Corridor where the only fix is to delay the first robot", "Second robot reported unsolved; output still collision-free", "Corridor instance and unit test"],
    ["100 robots on the 25 × 19 map (seed 1)", "21 robots unsolved, zero collisions, about 3 s of planning", "Overload unit test and measured run"],
    ["Crate dropped on a robot's route while playing", "Robot re-routes from the next step; history unchanged", "Interactive unit tests"],
    ["Human drives a robot through the aisles", "Other robots replan around it every step; no collision", "Drive-mode unit test"],
    ["Human parks on another robot's goal", "That robot waits instead of searching; others avoid the human", "Drive-mode unit test"],
    ["Robot carrying an order is removed", "Order returns to the queue and is reassigned", "Order unit test"],
  ], [2800, 3826, 2400], { zebra: true });

// ---------- Discussion ----------
H1("9. Discussion");
H2("9.1 Strengths and Practical Limits");
P("Cooperative A* removes every collision in the experiments at a moderate and predictable price, and it does so with a mechanism that can be inspected: each wait or detour can be traced to a specific reservation. This is what makes the explanations in the inspector and the A* view possible. The planner is also fast enough to replan all robots after every change, which lets the same code handle obstacles, a human driver and a stream of orders.");
P("The price is paid in total travel, not in completion time. Robots with short trips absorb most of the waiting, because they are planned last. This is efficient for the batch but means that the cost of coordination is not shared evenly among robots.");
H2("9.2 Limitations");
bullets([
  "**Not complete or optimal.** On crowded layouts some robots cannot be served. With 100 robots on the same map, 21 are left unsolved (still with zero collisions) and planning takes about 3 seconds. The experiments stop at 50 robots, about 15% of the free cells.",
  "**One map.** All results are on a single layout. Layouts with more dead ends could behave differently.",
  "**Simplified world.** Moves are synchronous and take one step; robots have no size, acceleration or turning, and execution never fails or is delayed.",
  "**Interactive modes.** The human driver is forecast only one step ahead, so robots near the driver may re-route often. Order allocation is greedy, not optimal. Rewinding is disabled while driving or running orders. Interactive results are verified by stress tests, not included in the charts.",
  "**Timing.** Python run times depend on the machine; only trends are meaningful.",
]);
H2("9.3 Ethical Considerations and Responsible AI");
P("**Safety.** The collision-free guarantee holds only within the model. Real robots also need sensors, safe stopping distances and a fallback when the plan and reality disagree. The simulator should be treated as a planning layer, not as a safety system.");
P("**Human oversight.** Drive mode puts a person in control of one robot, and the planner adapts to the person rather than the reverse. In shared spaces, the system should yield to people; the brake rule only prevents the human-driven robot from moving into another robot.");
P("**Transparency.** The inspector and the A* view explain why each robot moves the way it does. This supports debugging and trust, but an explanation describes the plan; it does not prove that the plan is good.");
P("**Fairness and workforce impact.** The priority order decides which robots wait, so it encodes a policy choice. Warehouse automation also changes the work of people in the building; such systems should be introduced with attention to their safety and roles. The project uses no personal data.");

// ---------- Conclusion ----------
H1("10. Conclusion");
P("Planning each warehouse robot independently with A* produced collisions in almost every non-trivial scenario. Planning in space-time with a shared reservation table removed all collisions across 350 scenarios with up to 50 robots, at the cost of up to 28% more total travel, essentially no change in the time to finish, and tens of milliseconds of planning. The method is simple and explainable but incomplete, and the planning order matters, as the ablation and the corridor instance show.");
P("The interactive visualizer turns the planner into a live system that replans after every change, accepts a human driver, runs a continuous order stream, and explains each decision. Future work should add Conflict-Based Search to measure how far Cooperative A* is from optimal on the same scenarios, measure order-mode throughput against robot count, compare greedy allocation with an optimal assignment such as the Hungarian algorithm, and test other warehouse layouts with confidence intervals.");

// ---------- References ----------
H1("References");
const refs = [
  "P. E. Hart, N. J. Nilsson and B. Raphael. \"A Formal Basis for the Heuristic Determination of Minimum Cost Paths.\" IEEE Transactions on Systems Science and Cybernetics, vol. 4, no. 2, pp. 100–107, 1968.",
  "M. Erdmann and T. Lozano-Pérez. \"On Multiple Moving Objects.\" Algorithmica, vol. 2, pp. 477–521, 1987.",
  "D. Silver. \"Cooperative Pathfinding.\" Proceedings of the AAAI Conference on Artificial Intelligence and Interactive Digital Entertainment (AIIDE), pp. 117–122, 2005.",
  "P. R. Wurman, R. D'Andrea and M. Mountz. \"Coordinating Hundreds of Cooperative, Autonomous Vehicles in Warehouses.\" AI Magazine, vol. 29, no. 1, pp. 9–19, 2008.",
  "T. Standley. \"Finding Optimal Solutions to Cooperative Pathfinding Problems.\" Proceedings of the AAAI Conference on Artificial Intelligence, 2010.",
  "G. Sharon, R. Stern, M. Goldenberg and A. Felner. \"The Increasing Cost Tree Search for Optimal Multi-Agent Pathfinding.\" Artificial Intelligence, vol. 195, pp. 470–495, 2013.",
  "G. Sharon, R. Stern, A. Felner and N. R. Sturtevant. \"Conflict-Based Search for Optimal Multi-Agent Pathfinding.\" Artificial Intelligence, vol. 219, pp. 40–66, 2015.",
  "M. Barer, G. Sharon, R. Stern and A. Felner. \"Suboptimal Variants of the Conflict-Based Search Algorithm for the Multi-Agent Pathfinding Problem.\" Proceedings of the Symposium on Combinatorial Search (SoCS), 2014.",
  "H. Ma, J. Li, T. K. S. Kumar and S. Koenig. \"Lifelong Multi-Agent Path Finding for Online Pickup and Delivery Tasks.\" Proceedings of AAMAS, pp. 837–845, 2017.",
  "H. Ma, D. Harabor, P. J. Stuckey, J. Li and S. Koenig. \"Searching with Consistent Prioritization for Multi-Agent Path Finding.\" Proceedings of the AAAI Conference on Artificial Intelligence, pp. 7643–7650, 2019.",
  "G. Sartoretti, J. Kerr, Y. Shi, G. Wagner, T. K. S. Kumar, S. Koenig and H. Choset. \"PRIMAL: Pathfinding via Reinforcement and Imitation Multi-Agent Learning.\" IEEE Robotics and Automation Letters, vol. 4, no. 3, pp. 2378–2385, 2019.",
  "J. Li, A. Tinka, S. Kiesel, J. W. Durham, T. K. S. Kumar and S. Koenig. \"Lifelong Multi-Agent Path Finding in Large-Scale Warehouses.\" Proceedings of the AAAI Conference on Artificial Intelligence, vol. 35, no. 13, pp. 11272–11281, 2021.",
  "K. Okumura, M. Machida, X. Défago and Y. Tamura. \"Priority Inheritance with Backtracking for Iterative Multi-Agent Path Finding.\" Artificial Intelligence, vol. 310, article 103752, 2022.",
  "R. Stern et al. \"Multi-Agent Pathfinding: Definitions, Variants, and Benchmarks.\" Proceedings of the Symposium on Combinatorial Search (SoCS), pp. 151–158, 2019.",
  "S. Russell and P. Norvig. Artificial Intelligence: A Modern Approach. Pearson.",
  "J. Yu and S. M. LaValle. \"Structure and Intractability of Optimal Multi-Robot Path Planning on Graphs.\" Proceedings of the AAAI Conference on Artificial Intelligence, 2013.",
  "CSE3705 Artificial Intelligence. Course handout, BML Munjal University, Academic Year 2026–27.",
  "Warehouse Robots: Multi-Agent Path Finding. Source repository, November 2026. https://github.com/tanmaysangwan/Amazon-Warehouse-AIPRJ",
];
refs.forEach((r, i) => body.push(new Paragraph({
  spacing: { line: 300, after: 120 }, indent: { left: 560, hanging: 560 },
  children: [new TextRun({ text: `[${i + 1}]\t`, font: FONT, size: 24 }), ...runs(r, { size: 24 })],
  tabStops: [{ type: TabStopType.LEFT, position: 560 }],
})));

// =====================================================================
// COVER and TOC
// =====================================================================
const cb = (text, size, after = 0, before = 0) => new Paragraph({ alignment: AlignmentType.CENTER,
  spacing: { before, after, line: 276 }, children: [new TextRun({ text, font: FONT, bold: true, size })] });
const cover = [
  cb("Project Report", 32, 120, 600),
  cb("Artificial Intelligence", 32, 480),
  cb("Warehouse Robots – Collision-Free", 44, 0),
  cb("Multi-Robot Path Planning", 44, 400),
  cb("By", 32, 240),
  ...[["Tanmay Sangwan", "240669"], ["Tanmay Kandwal", "240670"], ["Prashast", "240586"]].flatMap(([n, r]) => [cb(n, 26, 100), cb(r, 26, 220)]),
  cb("Group 4 · Section CSE-VI", 26, 100, 60),
  cb("Submitted to: Dr. Saurabh Mishra", 26, 0),
  new Paragraph({ alignment: AlignmentType.CENTER, spacing: { before: 300, after: 500 },
    children: [new ImageRun({ type: "png", data: fs.readFileSync(LOGO), transformation: { width: 128, height: 112 },
      altText: { title: "BML Munjal University logo", description: "BML Munjal University logo", name: "logo" } })] }),
  cb("Department of Computer Science and Engineering", 28, 40),
  cb("School of Engineering and Technology", 28, 40),
  cb("BML Munjal University", 28, 40),
  cb("November 2026", 28, 0),
];

const tocParas = [new Paragraph({ pageBreakBefore: true, alignment: AlignmentType.CENTER, spacing: { after: 240 },
  children: [new TextRun({ text: "Table of Contents", font: FONT, bold: true, size: 32 })] })];
toc.forEach((e) => {
  const page = TOC_PAGES[e.text] ?? "0";
  const size = e.level === 1 ? 22 : e.level === 2 ? 21 : 19;
  tocParas.push(new Paragraph({
    spacing: { before: 0, after: 0, line: 264 },
    indent: { left: e.level === 1 ? 0 : e.level === 2 ? 280 : 700 },
    tabStops: [{ type: TabStopType.RIGHT, position: TEXT_W, leader: "dot" }],
    children: [new TextRun({ text: e.text, font: FONT, size, bold: e.level === 1 }),
      new TextRun({ text: `\t${page}`, font: FONT, size, bold: e.level === 1 })],
  }));
});
fs.writeFileSync(OUT + ".headings.json", JSON.stringify(toc));

const doc = new Document({
  creator: "Tanmay Sangwan, Tanmay Kandwal, Prashast",
  title: "Warehouse Robots – Collision-Free Multi-Robot Path Planning",
  styles: {
    default: { document: { run: { font: FONT, size: 24 } } },
    paragraphStyles: [
      { id: "Heading1", name: "Heading 1", basedOn: "Normal", next: "Normal", quickFormat: true,
        run: { font: FONT, size: 32, bold: true, color: "000000" },
        paragraph: { spacing: { before: 0, after: 240 }, keepNext: true, outlineLevel: 0 } },
      { id: "Heading2", name: "Heading 2", basedOn: "Normal", next: "Normal", quickFormat: true,
        run: { font: FONT, size: 28, bold: true, color: "000000" },
        paragraph: { spacing: { before: 240, after: 100 }, keepNext: true, outlineLevel: 1 } },
      { id: "Heading3", name: "Heading 3", basedOn: "Normal", next: "Normal", quickFormat: true,
        run: { font: FONT, size: 24, bold: true, color: "000000" },
        paragraph: { spacing: { before: 180, after: 80 }, keepNext: true, outlineLevel: 2 } },
    ],
  },
  numbering: { config: [
    { reference: "bullets", levels: [{ level: 0, format: LevelFormat.BULLET, text: "•", alignment: AlignmentType.LEFT,
      style: { paragraph: { indent: { left: 540, hanging: 300 } } } }] },
    { reference: "numbers", levels: [{ level: 0, format: LevelFormat.DECIMAL, text: "%1.", alignment: AlignmentType.LEFT,
      style: { paragraph: { indent: { left: 540, hanging: 340 } } } }] },
  ] },
  sections: [{
    properties: { titlePage: true, page: { size: { width: 11906, height: 16838 },
      margin: { top: 1440, bottom: 1440, left: 1440, right: 1440, header: 708, footer: 708 } } },
    footers: {
      first: new Footer({ children: [new Paragraph({ children: [] })] }),
      default: new Footer({ children: [new Paragraph({ alignment: AlignmentType.CENTER,
        children: [new TextRun({ children: [PageNumber.CURRENT], font: FONT, size: 22 })] })] }),
    },
    children: [...cover, ...tocParas, ...body],
  }],
});

Packer.toBuffer(doc).then((buf) => { fs.writeFileSync(OUT, buf); console.log("wrote", OUT); });
