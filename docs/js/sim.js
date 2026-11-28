/* Live simulation (port of warehouse/live.py, crates and goals only) and the
   warehouse renderer shared by the hero, the corridor explainer and the demo. */
(function () {
  "use strict";
  const M = window.MAPF;

  // ---------------------------------------------------------------- palette (same as visualizer.py)
  const C = {
    floor: "#2e2f31", seam: "#27282a", dock: "#35332f", stripe: "#1e1e1e", amber: "#f5a623",
    deck: "#505256", steel: "#3e4044", beam: "#d66a20", pallet: "#806444", chassis: "#1a1a1c",
    red: "#ef4444", green: "#5cc478", ink: "#ecebe8", crate: "#be9260", crateEdge: "#7a5834",
  };
  const BOX = ["#be9462", "#ac8254", "#cea674", "#a07a50", "#c4c4be"];
  const ROBOT = ["#ffb300", "#26c6da", "#66bb6a", "#ef5350", "#ab47bc", "#ff8a65", "#42a5f5", "#ec407a",
    "#9ccc65", "#4db6ac", "#ffd54f", "#9575cd"];
  const robotColor = (rid) => ROBOT[(rid - 1) % ROBOT.length];

  // deterministic per-cell noise so racks and floor look the same every frame
  function hash(n) { n = (n ^ 61) ^ (n >>> 16); n = n + (n << 3); n ^= n >>> 4; n = Math.imul(n, 0x27d4eb2d); n ^= n >>> 15; return (n >>> 0) / 4294967296; }

  // ---------------------------------------------------------------- static layer
  function drawFloor(ctx, grid, cs, opts = {}) {
    const W = grid.width * cs, H = grid.height * cs;
    ctx.fillStyle = C.floor; ctx.fillRect(0, 0, W, H);
    // concrete speckle
    for (let i = 0; i < grid.width * grid.height * 3; i++) {
      const r = hash(i * 7 + 3), r2 = hash(i * 13 + 11);
      ctx.fillStyle = r > 0.5 ? "rgba(255,255,255,0.025)" : "rgba(0,0,0,0.08)";
      ctx.fillRect(r * W, r2 * H, 1.5, 1.5);
    }
    // slab seams every 4 cells
    ctx.strokeStyle = C.seam; ctx.lineWidth = 1;
    for (let x = 0; x <= grid.width; x += 4) { ctx.beginPath(); ctx.moveTo(x * cs + 0.5, 0); ctx.lineTo(x * cs + 0.5, H); ctx.stroke(); }
    for (let y = 0; y <= grid.height; y += 4) { ctx.beginPath(); ctx.moveTo(0, y * cs + 0.5); ctx.lineTo(W, y * cs + 0.5); ctx.stroke(); }
    if (opts.docks) {
      const d = M.DOCK_WIDTH * cs;
      ctx.fillStyle = C.dock; ctx.fillRect(0, 0, d, H); ctx.fillRect(W - d, 0, d, H);
      for (const x0 of [d - 5, W - d]) hazard(ctx, x0, 0, 5, H);
      ctx.save();
      ctx.fillStyle = "rgba(245,166,35,0.55)";
      ctx.font = `600 ${Math.max(8, cs * 0.36)}px "JetBrains Mono", monospace`;
      ctx.textAlign = "center"; ctx.textBaseline = "middle";
      [["LOADING DOCK", d / 2], ["PACKING DOCK", W - d / 2]].forEach(([t, x]) => {
        ctx.save(); ctx.translate(x, H / 2); ctx.rotate(-Math.PI / 2);
        ctx.fillText(t.split("").join(" "), 0, 0); ctx.restore();
      });
      ctx.restore();
    }
    // racks
    grid.blocked.forEach((c) => {
      const [x, y] = M.xy(grid, c);
      rack(ctx, x * cs, y * cs, cs, c, !grid.blocked.has(c - grid.width), !grid.blocked.has(c + grid.width));
    });
  }
  function hazard(ctx, x, y, w, h) {
    ctx.save(); ctx.beginPath(); ctx.rect(x, y, w, h); ctx.clip();
    ctx.fillStyle = C.amber; ctx.fillRect(x, y, w, h);
    ctx.strokeStyle = C.stripe; ctx.lineWidth = 4;
    for (let k = -w; k < h + w; k += 12) { ctx.beginPath(); ctx.moveTo(x, y + k); ctx.lineTo(x + w, y + k + w); ctx.stroke(); }
    ctx.restore();
  }
  function rack(ctx, x, y, cs, c, top, bottom) {
    const p = Math.max(1, cs * 0.06);
    ctx.fillStyle = C.steel; ctx.fillRect(x, y, cs, cs);
    ctx.fillStyle = C.deck; ctx.fillRect(x + p, y + p, cs - 2 * p, cs - 2 * p);
    // pallet with boxes
    ctx.fillStyle = C.pallet; ctx.fillRect(x + 2 * p, y + 2 * p, cs - 4 * p, cs - 4 * p);
    const n = 1 + Math.floor(hash(c * 31) * 3);
    for (let i = 0; i < n; i++) {
      const bw = (cs - 6 * p) * (0.35 + hash(c * 7 + i) * 0.3), bh = (cs - 6 * p) * (0.35 + hash(c * 11 + i) * 0.3);
      const bx = x + 3 * p + hash(c * 17 + i) * (cs - 6 * p - bw), by = y + 3 * p + hash(c * 19 + i) * (cs - 6 * p - bh);
      ctx.fillStyle = BOX[Math.floor(hash(c * 23 + i) * BOX.length)];
      ctx.fillRect(bx, by, bw, bh);
      ctx.fillStyle = "rgba(0,0,0,0.18)"; ctx.fillRect(bx, by + bh - p, bw, p);
    }
    ctx.fillStyle = C.beam;
    if (top) ctx.fillRect(x, y, cs, Math.max(2, p * 1.4));
    if (bottom) ctx.fillRect(x, y + cs - Math.max(2, p * 1.4), cs, Math.max(2, p * 1.4));
    ctx.fillRect(x, y, Math.max(1.5, p), cs); ctx.fillRect(x + cs - Math.max(1.5, p), y, Math.max(1.5, p), cs);
  }
  function crate(ctx, x, y, cs) {
    const p = cs * 0.12;
    ctx.fillStyle = C.crateEdge; ctx.fillRect(x + p, y + p, cs - 2 * p, cs - 2 * p);
    ctx.fillStyle = C.crate; ctx.fillRect(x + p * 1.6, y + p * 1.6, cs - 3.2 * p, cs - 3.2 * p);
    ctx.strokeStyle = C.crateEdge; ctx.lineWidth = Math.max(1, cs * 0.06);
    ctx.beginPath(); ctx.moveTo(x + p * 1.6, y + p * 1.6); ctx.lineTo(x + cs - p * 1.6, y + cs - p * 1.6);
    ctx.moveTo(x + cs - p * 1.6, y + p * 1.6); ctx.lineTo(x + p * 1.6, y + cs - p * 1.6); ctx.stroke();
  }
  function roundRect(ctx, x, y, w, h, r) {
    ctx.beginPath(); ctx.moveTo(x + r, y); ctx.arcTo(x + w, y, x + w, y + h, r); ctx.arcTo(x + w, y + h, x, y + h, r);
    ctx.arcTo(x, y + h, x, y, r); ctx.arcTo(x, y, x + w, y, r); ctx.closePath();
  }
  function drawRobot(ctx, cx, cy, cs, color, label, heading, opts = {}) {
    const s = cs * 0.78, r = s * 0.22;
    ctx.save();
    if (opts.ring) { ctx.strokeStyle = opts.ring; ctx.lineWidth = Math.max(2, cs * 0.09); ctx.beginPath(); ctx.arc(cx, cy, cs * 0.62, 0, Math.PI * 2); ctx.stroke(); }
    ctx.fillStyle = "rgba(0,0,0,0.35)"; roundRect(ctx, cx - s / 2 + 1.5, cy - s / 2 + 2.5, s, s, r); ctx.fill();
    ctx.fillStyle = C.chassis; roundRect(ctx, cx - s / 2, cy - s / 2, s, s, r); ctx.fill();
    const l = s * 0.74;
    ctx.fillStyle = color; roundRect(ctx, cx - l / 2, cy - l / 2, l, l, r * 0.7); ctx.fill();
    if (heading) { // front light
      ctx.fillStyle = "#fff8e0";
      const [hx, hy] = heading, lw = s * 0.36, lt = Math.max(1.5, s * 0.08);
      if (hx) ctx.fillRect(cx + hx * (s / 2 - lt) - lt / 2, cy - lw / 2, lt, lw);
      else ctx.fillRect(cx - lw / 2, cy + hy * (s / 2 - lt) - lt / 2, lw, lt);
    }
    if (label !== undefined && cs >= 14) {
      ctx.fillStyle = "#141414";
      ctx.font = `700 ${Math.round(cs * 0.4)}px Inter, system-ui, sans-serif`;
      ctx.textAlign = "center"; ctx.textBaseline = "middle"; ctx.fillText(label, cx, cy + 0.5);
    }
    if (opts.badge) {
      ctx.fillStyle = C.red; ctx.beginPath(); ctx.arc(cx + s / 2, cy - s / 2, cs * 0.22, 0, Math.PI * 2); ctx.fill();
      ctx.fillStyle = "#fff"; ctx.font = `800 ${Math.round(cs * 0.3)}px Inter, sans-serif`; ctx.fillText("!", cx + s / 2, cy - s / 2 + 0.5);
    }
    if (opts.done) {
      ctx.fillStyle = C.green; ctx.beginPath(); ctx.arc(cx + s / 2, cy - s / 2, cs * 0.17, 0, Math.PI * 2); ctx.fill();
    }
    ctx.restore();
  }

  // ---------------------------------------------------------------- LiveSim (live.py)
  const LIVE_RETRIES = 3;
  class LiveSim {
    constructor(grid, sc, planner = "Cooperative A*") {
      this.base = grid;
      this.planner = planner;
      this.obstacles = new Map();
      this.robots = sc.starts.map((s, i) => ({ id: i + 1, goal: sc.goals[i], path: [s], failed: false }));
      this.conflicts = [];
      this.events = [];
      this.order = [];
      this.replans = 0;
      this.lastMs = 0;
      this.changed = new Map(); // rid -> step it was re-routed (amber ring)
      const rep = this._replan(0);
      this.log(0, `${planner}: planned ${this.robots.length} robots in ${rep.ms.toFixed(1)} ms`, "replan");
    }
    get grid() { return M.makeGrid(this.base.width, this.base.height, [...this.base.blocked, ...this.obstacles.keys()]); }
    pos(r, t) { return r.path[Math.min(Math.max(0, t), r.path.length - 1)]; }
    endTime(r) { return r.path.length - 1; }
    get totalTime() { return Math.max(0, ...this.robots.map((r) => this.endTime(r))); }
    get sumOfCosts() { return this.robots.reduce((a, r) => a + r.path.length - 1, 0); }
    arrived(r, t) { return r.path[r.path.length - 1] === r.goal && t >= this.endTime(r); }
    robotAt(cell, t) { const s = Math.round(t); return this.robots.find((r) => this.pos(r, s) === cell); }
    collisionsUntil(t) { return this.conflicts.filter((c) => c.at <= t + 1e-9).length; }
    static commit(t) { return Math.max(0, Math.ceil(t - 1e-6)); }
    log(t, text, kind = "info") { this.events.push({ t, text, kind }); if (this.events.length > 40) this.events.shift(); }
    visibleObstacles(t) { return [...this.obstacles].filter(([, k]) => k <= Math.ceil(t - 1e-6)).map(([c]) => c); }
    cellName(c) { const [x, y] = M.xy(this.base, c); return `(${x},${y})`; }

    setPlanner(name, t) {
      this.planner = name;
      this._apply(LiveSim.commit(t), `Switched to ${name}`);
    }
    toggleCrate(cell, t) {
      const k = LiveSim.commit(t);
      if (this.base.blocked.has(cell)) return this._refuse(k, "Crates go on the floor, not on shelves");
      if (this.obstacles.has(cell)) { this.obstacles.delete(cell); return this._apply(k, `Crate removed at ${this.cellName(cell)}`); }
      const owner = this.robots.find((r) => r.goal === cell);
      if (owner) return this._refuse(k, `Can't block ${this.cellName(cell)}: it is Robot ${owner.id}'s goal`);
      const on = this.robots.find((r) => this.pos(r, Math.floor(t)) === cell) || this.robots.find((r) => this.pos(r, k) === cell);
      if (on) return this._refuse(k, `Can't drop a crate on Robot ${on.id}`);
      this.obstacles.set(cell, k);
      return this._apply(k, `Crate dropped at ${this.cellName(cell)}`);
    }
    setGoal(rid, cell, t) {
      const k = LiveSim.commit(t);
      const r = this.robots.find((o) => o.id === rid);
      if (!r) return [false, ""];
      if (this.grid.blocked.has(cell)) return this._refuse(k, `${this.cellName(cell)} is blocked, pick a floor cell`);
      if (r.goal === cell) return this._refuse(k, `Robot ${rid} is already going to ${this.cellName(cell)}`);
      const o = this.robots.find((x) => x.goal === cell);
      if (o) return this._refuse(k, `${this.cellName(cell)} is already Robot ${o.id}'s goal`);
      r.goal = cell;
      return this._apply(k, `Robot ${rid} sent to ${this.cellName(cell)}`);
    }
    _refuse(k, text) { this.log(k, text, "warn"); return [false, text]; }
    _apply(k, text) {
      const rep = this._replan(k);
      const n = rep.changed.length;
      const detail = n ? ` → ${n} re-routed (${rep.changed.slice(0, 4).map(([id, d]) => (d ? `R${id} ${d > 0 ? "+" : ""}${d}` : `R${id}`)).join(", ")}${n > 4 ? ` +${n - 4} more` : ""})` : " → no route changed";
      this.log(k, `${text}${detail}, ${rep.ms.toFixed(1)} ms`, "replan");
      rep.failed.forEach((rid) => this.log(k, `Robot ${rid} has no collision-free route`, "error"));
      return [true, text];
    }
    _rebase(k) {
      for (const [cell, placed] of [...this.obstacles]) {
        if (placed > k) {
          if (this.robots.some((r) => this.pos(r, k) === cell)) { this.obstacles.delete(cell); this.log(k, `Crate at ${this.cellName(cell)} dropped: a robot is there at step ${k}`, "warn"); }
          else this.obstacles.set(cell, k);
        }
      }
      this.conflicts = this.conflicts.filter((c) => c.time < k);
    }
    _replan(k) {
      this._rebase(k);
      const trim = (p) => { let e = p.length; while (e > 1 && p[e - 1] === p[e - 2]) e--; return p.slice(0, e).join(","); };
      const oldEnd = new Map(this.robots.map((r) => [r.id, this.endTime(r)]));
      const oldFuture = new Map(this.robots.map((r) => {
        const f = []; for (let s = k; s <= this.endTime(r); s++) f.push(this.pos(r, s)); return [r.id, f];
      }));
      const sc = { starts: this.robots.map((r) => this.pos(r, k)), goals: this.robots.map((r) => r.goal) };
      const grid = this.grid;
      const res = this.planner === "Cooperative A*"
        ? M.planCooperative(grid, sc, { maxRetries: LIVE_RETRIES, quickFail: true })
        : M.planNaive(grid, sc);
      const changed = [];
      this.robots.forEach((r, i) => {
        const prefix = []; for (let s = 0; s < k; s++) prefix.push(this.pos(r, s));
        const fresh = this.replans === 0;
        if (!fresh && trim(oldFuture.get(r.id)) !== trim(res.paths[i])) {
          r.path = prefix.concat(res.paths[i]);
          changed.push([r.id, this.endTime(r) - oldEnd.get(r.id)]);
          this.changed.set(r.id, k);
        } else r.path = prefix.concat(res.paths[i]);
        r.failed = res.failed.includes(i);
      });
      const ids = this.robots.map((r) => r.id);
      this.conflicts.push(...res.conflicts.map((c) => ({ ...c, agents: c.agents.map((a) => ids[a]), time: c.time + k,
        at: c.time + k + (c.kind === "swap" ? 0.5 : 0) })));
      this.order = res.order.map((i) => ids[i]);
      this.lastPlan = { k, sc, res, grid };
      this.replans++;
      this.lastMs = res.runtimeMs;
      return { changed, failed: res.failed.map((i) => ids[i]), ms: res.runtimeMs };
    }

    trace(rid) {
      const lp = this.lastPlan;
      if (!lp || this.planner !== "Cooperative A*") return null;
      const i = this.robots.findIndex((r) => r.id === rid);
      if (i < 0 || lp.res.failed.includes(i)) return null;
      const { trace, path } = M.traceCooperative(lp.grid, lp.sc, lp.res, i, { quickFail: true });
      return { k: lp.k, trace, path };
    }

    explain(rid, t) {
      const r = this.robots.find((o) => o.id === rid);
      if (!r) return [];
      const step = Math.floor(t), here = this.pos(r, step);
      const out = [];
      const coop = this.planner === "Cooperative A*";
      if (coop && this.order.includes(rid)) {
        const p = this.order.indexOf(rid) + 1;
        out.push(`Priority ${p} of ${this.order.length}: robots planned before it own their cells first.`);
      } else if (!coop) out.push("Naive A*: plans alone and ignores every other robot.");
      const dist = M.bfsDistances(this.grid, r.goal);
      if (r.failed) out.push("No collision-free route: it stays put and the others drive around it.");
      else if (this.arrived(r, t)) out.push(`Arrived at its goal ${this.cellName(r.goal)} at step ${this.endTime(r)}.`);
      else if (here === r.goal) out.push(`On its goal, but a robot planned earlier needs this cell later, so it steps aside and settles at step ${this.endTime(r)}.`);
      else {
        const left = this.endTime(r) - step, best = dist.get(here);
        out.push(`${left} steps to goal ${this.cellName(r.goal)}` + (best !== undefined ? ` (shortest possible ${best}, +${left - best} for waiting or detours).` : "."));
        if (this.pos(r, step + 1) === here) out.push(this._whyWaiting(r, step, dist));
      }
      const hits = this.conflicts.filter((c) => c.agents.includes(rid) && c.at <= t).length;
      if (hits) out.push(`Collisions so far: ${hits}.`);
      return out;
    }
    _whyWaiting(r, step, dist) {
      const here = this.pos(r, step);
      if (!dist.has(here)) return "Waiting: its goal cannot be reached from here.";
      const wanted = M.neighbors(this.grid, here).filter((c) => dist.get(c) === dist.get(here) - 1);
      for (const cell of wanted)
        for (const o of this.robots) {
          if (o.id === r.id) continue;
          if (this.pos(o, step + 1) === cell) return `Waiting: Robot ${o.id} has ${this.cellName(cell)} reserved at step ${step + 1}.`;
          if (this.pos(o, step) === cell && this.pos(o, step + 1) === here) return `Waiting: Robot ${o.id} is coming head-on through ${this.cellName(cell)}.`;
        }
      return "Waiting: its shortest route is reserved further ahead, so it waits here instead.";
    }
  }

  // ---------------------------------------------------------------- scene renderer
  function interp(grid, path, t) {
    const i = Math.floor(t), f = t - i;
    const a = path[Math.min(i, path.length - 1)], b = path[Math.min(i + 1, path.length - 1)];
    const [ax, ay] = M.xy(grid, a), [bx, by] = M.xy(grid, b);
    const e = f < 0.5 ? 2 * f * f : 1 - Math.pow(-2 * f + 2, 2) / 2; // ease in-out
    return { x: ax + (bx - ax) * e, y: ay + (by - ay) * e, heading: a !== b ? [Math.sign(bx - ax), Math.sign(by - ay)] : null };
  }

  function drawScene(ctx, sim, t, cs, o = {}) {
    const grid = sim.base;
    if (!o.staticCanvas) { drawFloor(ctx, grid, cs, { docks: o.docks }); }
    else ctx.drawImage(o.staticCanvas, 0, 0, grid.width * cs, grid.height * cs);
    sim.visibleObstacles(t).forEach((c) => { const [x, y] = M.xy(grid, c); crate(ctx, x * cs, y * cs, cs); });
    const step = Math.floor(t);
    // routes
    if (o.routes !== false) {
      sim.robots.forEach((r) => {
        if (sim.arrived(r, t)) return;
        ctx.strokeStyle = robotColor(r.id); ctx.globalAlpha = o.selected === r.id ? 0.95 : 0.42;
        ctx.lineWidth = o.selected === r.id ? Math.max(2, cs * 0.12) : Math.max(1, cs * 0.06);
        ctx.beginPath();
        const p0 = interp(grid, r.path, t);
        ctx.moveTo((p0.x + 0.5) * cs, (p0.y + 0.5) * cs);
        for (let s = step + 1; s < r.path.length; s++) { const [x, y] = M.xy(grid, r.path[s]); ctx.lineTo((x + 0.5) * cs, (y + 0.5) * cs); }
        ctx.stroke(); ctx.globalAlpha = 1;
        const [gx, gy] = M.xy(grid, r.goal);
        ctx.strokeStyle = robotColor(r.id); ctx.lineWidth = Math.max(1.2, cs * 0.07);
        ctx.beginPath(); ctx.arc((gx + 0.5) * cs, (gy + 0.5) * cs, cs * 0.28, 0, Math.PI * 2); ctx.stroke();
        ctx.fillStyle = robotColor(r.id); ctx.beginPath(); ctx.arc((gx + 0.5) * cs, (gy + 0.5) * cs, cs * 0.08, 0, Math.PI * 2); ctx.fill();
      });
    }
    // collision halos
    const live = sim.conflicts.filter((c) => t >= c.at - 0.05 && t <= c.at + 0.9);
    live.forEach((c) => {
      const cells = c.kind === "swap" ? c.cells : [c.cells[0]];
      cells.forEach((cell) => {
        const [x, y] = M.xy(grid, cell);
        ctx.fillStyle = "rgba(239,68,68,0.28)"; ctx.beginPath(); ctx.arc((x + 0.5) * cs, (y + 0.5) * cs, cs * 0.9, 0, Math.PI * 2); ctx.fill();
      });
    });
    const hit = new Set(live.flatMap((c) => c.agents));
    // A* view overlay sits under the robots
    if (o.overlay) o.overlay(ctx);
    sim.robots.forEach((r) => {
      const p = interp(grid, r.path, t);
      const ring = o.selected === r.id ? "#ffffff" : (sim.changed.has(r.id) && t - sim.changed.get(r.id) < 3 && t >= sim.changed.get(r.id) - 0.2 ? C.amber : null);
      drawRobot(ctx, (p.x + 0.5) * cs, (p.y + 0.5) * cs, cs, robotColor(r.id), r.id, p.heading,
        { ring, badge: hit.has(r.id), done: sim.arrived(r, t) && !r.failed });
      if (r.failed) {
        ctx.strokeStyle = C.red; ctx.lineWidth = 2;
        const cx = (p.x + 0.5) * cs, cy = (p.y + 0.5) * cs, d = cs * 0.2;
        ctx.beginPath(); ctx.moveTo(cx - d, cy - d); ctx.lineTo(cx + d, cy + d); ctx.moveTo(cx + d, cy - d); ctx.lineTo(cx - d, cy + d); ctx.stroke();
      }
    });
  }

  function staticLayer(grid, cs, docks) {
    const c = document.createElement("canvas");
    const dpr = window.devicePixelRatio || 1;
    c.width = grid.width * cs * dpr; c.height = grid.height * cs * dpr;
    const ctx = c.getContext("2d"); ctx.scale(dpr, dpr);
    drawFloor(ctx, grid, cs, { docks });
    return c;
  }

  window.WSIM = { C, ROBOT, robotColor, LiveSim, drawFloor, drawRobot, drawScene, staticLayer, crate, interp, hazard };
})();
