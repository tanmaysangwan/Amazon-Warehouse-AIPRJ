/* Warehouse MAPF planners, ported line by line from warehouse/*.py so the
   website runs the same algorithms as the Python project.
   Cells are integers: id = y * width + x. */
(function (root) {
  "use strict";

  // ---------------------------------------------------------------- grid
  const DOCK_WIDTH = 3;

  function makeGrid(width, height, blocked) {
    return { width, height, blocked: new Set(blocked || []) };
  }

  function makeWarehouse(width = 25, height = 19) {
    const blocked = [];
    for (let y = 0; y < height; y++)
      for (let x = DOCK_WIDTH; x < width - DOCK_WIDTH - 1; x++)
        if ((x % 3 === 1 || x % 3 === 2) && y % 6 >= 1 && y % 6 <= 4) blocked.push(y * width + x);
    return makeGrid(width, height, blocked);
  }

  const xy = (g, c) => [c % g.width, Math.floor(c / g.width)];
  const id = (g, x, y) => y * g.width + x;
  const inBounds = (g, x, y) => x >= 0 && y >= 0 && x < g.width && y < g.height;
  const passable = (g, x, y) => inBounds(g, x, y) && !g.blocked.has(id(g, x, y));

  // same order as grid.py: up, down, left, right
  function neighbors(g, c) {
    const [x, y] = xy(g, c);
    const out = [];
    if (passable(g, x, y - 1)) out.push(c - g.width);
    if (passable(g, x, y + 1)) out.push(c + g.width);
    if (passable(g, x - 1, y)) out.push(c - 1);
    if (passable(g, x + 1, y)) out.push(c + 1);
    return out;
  }

  function freeCells(g) {
    const out = [];
    for (let c = 0; c < g.width * g.height; c++) if (!g.blocked.has(c)) out.push(c);
    return out;
  }

  // seeded random scenarios (own generator; the Python seeds give other layouts)
  function rng(seed) {
    let a = (seed >>> 0) + 0x9e3779b9;
    return function () {
      a |= 0; a = (a + 0x6d2b79f5) | 0;
      let t = Math.imul(a ^ (a >>> 15), 1 | a);
      t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
      return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
    };
  }
  function sample(list, k, rand) {
    const a = list.slice();
    for (let i = 0; i < k; i++) {
      const j = i + Math.floor(rand() * (a.length - i));
      [a[i], a[j]] = [a[j], a[i]];
    }
    return a.slice(0, k);
  }
  function makeScenario(g, n, seed) {
    const rand = rng(seed);
    const free = freeCells(g);
    const starts = sample(free, n, rand);
    const taken = new Set(starts);
    const goals = sample(free.filter((c) => !taken.has(c)), n, rand);
    return { starts, goals, seed };
  }

  // ---------------------------------------------------------------- heap
  // binary min-heap on arrays compared element by element (like Python tuples)
  function less(a, b) {
    for (let i = 0; i < a.length; i++) if (a[i] !== b[i]) return a[i] < b[i];
    return false;
  }
  class Heap {
    constructor() { this.a = []; }
    get size() { return this.a.length; }
    push(v) {
      const a = this.a; a.push(v);
      let i = a.length - 1;
      while (i > 0) {
        const p = (i - 1) >> 1;
        if (!less(a[i], a[p])) break;
        [a[i], a[p]] = [a[p], a[i]]; i = p;
      }
    }
    pop() {
      const a = this.a, top = a[0], last = a.pop();
      if (a.length) {
        a[0] = last;
        let i = 0;
        for (;;) {
          const l = 2 * i + 1, r = l + 1;
          let m = i;
          if (l < a.length && less(a[l], a[m])) m = l;
          if (r < a.length && less(a[r], a[m])) m = r;
          if (m === i) break;
          [a[i], a[m]] = [a[m], a[i]]; i = m;
        }
      }
      return top;
    }
  }

  // ---------------------------------------------------------------- A* (astar.py)
  function manhattan(g, a, b) {
    const [ax, ay] = xy(g, a), [bx, by] = xy(g, b);
    return Math.abs(ax - bx) + Math.abs(ay - by);
  }

  function astar(g, start, goal, trace) {
    let counter = 0;
    const open = new Heap();
    open.push([manhattan(g, start, goal), 0, counter++, start]);
    const gCost = new Map([[start, 0]]);
    const parent = new Map([[start, -1]]);
    const closed = new Set();
    let expanded = 0;
    while (open.size) {
      const [, gc, , cell] = open.pop();
      if (closed.has(cell)) continue;
      closed.add(cell);
      expanded++;
      if (trace) trace.push(cell);
      if (cell === goal) {
        const path = [];
        for (let n = cell; n !== -1; n = parent.get(n)) path.push(n);
        return { path: path.reverse(), expanded };
      }
      for (const nxt of neighbors(g, cell)) {
        const ng = gc + 1;
        if (ng < (gCost.has(nxt) ? gCost.get(nxt) : Infinity)) {
          gCost.set(nxt, ng);
          parent.set(nxt, cell);
          open.push([ng + manhattan(g, nxt, goal), ng, counter++, nxt]);
        }
      }
    }
    return { path: null, expanded };
  }

  // ---------------------------------------------------------------- coop_astar.py
  const TK = 8192; // time multiplier for numeric keys
  class ReservationTable {
    constructor(nCells) {
      this.n = nCells;
      this.vertex = new Set();
      this.edge = new Set();
      this.parked = new Map();
      this.lastVisit = new Map();
    }
    reserve(path) {
      path.forEach((c, t) => {
        this.vertex.add(c * TK + t);
        this.lastVisit.set(c, Math.max(this.lastVisit.has(c) ? this.lastVisit.get(c) : -1, t));
      });
      for (let t = 0; t + 1 < path.length; t++)
        if (path[t] !== path[t + 1]) this.edge.add((path[t] * this.n + path[t + 1]) * TK + t);
      this.parked.set(path[path.length - 1], path.length - 1);
    }
    occupied(c, t) {
      if (this.vertex.has(c * TK + t)) return true;
      return this.parked.has(c) && t >= this.parked.get(c);
    }
    moveAllowed(a, b, t) {
      if (this.occupied(b, t + 1)) return false;
      return !this.edge.has((b * this.n + a) * TK + t);
    }
    freeForeverFrom(c) {
      return (this.lastVisit.has(c) ? this.lastVisit.get(c) : -1) + 1;
    }
  }

  function bfsDistances(g, goal) {
    const dist = new Map([[goal, 0]]);
    const q = [goal];
    for (let i = 0; i < q.length; i++) {
      const c = q[i];
      for (const n of neighbors(g, c)) if (!dist.has(n)) { dist.set(n, dist.get(c) + 1); q.push(n); }
    }
    return dist;
  }

  function spaceTimeAstar(g, start, goal, table, dist, maxTime, trace, quickFail) {
    if (trace) { trace.expanded = trace.expanded || []; trace.rejected = trace.rejected || []; }
    if (!dist.has(start)) return { path: null, expanded: 0 };
    if (quickFail) {
      if (table.parked.has(goal)) return { path: null, expanded: 0 };
      const walls = [];
      table.parked.forEach((since, c) => { if (since <= 1) walls.push(c); });
      if (walls.length) {
        const walled = makeGrid(g.width, g.height, [...g.blocked, ...walls]);
        if (!bfsDistances(walled, goal).has(start)) return { path: null, expanded: 0 };
      }
    }
    let counter = 0;
    const h0 = dist.get(start);
    const open = new Heap();
    open.push([h0, h0, counter++, start, 0]);
    const parent = new Map([[start * TK, -1]]);
    const closed = new Set();
    const canPark = table.freeForeverFrom(goal);
    let expanded = 0;
    while (open.size) {
      const [, , , cell, t] = open.pop();
      const key = cell * TK + t;
      if (closed.has(key)) continue;
      closed.add(key);
      expanded++;
      if (trace) trace.expanded.push([cell, t]);
      if (cell === goal && t >= canPark) {
        const path = [];
        for (let s = key; s !== -1; s = parent.get(s)) path.push(Math.floor(s / TK));
        return { path: path.reverse(), expanded };
      }
      if (t >= maxTime) continue;
      for (const nxt of [cell, ...neighbors(g, cell)]) {
        const sk = nxt * TK + t + 1;
        if (parent.has(sk)) continue;
        if (!table.moveAllowed(cell, nxt, t)) {
          if (trace) trace.rejected.push([expanded - 1, nxt, t + 1]);
          continue;
        }
        parent.set(sk, key);
        const h = dist.get(nxt);
        open.push([t + 1 + h, h, counter++, nxt, t + 1]);
      }
    }
    return { path: null, expanded };
  }

  // ---------------------------------------------------------------- conflicts.py
  function findConflicts(paths) {
    const horizon = Math.max(...paths.map((p) => p.length));
    const pos = (p, t) => p[Math.min(t, p.length - 1)];
    const found = [];
    for (let t = 0; t < horizon; t++)
      for (let i = 0; i < paths.length; i++)
        for (let j = i + 1; j < paths.length; j++) {
          const a = pos(paths[i], t), b = pos(paths[j], t);
          if (a === b) found.push({ kind: "vertex", agents: [i, j], time: t, cells: [a] });
          const a2 = pos(paths[i], t + 1), b2 = pos(paths[j], t + 1);
          if (a !== b && a === b2 && b === a2) found.push({ kind: "swap", agents: [i, j], time: t, cells: [a, b] });
        }
    return found;
  }

  // ---------------------------------------------------------------- planners.py
  const now = () => (typeof performance !== "undefined" ? performance.now() : Date.now());

  function planNaive(g, sc) {
    const t0 = now();
    const paths = [], failed = [];
    let expanded = 0;
    sc.starts.forEach((s, i) => {
      const r = astar(g, s, sc.goals[i]);
      expanded += r.expanded;
      if (!r.path) failed.push(i);
      paths.push(r.path || [s]);
    });
    return { name: "Naive A*", paths, goals: sc.goals, expanded, runtimeMs: now() - t0, failed,
      retries: 0, order: [], conflicts: findConflicts(paths) };
  }

  function planCooperative(g, sc, opts = {}) {
    const order = opts.order || "longest_first";
    const maxRetries = opts.maxRetries ?? 10;
    const quickFail = !!opts.quickFail;
    const t0 = now();
    const n = sc.starts.length;
    const dists = sc.goals.map((goal) => bfsDistances(g, goal));
    const hTables = opts.heuristic === "manhattan"
      ? dists.map((d, i) => { const m = new Map(); d.forEach((_, c) => m.set(c, manhattan(g, c, sc.goals[i]))); return m; })
      : dists;
    const maxTime = 3 * (g.width + g.height) + 2 * n;
    const unsolved = new Set();
    for (let i = 0; i < n; i++) if (!dists[i].has(sc.starts[i])) unsolved.add(i);

    let priority = [...Array(n).keys()];
    if (order !== "index") {
      const trip = (i) => dists[i].get(sc.starts[i]) || 0;
      priority.sort((a, b) => (order === "longest_first" ? trip(b) - trip(a) : trip(a) - trip(b)));
    }
    let expanded = 0, retries = 0, paths;
    for (;;) {
      const table = new ReservationTable(g.width * g.height);
      paths = new Array(n).fill(null);
      [...unsolved].sort((a, b) => a - b).forEach((r) => { paths[r] = [sc.starts[r]]; table.reserve(paths[r]); });
      let newlyFailed = null;
      for (const r of priority) {
        if (unsolved.has(r)) continue;
        const res = spaceTimeAstar(g, sc.starts[r], sc.goals[r], table, hTables[r], maxTime, null, quickFail);
        expanded += res.expanded;
        if (!res.path) { newlyFailed = r; break; }
        table.reserve(res.path);
        paths[r] = res.path;
      }
      if (newlyFailed === null) break;
      if (retries < maxRetries) {
        priority = [newlyFailed, ...priority.filter((r) => r !== newlyFailed)];
        retries++;
      } else unsolved.add(newlyFailed);
    }
    return { name: "Cooperative A*", paths, goals: sc.goals, expanded, runtimeMs: now() - t0,
      failed: [...unsolved].sort((a, b) => a - b), retries,
      order: priority.filter((r) => !unsolved.has(r)), conflicts: findConflicts(paths) };
  }

  // re-run the search that planned robot `rid` and record it (A* view)
  function traceCooperative(g, sc, result, rid, opts = {}) {
    const n = sc.starts.length;
    const table = new ReservationTable(g.width * g.height);
    result.failed.forEach((r) => table.reserve([sc.starts[r]]));
    for (const r of result.order) {
      if (r === rid) break;
      table.reserve(result.paths[r]);
    }
    const trace = {};
    const maxTime = 3 * (g.width + g.height) + 2 * n;
    const res = spaceTimeAstar(g, sc.starts[rid], sc.goals[rid], table, bfsDistances(g, sc.goals[rid]), maxTime, trace, !!opts.quickFail);
    return { trace, path: res.path };
  }

  const api = { DOCK_WIDTH, makeGrid, makeWarehouse, makeScenario, freeCells, neighbors, xy, id, rng,
    astar, manhattan, bfsDistances, ReservationTable, spaceTimeAstar, findConflicts,
    planNaive, planCooperative, traceCooperative };
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  else root.MAPF = api;
})(typeof window !== "undefined" ? window : globalThis);
