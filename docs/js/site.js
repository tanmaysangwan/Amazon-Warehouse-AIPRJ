/* Page behaviour: hero, explainers, live demo, charts, presenter mode. */
(function () {
  "use strict";
  const M = window.MAPF, W = window.WSIM;
  const $ = (s, r = document) => r.querySelector(s);
  const $$ = (s, r = document) => [...r.querySelectorAll(s)];
  const DPR = () => Math.min(2, window.devicePixelRatio || 1);
  const reduced = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  function sizeCanvas(cv, w, h) {
    const d = DPR();
    cv.width = Math.round(w * d); cv.height = Math.round(h * d);
    cv.style.width = w + "px"; cv.style.height = h + "px";
    const ctx = cv.getContext("2d"); ctx.setTransform(d, 0, 0, d, 0, 0);
    return ctx;
  }
  // run fn only while el is on screen
  function whenVisible(el, cb) {
    const io = new IntersectionObserver((es) => es.forEach((e) => cb(e.isIntersecting)), { threshold: 0.05 });
    io.observe(el);
  }
  function seg(el, cb) {
    el.addEventListener("click", (e) => {
      const b = e.target.closest("button"); if (!b) return;
      $$("button", el).forEach((x) => x.classList.toggle("on", x === b));
      cb(b.dataset);
    });
  }
  const setSeg = (el, attr, v) => $$("button", el).forEach((b) => b.classList.toggle("on", b.dataset[attr] === v));

  // ================================================================ reveal, marquee, lightbox
  const io = new IntersectionObserver((es) => es.forEach((e) => { if (e.isIntersecting) { e.target.classList.add("in"); io.unobserve(e.target); } }), { threshold: 0.12 });
  $$(".reveal").forEach((el) => io.observe(el));

  const words = ["Multi-agent path finding", "Space-time A*", "Reservation table", "Zero collisions", "PEAS", "Admissible heuristics", "Constraint satisfaction", "Live replanning", "331 free cells", "Cooperative A*"];
  $("#marquee").innerHTML = [...words, ...words].map((w) => `<span>${w}</span><i>◆</i>`).join("");

  const lb = $("#lightbox");
  $$(".shot img").forEach((img) => img.addEventListener("click", () => { $("img", lb).src = img.src; lb.classList.add("show"); }));
  lb.addEventListener("click", () => lb.classList.remove("show"));

  // ================================================================ hero
  (function hero() {
    const cv = $("#hero-canvas"), grid = M.makeWarehouse();
    let ctx, cs, ox, oy, layer, sim, t = 0, seed = 7, on = true, last = 0;
    const N = 24;
    function fresh() { sim = new W.LiveSim(grid, M.makeScenario(grid, N, seed++), "Cooperative A*"); t = 0; }
    function resize() {
      const r = cv.parentElement.getBoundingClientRect();
      ctx = sizeCanvas(cv, r.width, r.height);
      cv.style.width = "100%"; cv.style.height = "100%";
      cs = Math.max(r.width / grid.width, r.height / grid.height);
      ox = r.width - grid.width * cs; oy = (r.height - grid.height * cs) / 2;
      layer = W.staticLayer(grid, cs, true);
    }
    function frame(ts) {
      const dt = Math.min(0.1, (ts - last) / 1000 || 0); last = ts;
      if (on) {
        t += dt * (reduced ? 0.6 : 2.2);
        if (t > sim.totalTime + 2) fresh();
        ctx.save(); ctx.translate(ox, oy);
        W.drawScene(ctx, sim, Math.min(t, sim.totalTime), cs, { staticCanvas: layer });
        ctx.restore();
      }
      requestAnimationFrame(frame);
    }
    fresh(); resize();
    window.addEventListener("resize", resize);
    whenVisible($(".hero"), (v) => (on = v));
    requestAnimationFrame(frame);
  })();

  // ================================================================ corridor (01) and space-time table (05)
  const corridor = (function () {
    // 7 x 2: the bottom row is the lane, the top row is shelving with one pocket at x = 4
    const grid = M.makeGrid(7, 2, [0, 1, 2, 3, 5, 6]);
    const sc = { starts: [M.id(grid, 0, 1), M.id(grid, 6, 1)], goals: [M.id(grid, 5, 1), M.id(grid, 1, 1)] };
    const sims = { "Naive A*": new W.LiveSim(grid, sc, "Naive A*"), "Cooperative A*": new W.LiveSim(grid, sc, "Cooperative A*") };
    const COL = ["#d9822b", "#2f6f9f"], LAB = ["A", "B"];
    function draw(cv, sim, t, layerCache) {
      const w = cv.clientWidth || cv.parentElement.clientWidth, cs = w / 7;
      if (!layerCache.c || layerCache.cs !== cs) {
        layerCache.ctx = sizeCanvas(cv, w, cs * 2); layerCache.c = W.staticLayer(grid, cs, false); layerCache.cs = cs;
        cv.style.width = "100%"; cv.style.height = "auto";
      }
      const ctx = layerCache.ctx;
      ctx.drawImage(layerCache.c, 0, 0, w, cs * 2);
      sim.robots.forEach((r, i) => {
        const [gx, gy] = M.xy(grid, r.goal);
        ctx.strokeStyle = COL[i]; ctx.lineWidth = 3; ctx.setLineDash([6, 6]);
        ctx.strokeRect(gx * cs + cs * 0.14, gy * cs + cs * 0.14, cs * 0.72, cs * 0.72); ctx.setLineDash([]);
        ctx.fillStyle = COL[i]; ctx.font = `600 ${cs * 0.16}px JetBrains Mono, monospace`; ctx.textAlign = "center";
        ctx.textBaseline = "middle"; ctx.font = `600 ${cs * 0.13}px JetBrains Mono, monospace`; ctx.fillText(`GOAL ${LAB[i]}`, (gx + 0.5) * cs, gy * cs + cs * 0.27); ctx.textBaseline = "alphabetic";
      });
      sim.conflicts.filter((c) => t >= c.at - 0.1).forEach((c) => {
        const [x, y] = M.xy(grid, c.cells[0]);
        ctx.fillStyle = "rgba(239,68,68,0.35)"; ctx.beginPath(); ctx.arc((x + 0.5) * cs, (y + 0.5) * cs, cs * 0.62, 0, 7); ctx.fill();
        ctx.fillStyle = "#ef4444"; ctx.font = `700 ${cs * 0.17}px JetBrains Mono, monospace`; ctx.textAlign = "center";
        ctx.fillText(`CRASH t=${c.time}`, (x + 0.5) * cs, y * cs + cs * 0.12 + 4);
      });
      sim.robots.forEach((r, i) => {
        const p = W.interp(grid, r.path, t);
        W.drawRobot(ctx, (p.x + 0.5) * cs, (p.y + 0.5) * cs, cs * 0.8, COL[i], LAB[i], p.heading, { done: sim.arrived(r, t) });
      });
    }
    return { grid, sims, draw };
  })();

  (function problemCorridor() {
    const cv = $("#cor-canvas"), cache = {};
    let planner = "Naive A*", t = 0, on = false, last = 0, hold = 0;
    function legend() {
      const sim = corridor.sims[planner], res = sim.lastPlan.res;
      const c = sim.conflicts[0];
      $("#cor-legend").innerHTML = planner === "Naive A*"
        ? `<span><b style="color:var(--red)">Collision</b> at t = ${c.time}, cell ${sim.cellName(c.cells[0])}</span><span>Both robots take their own shortest path (5 steps)</span>`
        : `<span><b style="color:var(--green)">0 collisions</b></span><span>Sum of costs <b>${sim.sumOfCosts}</b></span><span>Makespan <b>${sim.totalTime}</b></span><span><b>${res.expanded}</b> nodes expanded</span>`;
    }
    seg($("#cor-seg"), (d) => { planner = d.p; t = 0; hold = 0; corridor.sims[planner].changed.clear(); legend(); cache.c = null; });
    $("#cor-play").addEventListener("click", () => { t = 0; hold = 0; });
    function frame(ts) {
      const dt = Math.min(0.1, (ts - last) / 1000 || 0); last = ts;
      if (on) {
        const sim = corridor.sims[planner], end = sim.totalTime;
        if (t < end) t = Math.min(end, t + dt * 1.6);
        else if ((hold += dt) > 2.2) { t = 0; hold = 0; }
        corridor.draw(cv, sim, t, cache);
      }
      requestAnimationFrame(frame);
    }
    legend();
    window.addEventListener("resize", () => (cache.c = null));
    whenVisible(cv, (v) => (on = v));
    requestAnimationFrame(frame);
  })();

  (function spaceTime() {
    const cv = $("#st-canvas"), cache = {}, sim = corridor.sims["Cooperative A*"], g = corridor.grid;
    const range = $("#st-range"), table = $("#st-table");
    const rows = [[4, 0], ...[0, 1, 2, 3, 4, 5, 6].map((x) => [x, 1])].map(([x, y]) => M.id(g, x, y));
    const T = sim.totalTime;
    table.style.gridTemplateColumns = `64px repeat(${T + 1}, 1fr)`;
    function render() {
      const t = +range.value, now = Math.round(t);
      $("#st-t").textContent = `t = ${t.toFixed(1)}`;
      corridor.draw(cv, sim, t, cache);
      let h = `<div class="h">cell \\ t</div>`;
      for (let s = 0; s <= T; s++) h += `<div class="h${s === now ? " now" : ""}">${s}</div>`;
      rows.forEach((c) => {
        h += `<div class="h">${sim.cellName(c)}${c === rows[0] ? "*" : ""}</div>`;
        for (let s = 0; s <= T; s++) {
          let cls = "", txt = "";
          sim.robots.forEach((r, i) => {
            if (sim.pos(r, s) !== c) return;
            const parked = s > sim.endTime(r);
            cls = parked ? "P" : i ? "B" : "A"; txt = parked ? "·" : i ? "B" : "A";
          });
          h += `<div class="${cls}${s === now ? " now" : ""}">${txt}</div>`;
        }
      });
      table.innerHTML = h;
    }
    range.max = T;
    range.addEventListener("input", render);
    window.addEventListener("resize", () => { cache.c = null; render(); });
    render();
    // gentle autoplay the first time it scrolls into view
    let played = false;
    whenVisible(cv, (v) => {
      if (!v || played || reduced) return; played = true;
      const t0 = performance.now();
      (function go(ts) { const t = Math.min(T, (ts - t0) / 1000 * 1.2); range.value = t; render(); if (t < T) requestAnimationFrame(go); })(t0);
    });
  })();

  // ================================================================ state space slider (02)
  (function stateSpace() {
    const r = $("#k-range"), L331 = Math.log10(331), L5 = Math.log10(5);
    const fmt = (e) => (e < 6 ? Math.round(Math.pow(10, e)).toLocaleString() : `10<sup>${Math.round(e)}</sup>`);
    function render() {
      const k = +r.value, joint = k * L331, moves = k * L5;
      const dec = Math.log10(k * 331 * (3 * (25 + 19) + 2 * k));
      $("#k-val").textContent = `k = ${k}`;
      $("#k-joint").innerHTML = fmt(joint);
      const max = 50 * L331;
      $("#k-bars").innerHTML = [
        ["Joint states (one big search)", joint, "red"],
        ["Joint moves per step (5^k)", moves, "red"],
        ["Our decoupled search: k × 331 cells × horizon", dec, ""],
      ].map(([l, e, c]) => `<div class="cbar ${c}"><div class="lab"><span>${l}</span><b>${fmt(e)}</b></div><div class="bar"><span style="width:${Math.max(1.5, (e / max) * 100)}%"></span></div></div>`).join("") +
        `<p class="note" style="margin:6px 0 0">Bars are on a log scale (number of digits). There are about 10<sup>80</sup> atoms in the universe.</p>`;
    }
    r.addEventListener("input", render); render();
  })();

  // ================================================================ interactive A* (04)
  (function astarWidget() {
    const GW = 14, GH = 9, g0 = M.makeGrid(GW, GH, []);
    const S = M.id(g0, 1, 4), G = M.id(g0, 11, 4);
    // the goal sits inside a cup that opens away from the start
    const defaultWalls = () => new Set([1, 2, 3, 4, 5, 6, 7].map((y) => M.id(g0, 8, y))
      .concat([9, 10, 11, 12].flatMap((x) => [M.id(g0, x, 1), M.id(g0, x, 7)])));
    let walls = defaultWalls(), hmode = "manhattan", st, timer = null;
    const el = $("#as-grid");
    el.style.gridTemplateColumns = `repeat(${GW}, 1fr)`;
    el.innerHTML = Array.from({ length: GW * GH }, (_, c) => `<div class="c" data-c="${c}"></div>`).join("");
    const cells = $$(".c", el);
    function reset() {
      stop();
      const grid = M.makeGrid(GW, GH, walls);
      const exact = M.bfsDistances(grid, G);
      const h = (c) => (hmode === "manhattan" ? M.manhattan(grid, c, G) : exact.has(c) ? exact.get(c) : Infinity);
      st = { grid, h, open: [{ c: S, g: 0, f: h(S), seq: 0 }], gs: new Map([[S, 0]]), fs: new Map([[S, h(S)]]), parent: new Map(), closed: new Set(), seq: 1, cur: null, path: null, done: false, expanded: 0 };
      render();
    }
    function step() {
      if (st.done) return;
      while (st.open.length) {
        let bi = 0;
        st.open.forEach((n, i) => { const b = st.open[bi]; // ties go to the cell closer to the goal (smaller h), as in our space-time planner
          if (n.f < b.f || (n.f === b.f && (n.f - n.g < b.f - b.g || (n.g === b.g && n.seq < b.seq)))) bi = i; });
        const n = st.open.splice(bi, 1)[0];
        if (st.closed.has(n.c)) continue;
        st.closed.add(n.c); st.cur = n.c; st.expanded++;
        if (n.c === G) {
          const p = [G]; while (st.parent.has(p[0])) p.unshift(st.parent.get(p[0]));
          st.path = new Set(p); st.plen = p.length - 1; st.done = true; stop(); render(); return;
        }
        for (const m of M.neighbors(st.grid, n.c)) {
          const g = n.g + 1;
          if (st.closed.has(m) || g >= (st.gs.has(m) ? st.gs.get(m) : Infinity)) continue;
          st.gs.set(m, g); st.parent.set(m, n.c); const f = g + st.h(m); st.fs.set(m, f);
          st.open.push({ c: m, g, f, seq: st.seq++ });
        }
        render(); return;
      }
      st.done = true; st.path = new Set(); st.plen = null; stop(); render();
    }
    function render() {
      const openSet = new Set(st.open.filter((n) => !st.closed.has(n.c)).map((n) => n.c));
      cells.forEach((d, c) => {
        let cls = "c";
        if (walls.has(c)) cls += " wall";
        else if (c === S || c === G) cls += c === S ? " start" : " goal";
        else if (st.path && st.path.has(c)) cls += " path";
        else if (st.closed.has(c)) cls += " closed";
        else if (openSet.has(c)) cls += " open";
        if (c === st.cur && !st.done) cls += " current";
        d.className = cls;
        d.innerHTML = c === S ? "S" : c === G ? "G" : st.fs.has(c) && !walls.has(c) ? `<span class="f">${st.fs.get(c)}</span>` : "";
      });
      const status = st.done ? (st.plen === null ? '<b style="color:var(--red)">no path</b>' : `<b style="color:var(--green)">found, length ${st.plen}</b>`) : "<b>searching</b>";
      $("#as-stats").innerHTML = `<span>Expanded <b>${st.expanded}</b></span><span>Open list <b>${openSet.size}</b></span><span>Status ${status}</span><span>h(S) <b>${st.h(S) === Infinity ? "∞" : st.h(S)}</b></span>`;
      $("#as-step").disabled = st.done; $("#as-run").textContent = timer ? "Pause" : "Run";
    }
    function stop() { if (timer) clearInterval(timer); timer = null; }
    $("#as-step").addEventListener("click", () => { stop(); step(); });
    $("#as-run").addEventListener("click", () => { if (timer) { stop(); render(); return; } if (st.done) reset(); timer = setInterval(step, 45); render(); });
    $("#as-reset").addEventListener("click", reset);
    $("#as-clear").addEventListener("click", () => { walls = walls.size ? new Set() : defaultWalls(); $("#as-clear").textContent = walls.size ? "Clear walls" : "Default walls"; reset(); });
    seg($("#as-h"), (d) => { hmode = d.h; reset(); });
    let painting = null;
    el.addEventListener("pointerdown", (e) => {
      const d = e.target.closest(".c"); if (!d) return;
      const c = +d.dataset.c; if (c === S || c === G) return;
      painting = !walls.has(c); paint(c); e.preventDefault();
    });
    el.addEventListener("pointerover", (e) => { if (painting === null) return; const d = e.target.closest(".c"); if (d) paint(+d.dataset.c); });
    window.addEventListener("pointerup", () => (painting = null));
    function paint(c) { if (c === S || c === G) return; if (painting) walls.add(c); else walls.delete(c); reset(); }
    reset();
  })();

  // ================================================================ live demo (07)
  (function demo() {
    const base = M.makeWarehouse();
    const cv = $("#demo-canvas"), wrap = $(".demo-canvas-wrap");
    let n = 20, seed = 3, planner = "Cooperative A*", sim, t = 0, playing = true, speed = 2.5, mode = "inspect";
    let selected = null, traceView = null, ctx, cs, layer, last = 0, visible = false, lastSig = "";
    const MODE_HINT = {
      inspect: "Click a robot to see why it is doing what it is doing.",
      crate: "Click any aisle cell to drop a crate (click again to remove it). Robots replan from the current step.",
      goal: "Click a robot, then click the floor cell you want it to go to.",
      astar: "Click a robot to replay its space-time A* search (Cooperative A* only).",
    };
    function build() {
      sim = new W.LiveSim(base, M.makeScenario(base, n, seed), planner);
      t = 0; selected = null; traceView = null; lastSig = "";
      $("#d-n").textContent = n;
    }
    function resize() {
      const avail = Math.min(wrap.clientWidth - 28, 980);
      cs = Math.max(11, Math.floor(Math.min(avail / base.width, (innerHeight - 250) / base.height)));
      ctx = sizeCanvas(cv, cs * base.width, cs * base.height);
      layer = W.staticLayer(base, cs, true);
    }
    function hint(text, kind) { const h = $("#d-hint"); h.textContent = text; h.style.color = kind === "warn" ? "#fbbf75" : ""; }
    function cellAt(e) {
      const r = cv.getBoundingClientRect();
      const x = Math.floor((e.clientX - r.left) / (r.width / base.width)), y = Math.floor((e.clientY - r.top) / (r.height / base.height));
      return x >= 0 && y >= 0 && x < base.width && y < base.height ? M.id(base, x, y) : null;
    }
    function robotNear(e) {
      const r = cv.getBoundingClientRect(), k = r.width / base.width;
      const px = (e.clientX - r.left) / k - 0.5, py = (e.clientY - r.top) / k - 0.5;
      let best = null, bd = 0.75;
      sim.robots.forEach((rb) => { const p = W.interp(base, rb.path, t); const d = Math.hypot(p.x - px, p.y - py); if (d < bd) { bd = d; best = rb.id; } });
      return best;
    }
    cv.addEventListener("click", (e) => {
      const cell = cellAt(e); if (cell === null) return;
      const rid = robotNear(e);
      if (mode === "inspect") { selected = rid; traceView = null; }
      else if (mode === "crate") {
        const [ok, msg] = sim.toggleCrate(cell, t); hint(msg + (ok ? "" : "."), ok ? "" : "warn"); traceView = null;
      } else if (mode === "goal") {
        if (selected === null || (rid !== null && rid !== selected && !sim.robots.some((r) => r.goal === cell))) {
          if (rid !== null) { selected = rid; hint(`Robot ${rid} selected. Now click its new goal cell.`); } else hint("First click a robot.", "warn");
        } else {
          const [ok, msg] = sim.setGoal(selected, cell, t); hint(msg + (ok ? ". Everyone replanned from this step." : "."), ok ? "" : "warn");
        }
      } else if (mode === "astar") {
        if (rid === null) { hint("Click on a robot.", "warn"); return; }
        selected = rid;
        const tr = sim.trace(rid);
        if (!tr) { traceView = null; hint(planner === "Cooperative A*" ? `Robot ${rid} has no route, so there is no search to show.` : "Switch to Cooperative A* to see the space-time search.", "warn"); return; }
        const counts = new Map(); tr.trace.expanded.forEach(([c]) => counts.set(c, (counts.get(c) || 0) + 1));
        const rej = new Set(tr.trace.rejected.map(([, c]) => c));
        traceView = { rid, counts, rej, path: tr.path, k: tr.k, nExp: tr.trace.expanded.length, nRej: tr.trace.rejected.length };
        playing = false; t = Math.max(t, 0);
        const pr = sim.order.indexOf(rid) + 1;
        hint(`Robot ${rid} (priority ${pr} of ${sim.order.length}), planned at step ${tr.k}: ${traceView.nExp} (cell, time) states expanded, ${traceView.nRej} moves rejected by the reservation table (red). Brighter = expanded more often (waiting).`);
      }
      lastSig = "";
    });
    seg($("#d-planner"), (d) => { planner = d.p; sim.setPlanner(planner, t); traceView = null; lastSig = ""; });
    seg($("#d-mode"), (d) => { mode = d.m; hint(MODE_HINT[mode]); if (mode !== "astar") traceView = null; });
    $("#d-play").addEventListener("click", () => { if (t >= sim.totalTime) t = 0; playing = !playing; });
    $("#d-step").addEventListener("click", () => { playing = false; t = Math.min(sim.totalTime, Math.floor(t + 1e-6) + 1); });
    $("#d-restart").addEventListener("click", () => { build(); playing = true; hint(MODE_HINT[mode]); });
    $("#d-new").addEventListener("click", () => { seed++; build(); playing = true; hint(`Scenario ${seed}: ${n} robots with new random starts and goals.`); });
    $("#d-minus").addEventListener("click", () => { n = Math.max(5, n - 5); build(); playing = true; });
    $("#d-plus").addEventListener("click", () => { n = Math.min(60, n + 5); build(); playing = true; });
    $("#d-speed").addEventListener("input", (e) => (speed = +e.target.value));

    function overlay(c) {
      if (!traceView) return;
      const max = Math.max(...traceView.counts.values());
      traceView.counts.forEach((k, cell) => {
        const [x, y] = M.xy(base, cell);
        c.fillStyle = `rgba(245,166,35,${0.18 + 0.6 * (k / max)})`; c.fillRect(x * cs + 1, y * cs + 1, cs - 2, cs - 2);
      });
      c.strokeStyle = "rgba(239,68,68,0.9)"; c.lineWidth = 2;
      traceView.rej.forEach((cell) => { const [x, y] = M.xy(base, cell); c.strokeRect(x * cs + 3, y * cs + 3, cs - 6, cs - 6); });
      if (traceView.path) {
        c.strokeStyle = "#fff"; c.lineWidth = Math.max(2, cs * 0.12); c.beginPath();
        traceView.path.forEach((cell, i) => { const [x, y] = M.xy(base, cell); c[i ? "lineTo" : "moveTo"]((x + 0.5) * cs, (y + 0.5) * cs); }); c.stroke();
      }
    }

    function panel() {
      const step = Math.floor(t + 1e-6);
      const sig = [step, sim.events.length, sim.events.length && sim.events[sim.events.length - 1].text, selected, playing, planner, sim.replans].join("|");
      if (sig === lastSig) return; lastSig = sig;
      const arrived = sim.robots.filter((r) => sim.arrived(r, t) && !r.failed).length;
      const coll = sim.collisionsUntil(t), failed = sim.robots.filter((r) => r.failed).length;
      const done = t >= sim.totalTime;
      $("#d-status").className = "status" + (playing && !done ? " play" : "");
      $("#d-status-t").textContent = done ? `Finished at step ${sim.totalTime}` : playing ? "Playing" : "Paused";
      $("#d-play").textContent = playing && !done ? "Pause" : done ? "Replay" : "Play";
      const res = sim.lastPlan.res;
      $("#d-stats").innerHTML = [
        ["Step", `${step} / ${sim.totalTime}`], ["Robots", sim.robots.length],
        ["Arrived", `${arrived}`], ["Collisions", coll, coll ? "bad" : "good"],
        ["Sum of costs", sim.sumOfCosts], ["Makespan", sim.totalTime],
        ["Last plan", `${sim.lastMs.toFixed(1)} ms`], ["Nodes", res.expanded.toLocaleString()],
        ["Replans", sim.replans - 1], ["Unsolved", failed, failed ? "bad" : ""],
      ].map(([k, v, c]) => `<span>${k}</span><b class="${c || ""}">${v}</b>`).join("");
      const r = sim.robots.find((o) => o.id === selected);
      $("#d-insp").innerHTML = r
        ? `<div><span class="rid" style="color:${W.robotColor(r.id)}">■</span> <span class="rid">Robot ${r.id}</span> · at ${sim.cellName(sim.pos(r, step))} · goal ${sim.cellName(r.goal)}</div><ul>${sim.explain(r.id, t).map((s) => `<li>${s}</li>`).join("")}</ul>`
        : "No robot selected. Choose <b>Inspect</b> and click a robot.";
      $("#d-log").innerHTML = sim.events.slice().reverse().map((e) => `<li class="${e.kind}"><span class="t">t=${e.t}</span><span>${e.text}</span></li>`).join("");
    }

    function frame(ts) {
      const dt = Math.min(0.1, (ts - last) / 1000 || 0); last = ts;
      if (visible) {
        if (playing) { t += dt * speed; if (t >= sim.totalTime) { t = sim.totalTime; playing = false; } }
        W.drawScene(ctx, sim, t, cs, { staticCanvas: layer, selected, overlay: traceView ? overlay : null });
        panel();
      }
      requestAnimationFrame(frame);
    }
    build(); resize();
    window.addEventListener("resize", () => { resize(); lastSig = ""; });
    whenVisible($("#demo-root"), (v) => (visible = v));
    document.addEventListener("keydown", (e) => {
      if (!visible || e.target.closest("input, textarea, select") || e.code !== "Space") return;
      e.preventDefault(); $("#d-play").click();
    });
    requestAnimationFrame(frame);
  })();

  // ================================================================ charts (09)
  const D = {
    k: [5, 10, 15, 20, 30, 40, 50],
    coll: [1.16, 3.96, 9.3, 16.92, 39.04, 69.84, 107.16],
    pct: [60, 98, 100, 100, 100, 100, 100],
    socN: [77.04, 156.74, 238.28, 312.26, 470.96, 645.16, 794.44],
    socC: [79.8, 168.94, 263.46, 354.7, 560.24, 798.24, 1018.32],
    mkN: [24.64, 28.68, 29.6, 31.2, 32.12, 33.22, 34.04],
    mkC: [24.64, 28.68, 29.6, 31.2, 32.14, 33.28, 34.42],
    msN: [0.3, 0.56, 0.85, 1.13, 1.69, 2.34, 2.87],
    msC: [1.68, 3.95, 6.44, 10.86, 16.98, 29.04, 55.02],
    nodes: [200, 656, 1285, 3148, 5233, 10544, 23472],
  };
  const ABL = [
    ["Longest-first, exact h (ours)", 798.24, 33.28, 29.92, 10544, 0.14],
    ["Longest-first, Manhattan h", 797.8, 33.28, 32.16, 10761, 0.12],
    ["Shortest-first", 715.62, 39.16, 36.86, 14399, 0.22],
    ["Robot-number order", 767.9, 35.42, 25.06, 8186, 0.08],
  ];
  const RED = "#ef4444", AMBER = "#f5a623";
  const tip = $("#tip");
  function showTip(e, html) { tip.innerHTML = html; tip.classList.add("show"); const x = Math.min(e.clientX + 14, innerWidth - tip.offsetWidth - 10); tip.style.left = x + "px"; tip.style.top = e.clientY + 14 + "px"; }
  const hideTip = () => tip.classList.remove("show");
  const ns = "http://www.w3.org/2000/svg";
  const fmtN = (v) => (v === 0 ? "0" : v >= 1000 ? Math.round(v).toLocaleString() : v >= 100 ? v.toFixed(0) : v >= 10 ? v.toFixed(1) : v.toFixed(2));

  function lineChart(el, series, o = {}) {
    const w = 560, h = 300, m = { l: 52, r: 16, t: 14, b: 36 };
    const xs = D.k, all = series.flatMap((s) => s.v);
    const log = !!o.log;
    const y0 = log ? Math.log10(o.min || 0.1) : 0, y1 = log ? Math.log10(o.max) : o.max || Math.max(...all) * 1.08;
    const X = (k) => m.l + ((k - xs[0]) / (xs[xs.length - 1] - xs[0])) * (w - m.l - m.r);
    const Y = (v) => { const q = log ? Math.log10(Math.max(v, 1e-9)) : v; return h - m.b - ((q - y0) / (y1 - y0)) * (h - m.t - m.b); };
    let s = `<svg viewBox="0 0 ${w} ${h}" role="img" aria-label="${o.label || ""}">`;
    const ticks = log ? (o.ticks || [0.1, 1, 10, 100]) : Array.from({ length: 5 }, (_, i) => (y1 / 4) * i);
    ticks.forEach((v) => { s += `<line class="gridl" x1="${m.l}" x2="${w - m.r}" y1="${Y(v)}" y2="${Y(v)}"/><text x="${m.l - 8}" y="${Y(v) + 4}" text-anchor="end">${log ? v : Math.round(v)}</text>`; });
    xs.forEach((k) => (s += `<text x="${X(k)}" y="${h - m.b + 18}" text-anchor="middle">${k}</text>`));
    s += `<text x="${(w + m.l) / 2}" y="${h - 2}" text-anchor="middle">robots</text>`;
    s += `<line class="axis" x1="${m.l}" x2="${w - m.r}" y1="${h - m.b}" y2="${h - m.b}"/>`;
    series.forEach((se) => {
      const pts = se.v.map((v, i) => `${X(xs[i])},${Y(v)}`).join(" ");
      if (se.area) s += `<polygon points="${X(xs[0])},${h - m.b} ${pts} ${X(xs[xs.length - 1])},${h - m.b}" fill="${se.c}" opacity="0.08"/>`;
      s += `<polyline points="${pts}" fill="none" stroke="${se.c}" stroke-width="2.5" stroke-linejoin="round" stroke-linecap="round"/>`;
      se.v.forEach((v, i) => (s += `<circle cx="${X(xs[i])}" cy="${Y(v)}" r="3.5" fill="#17171a" stroke="${se.c}" stroke-width="2"/>`));
      const lv = se.v[se.v.length - 1];
      s += `<text x="${X(xs[xs.length - 1]) - 6}" y="${Y(lv) - 9}" text-anchor="end" style="fill:${se.c};font-weight:700">${fmtN(lv)}</text>`;
    });
    s += `<line class="guide" x1="0" x2="0" y1="${m.t}" y2="${h - m.b}" stroke="#ecebe8" stroke-opacity="0.35" stroke-dasharray="3 3" visibility="hidden"/>`;
    s += `<rect x="${m.l}" y="${m.t}" width="${w - m.l - m.r}" height="${h - m.t - m.b}" fill="transparent"/></svg>`;
    s += `<div class="legend">${series.map((se) => `<span><i style="background:${se.c}"></i>${se.n}</span>`).join("")}</div>`;
    el.innerHTML = s;
    const svg = $("svg", el), guide = $(".guide", el), rect = $("rect", el);
    rect.addEventListener("mousemove", (e) => {
      const r = svg.getBoundingClientRect(), px = ((e.clientX - r.left) / r.width) * w;
      let bi = 0; xs.forEach((k, i) => { if (Math.abs(X(k) - px) < Math.abs(X(xs[bi]) - px)) bi = i; });
      guide.setAttribute("x1", X(xs[bi])); guide.setAttribute("x2", X(xs[bi])); guide.setAttribute("visibility", "visible");
      showTip(e, `<b>${xs[bi]} robots</b><br>` + series.map((se) => `<span style="color:${se.c}">●</span> ${se.n}: ${fmtN(se.v[bi])}${o.unit || ""}`).join("<br>") + (o.extra ? o.extra(bi) : ""));
    });
    rect.addEventListener("mouseleave", () => { hideTip(); guide.setAttribute("visibility", "hidden"); });
  }
  lineChart($("#ch-coll"), [{ n: "Naive A*", c: RED, v: D.coll, area: true }, { n: "Cooperative A*", c: AMBER, v: D.k.map(() => 0) }],
    { label: "Collisions per plan", extra: (i) => `<br>plans with a collision: ${D.pct[i]}%` });
  lineChart($("#ch-soc"), [{ n: "Naive A* (unsafe)", c: RED, v: D.socN }, { n: "Cooperative A*", c: AMBER, v: D.socC, area: true }],
    { label: "Sum of costs", extra: (i) => `<br>overhead: +${((D.socC[i] / D.socN[i] - 1) * 100).toFixed(1)}%<br>makespan: ${D.mkN[i]} → ${D.mkC[i]}` });
  lineChart($("#ch-time"), [{ n: "Naive A*", c: RED, v: D.msN }, { n: "Cooperative A*", c: AMBER, v: D.msC }],
    { label: "Planning time", log: true, min: 0.1, max: 100, ticks: [0.1, 1, 10, 100], unit: " ms", extra: (i) => `<br>coop nodes: ${D.nodes[i].toLocaleString()}` });

  function ablation(k) {
    const el = $("#ch-abl"), names = ["Sum of costs", "Makespan", "", "Nodes expanded"];
    const vals = ABL.map((a) => a[k + 1]), max = Math.max(...vals) * 1.12, w = 560, rowH = 58;
    let s = `<svg viewBox="0 0 ${w} ${ABL.length * rowH + 6}">`;
    ABL.forEach((a, i) => {
      const v = a[k + 1], y = i * rowH + 4, bw = (v / max) * (w - 10), best = v === Math.min(...vals);
      s += `<text x="0" y="${y + 13}" style="fill:${i === 0 ? "#ecebe8" : ""};font-size:12px">${a[0]}</text>`;
      s += `<rect x="0" y="${y + 21}" width="${w - 10}" height="18" rx="4" fill="#0d0d0e"/>`;
      s += `<rect class="ab" data-i="${i}" x="0" y="${y + 21}" width="${bw}" height="18" rx="4" fill="${i === 0 ? AMBER : "#55555c"}"/>`;
      s += `<text x="${bw - 8}" y="${y + 34}" text-anchor="end" style="fill:${i === 0 ? "#161005" : "#ecebe8"};font-weight:700">${fmtN(v)}${best ? " ★" : ""}</text>`;
    });
    s += "</svg>";
    el.innerHTML = s + `<div class="legend"><span>★ lowest ${names[k].toLowerCase()} · <span style="color:var(--amber)">amber</span> = the settings we use</span></div>`;
    $$(".ab", el).forEach((r) => {
      r.addEventListener("mousemove", (e) => { const a = ABL[+r.dataset.i]; showTip(e, `<b>${a[0]}</b><br>sum of costs ${a[1]}<br>makespan ${a[2]}<br>${a[3]} ms · ${a[4].toLocaleString()} nodes<br>repairs ${a[5]}`); });
      r.addEventListener("mouseleave", hideTip);
    });
  }
  seg($("#ab-seg"), (d) => ablation(+d.k)); ablation(1);

  $("#res-table").innerHTML = `<tr><th>Robots</th><th>Naive collisions</th><th>Plans with a collision</th><th>Sum of costs N → C</th><th>Makespan N → C</th><th>Time ms N → C</th><th>Coop nodes</th></tr>` +
    D.k.map((k, i) => `<tr class="${k === 50 ? "hl" : ""}"><td>${k}</td><td>${D.coll[i]}</td><td>${D.pct[i]}%</td><td>${D.socN[i]} → ${D.socC[i]}</td><td>${D.mkN[i]} → ${D.mkC[i]}</td><td>${D.msN[i]} → ${D.msC[i]}</td><td>${D.nodes[i].toLocaleString()}</td></tr>`).join("");

  // ================================================================ chapters: nav, gauge, presenter
  const NOTES = {
    "00": ["Prashast", "Opening (30 s)", ["Good morning. We are Group 4: Prashast, Tanmay Sangwan, Tanmay Kandwal.", "Our project: many warehouse robots moving at once without crashing.", "Everything in the background is live: our algorithm is running in the browser.", "Then scroll."]],
    "01": ["Prashast", "The problem (1.5 min)", ["Each robot has a start and a goal on a grid. That alone is easy: A*.", "Hard part: two robots in one cell at one time, or swapping through each other.", "Show the corridor: Naive crashes at t = 3. Click Cooperative: B ducks into the pocket.", "Read the stat row: 98% of naive plans collide at 10 robots, 0 for ours, only +1.1% makespan.", "Hand over: 'Tanmay Kandwal will explain why this needs AI search.'"]],
    "02": ["Tanmay Kandwal", "Why it's an AI problem (1 min)", ["Drag k from 1 to 50: joint states go to 10^126.", "This is the state-space idea from Unit 2: we can't search it directly.", "Optimal MAPF is NP-hard (Yu & LaValle). Our way: decoupled search.", "Mention related work: Silver 2005, CBS 2015."]],
    "03": ["Tanmay Kandwal", "The agent: PEAS (1 min)", ["Walk across the 4 PEAS cards.", "Environment: fully observable, deterministic, multi-agent, sequential, discrete; dynamic in live mode.", "Goal-based agent; model-based when replanning live (Unit 5)."]],
    "04": ["Tanmay Kandwal", "A* (1.5 min)", ["f = g + h. Admissible h → optimal path.", "Run with Manhattan: ~89 expanded (it digs into the wrong side of the cup).", "Switch to Exact (BFS) and Run: 23 expanded, same length 22.", "That BFS distance is what every robot uses in our planner."]],
    "05": ["Tanmay Kandwal", "Space-time + reservation table (1.5 min)", ["Add time to the state: (cell, t). Wait becomes an action.", "Drag the slider: A's cells are booked first, B must avoid them.", "B steps into the pocket (4,0) at t = 4 while A drives past underneath.", "Three rules: vertex, swap, parked goals.", "CSP view (Unit 3): variables, domains, constraints; reservation table = forward checking."]],
    "06": ["Tanmay Kandwal", "Cooperative A* (1 min)", ["Read the 5 steps.", "Longest trip first; if a robot fails, promote it and retry.", "Be honest: collision-free and fast, but not optimal and not complete.", "Hand over: 'Tanmay Sangwan will show it live.'"]],
    "07": ["Tanmay Sangwan", "Live demo (3–4 min)", ["Start on Naive A*: point at red halos and the collision counter.", "Restart, switch to Cooperative A*: collisions stay 0.", "Inspect: click a waiting robot and read why it waits.", "Drop crate in an aisle mid-run: amber rings = re-routed robots, check the log.", "Set goal: send one robot to a new cell.", "A* view: click a robot, show expanded states and red rejected moves.", "Push robots to 50–60 with + and New scenario."]],
    "08": ["Tanmay Sangwan", "The Python app (45 s)", ["The site is a port; the real project is the Pygame app.", "Extra modes: drive a robot yourself, continuous orders.", "If time allows, alt-tab to the app on the laptop."]],
    "09": ["Prashast", "Results (1.5 min)", ["50 random scenarios per size, 5 to 50 robots.", "Collisions: naive grows ~k², ours 0.", "Sum of costs: +28% at 50 robots; makespan only +1.1%.", "Time: 55 ms for 50 robots. Ablation: longest-first gives best makespan."]],
    "10": ["Tanmay Sangwan", "Testing (45 s)", ["32 unit tests, all passing.", "Stress tests: 1,402 random edits, 15,000 order steps, zero collisions."]],
    "11": ["Prashast", "Limits & ethics (1 min)", ["Not optimal, not complete: 100 robots → 21 unsolved.", "Real robots have speed, turning, delays.", "Ethics (Unit 9): safety near people, jobs, worker tracking, human override.", "Future: CBS, windowed planning, learned priorities."]],
    "12": ["Everyone", "Course alignment (1 min)", ["Kandwal reads the rows: Topics 1, 2, 3, 4, 5, 9 and CO1–CO3.", "Each row links back to the section that shows it.", "Point out the project rubric row."]],
    "13": ["Everyone", "Close", ["'Thank you, we're happy to take questions.'", "Keep the demo tab ready for questions like 'what if the robot is blocked?'"]],
  };
  const chapters = $$("[data-chapter]");
  const ticks = $("#gauge-ticks");
  chapters.forEach((c, i) => { const d = document.createElement("div"); d.className = "tick"; d.style.top = (i / (chapters.length - 1)) * 100 + "%"; ticks.appendChild(d); });
  let current = 0;
  function setCurrent(i) {
    current = i;
    const c = chapters[i], id = c.dataset.chapter;
    $("#gauge-t").textContent = `t = ${id}`; $("#gauge-l").textContent = c.dataset.label;
    $("#gauge-cursor").style.top = `calc(${(i / (chapters.length - 1)) * 100}% - 4px)`;
    $$(".tick", ticks).forEach((t, j) => t.classList.toggle("on", j <= i));
    $$("#nav a").forEach((a) => a.classList.toggle("on", a.getAttribute("href") === "#" + c.id));
    const [who, title, pts] = NOTES[id];
    $("#pr-who").textContent = who; $("#pr-num").textContent = `${id} / 13`; $("#pr-title").textContent = title;
    $("#pr-points").innerHTML = pts.map((p) => `<li>${p}</li>`).join("");
  }
  function onScroll() {
    const y = innerHeight * 0.4;
    let i = 0; chapters.forEach((c, j) => { if (c.getBoundingClientRect().top <= y) i = j; });
    if (i !== current) setCurrent(i);
  }
  addEventListener("scroll", onScroll, { passive: true }); setCurrent(0); onScroll();

  const pr = $("#presenter"), prb = $("#presenter-btn");
  function togglePresenter(force) { const on = force ?? !pr.classList.contains("show"); pr.classList.toggle("show", on); prb.classList.toggle("active", on); }
  prb.addEventListener("click", () => togglePresenter());
  if (/[?&]present/.test(location.search)) togglePresenter(true);
  document.addEventListener("keydown", (e) => {
    if (e.target.closest("input, textarea, select") || e.metaKey || e.ctrlKey || e.altKey) return;
    if (e.key === "p" || e.key === "P") togglePresenter();
    else if (["ArrowRight", "PageDown"].includes(e.key)) { e.preventDefault(); chapters[Math.min(chapters.length - 1, current + 1)].scrollIntoView({ behavior: reduced ? "auto" : "smooth" }); }
    else if (["ArrowLeft", "PageUp"].includes(e.key)) { e.preventDefault(); chapters[Math.max(0, current - 1)].scrollIntoView({ behavior: reduced ? "auto" : "smooth" }); }
    else if (e.key === "Escape") lb.classList.remove("show");
  });
})();
