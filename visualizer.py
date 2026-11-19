"""Interactive Pygame visualizer for the warehouse robots.

Two planners: Naive A* (robots ignore each other, so they collide) and
Cooperative A* (space-time search with a reservation table). You can change
the warehouse while the robots move, and the planner replans from that moment:

  Inspect   click a robot to see its priority, route and why it is waiting
  Crates    click a floor cell to drop or pick up a crate (a new obstacle)
  Goal      click a robot, then click the cell it should drive to
  Robots    click an empty cell to add a robot, click a robot to remove it
  A* view   click a robot to replay, step by step, the search that planned it
  Drive     click a robot and steer it yourself; the AI replans around you
  Orders    a stream of picking orders; click a shelf to place one

Run:  python visualizer.py [--robots 8] [--seed 1] [--planner naive|coop]
Keys: SPACE play/pause | LEFT/RIGHT step | R restart | N new scenario
      P switch planner | UP/DOWN speed | [ ] robots | 1-7 mode
      arrows/WASD steer (Drive) | O automatic orders on/off (Orders)
      DEL remove selected robot | ESC deselect, then quit
"""
import argparse
import random

import pygame
from pygame import gfxdraw

from warehouse.grid import DOCK_WIDTH, make_scenario, make_warehouse
from warehouse.live import LiveSim
from warehouse.planners import PLANNERS

CELL = 34
PAD = 24
PANEL_W = 340
GAP = 20
TOOLBAR_H = 78  # mode bar and hint line under the floor

# Palette: neutral graphite (no blue tint), safety amber as the one accent,
# red / green / orange only where they mean something
BG = (17, 17, 18)
SURFACE = (28, 28, 30)
SUNKEN = (38, 38, 41)
RAISED = (58, 58, 62)
BORDER = (54, 54, 58)
HAIRLINE = (44, 44, 48)
INK = (238, 238, 240)
INK_2 = (196, 196, 200)
MUTED = (146, 146, 152)
FAINT = (106, 106, 112)
ACCENT = (245, 166, 35)      # safety amber
ON_ACCENT = (26, 20, 10)
GREEN = (92, 196, 120)
RED = (239, 68, 68)
WARN = (251, 146, 60)

FLOOR = (46, 47, 49)         # sealed concrete
SEAM = (39, 40, 42)
DOCK = (53, 51, 47)
STRIPE_DARK = (30, 30, 30)
STEEL = (62, 64, 68)
DECK = (80, 82, 86)
BEAM = (214, 106, 32)        # orange pallet-rack beams
PALLET = (128, 100, 68)
BOX_COLORS = [(190, 148, 98), (172, 130, 84), (206, 166, 116), (160, 122, 80), (196, 196, 190)]
CRATE = (190, 146, 96)
CRATE_EDGE = (122, 88, 52)
CHASSIS = (26, 26, 28)

# robot lids: distinct, but none in the amber/yellow reserved for the interface and orders
ROBOT_COLORS = [
    (66, 165, 245), (38, 198, 218), (102, 187, 106), (239, 83, 80),
    (171, 71, 188), (255, 138, 101), (220, 220, 220), (236, 64, 122),
    (156, 204, 101), (77, 182, 172), (121, 134, 203), (188, 170, 164),
]

# (key, label, hint shown under the floor)
MODES = [
    ("inspect", "Inspect", "Click a robot to see its priority, its route and why it waits"),
    ("crate", "Crates", "Click a floor cell to drop or pick up a crate; robots replan around it"),
    ("goal", "Goal", "Click a robot, then click the cell it should drive to"),
    ("robot", "Robots", "Click an empty cell to add a robot, click a robot to remove it"),
    ("search", "A* view", "Click a robot to replay the A* search that planned its route (click again to replay)"),
    ("drive", "Drive", "Click a robot, then steer it with the arrow keys or WASD; the AI dodges you"),
    ("orders", "Orders", "Click a shelf to place an order  ·  O: automatic orders on/off  ·  7 again: stop orders"),
]
LIVE_MODES = ("drive", "orders")
STEER = {pygame.K_UP: "up", pygame.K_w: "up", pygame.K_DOWN: "down", pygame.K_s: "down",
         pygame.K_LEFT: "left", pygame.K_a: "left", pygame.K_RIGHT: "right", pygame.K_d: "right"}
LOG_COLORS = {"replan": ACCENT, "warn": WARN, "error": RED, "info": FAINT}


def darken(color, amount):
    return tuple(int(c * (1 - amount)) for c in color)


def robot_color(rid):
    return ROBOT_COLORS[(rid - 1) % len(ROBOT_COLORS)]


def pos_at(path, t):
    """Fractional (x, y) cell position of a robot at time t (in steps)."""
    last = len(path) - 1
    if t >= last:
        return float(path[last][0]), float(path[last][1])
    i = int(t)
    f = t - i
    (x0, y0), (x1, y1) = path[i], path[i + 1]
    return x0 + (x1 - x0) * f, y0 + (y1 - y0) * f


def heading(path, idx):
    """(dx, dy) of the most recent real move at or before step idx; if the robot
    has not moved yet, of its first move. (0, 0) if it never moves."""
    for i in range(idx, 0, -1):
        if path[i] != path[i - 1]:
            return path[i][0] - path[i - 1][0], path[i][1] - path[i - 1][1]
    for i in range(1, len(path)):
        if path[i] != path[i - 1]:
            return path[i][0] - path[i - 1][0], path[i][1] - path[i - 1][1]
    return 0, 0


def wrap(text, font, width):
    """Split text into lines that fit in width pixels."""
    lines, line = [], ""
    for word in text.split():
        trial = f"{line} {word}".strip()
        if font.size(trial)[0] <= width or not line:
            line = trial
        else:
            lines.append(line)
            line = word
    if line:
        lines.append(line)
    return lines


def spaced(font, text, color, spacing=1.5):
    """Render text with extra letter spacing (for small uppercase labels)."""
    glyphs = [font.render(ch, True, color) for ch in text]
    width = int(sum(g.get_width() for g in glyphs) + spacing * (len(glyphs) - 1))
    surf = pygame.Surface((max(1, width), font.get_height()), pygame.SRCALPHA)
    x = 0.0
    for g in glyphs:
        surf.blit(g, (int(x), 0))
        x += g.get_width() + spacing
    return surf


def shelf_blocks(blocked):
    """Group shelf cells into rectangular racks: [(x0, y0, x1, y1), ...]."""
    seen, blocks = set(), []
    for cell in sorted(blocked):
        if cell in seen:
            continue
        stack, members = [cell], []
        seen.add(cell)
        while stack:
            x, y = stack.pop()
            members.append((x, y))
            for nb in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
                if nb in blocked and nb not in seen:
                    seen.add(nb)
                    stack.append(nb)
        xs, ys = [c[0] for c in members], [c[1] for c in members]
        blocks.append((min(xs), min(ys), max(xs), max(ys)))
    return blocks


class Button:
    def __init__(self, rect, label, callback, primary=False, mode=None, index=None):
        self.rect = pygame.Rect(rect)
        self.label = label  # text, or a function returning the current text
        self.callback = callback
        self.primary = primary
        self.mode = mode    # set for the mode bar segments
        self.index = index  # position in the mode bar

    def text(self):
        return self.label() if callable(self.label) else self.label


class App:
    def __init__(self, n_robots=8, seed=None, planner="Cooperative A*"):
        pygame.init()
        pygame.display.set_caption("Warehouse Robots · Multi-Agent Path Finding")
        self.grid = make_warehouse()
        self.grid_w = self.grid.width * CELL
        self.grid_h = self.grid.height * CELL
        self.panel_h = self.grid_h + TOOLBAR_H
        self.size = (PAD + self.grid_w + GAP + PANEL_W + PAD, PAD * 2 + self.panel_h)
        self.screen = pygame.display.set_mode(self.size)
        self.clock = pygame.time.Clock()

        sans = "sfns,helveticaneue,helvetica,arial"
        mono = "sfnsmono,menlo,monaco,courier"
        self.f_title = pygame.font.SysFont(sans, 21, bold=True)
        self.f_body = pygame.font.SysFont(sans, 14)
        self.f_bold = pygame.font.SysFont(sans, 14, bold=True)
        self.f_small = pygame.font.SysFont(sans, 12)
        self.f_log = pygame.font.SysFont(sans, 13)
        self.f_head = pygame.font.SysFont(sans, 13, bold=True)
        self.f_label = pygame.font.SysFont(sans, 11, bold=True)
        self.f_id = pygame.font.SysFont(sans, 13, bold=True)
        self.f_mono = pygame.font.SysFont(mono, 11)
        self.f_tag = pygame.font.SysFont(sans, 10, bold=True)

        self.n_robots = n_robots
        self.planner_name = planner
        self.speed = 3.0  # time steps per second
        self.playing = False
        self.t = 0.0
        self.anim_clock = 0.0
        self.mode = "inspect"
        self.selected = None        # robot id
        self.toast = None           # (text, colour, time shown)
        self.flash = {}             # robot id -> time it was re-routed, for the replan ring
        self.crate_flash = {}       # cell -> time a crate was dropped
        self.trace = None           # recorded A* search shown in A* view
        self.trace_clock = 0.0
        self.intent = None          # queued steering direction for the driven robot
        self.processed = -1         # last whole step handed to the live simulation
        self.panel_x = PAD + self.grid_w + GAP
        self.bg = self._render_background()
        self.overlay = pygame.Surface((self.grid_w, self.grid_h), pygame.SRCALPHA)
        self.buttons = self._make_buttons()
        seg_w = (PANEL_W - 44) // 2
        self.planner_tabs = {
            "Naive A*": pygame.Rect(self.panel_x + 22, PAD + 72, seg_w, 32),
            "Cooperative A*": pygame.Rect(self.panel_x + 22 + seg_w, PAD + 72, PANEL_W - 44 - seg_w, 32),
        }
        self.new_scenario(seed)

    # ------------------------------------------------------------ scenario
    @property
    def total_time(self):
        return self.sim.total_time

    def new_scenario(self, seed=None):
        self.seed = seed if seed is not None else random.randrange(1000)
        scenario = make_scenario(self.grid, self.n_robots, self.seed)
        self.sim = LiveSim(self.grid, scenario, self.planner_name)
        self.t = 0.0
        self.playing = False
        self.selected = None
        self.trace = None
        self.flash.clear()
        self.crate_flash.clear()
        if self.mode in LIVE_MODES + ("search",):
            self.mode = "inspect"

    def restart(self):
        """Start the current scenario over from step 0: same seed, same planner,
        without the crates, robots and goals added since. Order mode stays on."""
        orders = self.sim.orders is not None
        auto = orders and self.sim.orders.auto
        self.new_scenario(self.seed)
        if orders:
            self.mode = "orders"
            self.act(lambda: self.sim.start_orders(0))
            self.sim.orders.auto = auto
        self.show_toast(f"Restarted scenario {self.seed} from step 0", INK)

    def switch_planner(self, name=None):
        names = list(PLANNERS)
        name = name or names[(names.index(self.planner_name) + 1) % len(names)]
        if name == self.planner_name:
            return
        self.planner_name = name
        if self.t >= self.total_time and not self.sim.live:  # finished: compare the planners from the start
            self.t = 0.0
            self.playing = False
        self.act(lambda: self.sim.set_planner(self.planner_name, self.t))

    def change_robots(self, delta):
        self.n_robots = max(1, min(20, self.n_robots + delta))
        self.new_scenario(self.seed)

    def change_speed(self, factor):
        self.speed = max(0.5, min(12.0, self.speed * factor))

    def step(self, delta):
        self.playing = False
        if self.sim.live:
            if delta < 0:
                self.show_toast("Stepping back is off while you drive or orders run (Restart starts over)", WARN)
                return
            self.t = float(round(self.t) + delta)
            return
        self.t = max(0.0, min(float(self.total_time), round(self.t) + delta))

    def set_mode(self, mode):
        old = self.mode
        if old == "drive" and mode != "drive" and self.sim.human is not None:
            self.act(lambda: self.sim.release_control(self.t))
        if old == "search" and mode != "search":
            self.trace = None
        if mode == "orders":
            if self.sim.orders is None:
                self.act(lambda: self.sim.start_orders(self.t))
            elif old == "orders":
                self.act(lambda: self.sim.stop_orders(self.t))
                mode = "inspect"
        self.mode = mode
        if mode == "goal" and self.selected is None:
            self.show_toast("Pick a robot first, then its new goal", INK)
        elif mode == "drive":
            if self.selected is not None:
                rid = self.selected
                self.act(lambda: self.sim.take_control(rid, self.t))
            else:
                self.show_toast("Click the robot you want to drive", INK)
        elif mode == "search" and self.selected is not None:
            self.start_trace(self.selected)

    def start_trace(self, rid):
        self.playing = False
        self.selected = rid
        self.trace = self.sim.search_trace(rid)
        self.trace_clock = self.anim_clock
        if self.trace is None:
            r = self.sim.robot(rid)
            why = ("you are driving it" if rid == self.sim.human
                   else "it has no route right now" if r and r.failed else "it is not planned")
            self.show_toast(f"No search to show for Robot {rid}: {why}", WARN)

    # ------------------------------------------------------------- editing
    def act(self, action):
        """Run a LiveSim action, show the result and react to the new plan."""
        finished = self.t >= self.total_time
        was_live = self.sim.live
        replans = self.sim.replans
        ok, message = action()
        if not ok:
            self.show_toast(message, WARN)
            return False
        self.show_toast(message, INK)
        if self.sim.replans != replans:
            self.trace = None
            for rid, _ in self.sim.last_report.changed:
                self.flash[rid] = self.anim_clock
        if self.selected is not None and self.sim.robot(self.selected) is None:
            self.selected = None
        if self.sim.live and not was_live:  # time now runs on its own, step by step
            self.processed = LiveSim.commit_step(self.t) - 1
            self.playing = True
        elif finished and self.total_time > self.t:  # new work after the run ended: keep going
            self.playing = True
        return True

    def show_toast(self, text, color):
        self.toast = (text, color, self.anim_clock)

    def cell_under(self, pos):
        x, y = (pos[0] - PAD) // CELL, (pos[1] - PAD) // CELL
        if 0 <= x < self.grid.width and 0 <= y < self.grid.height and pos[0] >= PAD and pos[1] >= PAD:
            return x, y
        return None

    def click_cell(self, cell, button=1):
        robot = self.sim.robot_at(cell, self.t)
        if button == 3:  # right click: remove a robot in any mode
            if robot:
                self.act(lambda: self.sim.remove_robot(robot.id, self.t))
            elif self.mode == "crate":
                self.act(lambda: self.sim.toggle_obstacle(cell, self.t))
            return
        if self.mode == "inspect" or (self.mode == "orders" and robot):
            self.selected = robot.id if robot else None
        elif self.mode == "crate":
            if self.act(lambda: self.sim.toggle_obstacle(cell, self.t)) and cell in self.sim.obstacles:
                self.crate_flash[cell] = self.anim_clock
        elif self.mode == "goal":
            if robot and robot.id != self.selected:
                self.selected = robot.id
                self.show_toast(f"Robot {robot.id} selected: now click its new goal", INK)
            elif self.selected is None:
                self.show_toast("Click a robot first", WARN)
            else:
                rid = self.selected
                self.act(lambda: self.sim.set_goal(rid, cell, self.t))
        elif self.mode == "robot":
            if robot:
                self.act(lambda: self.sim.remove_robot(robot.id, self.t))
            elif self.act(lambda: self.sim.add_robot(cell, self.t)):
                self.selected = self.sim.robots[-1].id
        elif self.mode == "search":
            if robot:
                self.start_trace(robot.id)
            else:
                self.trace = None
                self.selected = None
        elif self.mode == "drive":
            if robot:
                self.selected = robot.id
                self.act(lambda: self.sim.take_control(robot.id, self.t))
            else:
                self.show_toast("Click a robot to drive it", INK)
        elif self.mode == "orders":
            ok, message = self.sim.add_order(cell, self.t)
            self.show_toast(message, INK if ok else WARN)

    # ------------------------------------------------------------- buttons
    def _make_buttons(self):
        x = self.panel_x + 22
        w = PANEL_W - 44
        half = (w - 8) // 2
        quarter = (w - 18) // 4
        y = PAD + self.panel_h - 30 - 148
        buttons = [
            Button((x, y, w, 38), self.play_label, self.toggle_play, primary=True),
            Button((x, y + 46, half, 32), "Step back", lambda: self.step(-1)),
            Button((x + half + 8, y + 46, w - half - 8, 32), "Step forward", lambda: self.step(1)),
            Button((x, y + 84, half, 32), "Restart", self.restart),
            Button((x + half + 8, y + 84, w - half - 8, 32), "New scenario", lambda: self.new_scenario()),
            Button((x, y + 122, quarter, 28), "Slower", lambda: self.change_speed(0.7)),
            Button((x + quarter + 6, y + 122, quarter, 28), "Faster", lambda: self.change_speed(1 / 0.7)),
            Button((x + 2 * (quarter + 6), y + 122, quarter, 28), "Robots −", lambda: self.change_robots(-1)),
            Button((x + 3 * (quarter + 6), y + 122, w - 3 * (quarter + 6), 28), "Robots +",
                   lambda: self.change_robots(1)),
        ]
        bar_y = PAD + self.grid_h + 14
        seg = self.grid_w / len(MODES)
        for i, (key, label, _) in enumerate(MODES):
            x0 = PAD + round(i * seg)
            x1 = PAD + round((i + 1) * seg)
            buttons.append(Button((x0, bar_y, x1 - x0, 36), label, lambda k=key: self.set_mode(k),
                                  mode=key, index=i))
        return buttons

    def play_label(self):
        if self.playing:
            return "Pause"
        return "Replay" if self.t >= self.total_time and not self.sim.live else "Play"

    def toggle_play(self):
        if self.t >= self.total_time and not self.sim.live:
            self.t = 0.0
        self.playing = not self.playing
        if self.playing:
            self.trace = None

    # ------------------------------------------------------------- loop
    def run(self):
        running = True
        while running:
            dt = self.clock.tick(60) / 1000.0
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    running = False
                elif event.type == pygame.KEYDOWN:
                    running = self.on_key(event.key)
                elif event.type == pygame.MOUSEBUTTONDOWN and event.button in (1, 3):
                    self.on_click(event.pos, event.button)
            self.update(dt)
            self.draw()
            pygame.display.flip()
        pygame.quit()

    def on_click(self, pos, button):
        cell = self.cell_under(pos)
        if cell is not None:
            self.click_cell(cell, button)
            return
        if button != 1:
            return
        for name, rect in self.planner_tabs.items():
            if rect.collidepoint(pos):
                self.switch_planner(name)
        for b in self.buttons:
            if b.rect.collidepoint(pos):
                b.callback()

    def on_key(self, key):
        if self.sim.human is not None and key in STEER:
            self.intent = STEER[key]
            if not self.playing:
                self.playing = True
            return True
        if key == pygame.K_ESCAPE:
            if self.selected is None:
                return False
            self.selected = None
        elif key == pygame.K_SPACE:
            self.toggle_play()
        elif key == pygame.K_RIGHT:
            self.step(1)
        elif key == pygame.K_LEFT:
            self.step(-1)
        elif key == pygame.K_r:
            self.restart()
        elif key == pygame.K_n:
            self.new_scenario()
        elif key == pygame.K_p:
            self.switch_planner()
        elif key == pygame.K_UP:
            self.change_speed(1 / 0.7)
        elif key == pygame.K_DOWN:
            self.change_speed(0.7)
        elif key == pygame.K_LEFTBRACKET:
            self.change_robots(-1)
        elif key == pygame.K_RIGHTBRACKET:
            self.change_robots(1)
        elif pygame.K_1 <= key <= pygame.K_7:
            self.set_mode(MODES[key - pygame.K_1][0])
        elif key == pygame.K_o and self.sim.orders is not None:
            self.sim.orders.auto = not self.sim.orders.auto
            self.show_toast(f"Automatic orders {'on' if self.sim.orders.auto else 'off'}", INK)
        elif key in (pygame.K_DELETE, pygame.K_BACKSPACE) and self.selected is not None:
            rid = self.selected
            self.act(lambda: self.sim.remove_robot(rid, self.t))
        return True

    def update(self, dt):
        self.anim_clock += dt
        if self.playing:
            self.t += dt * self.speed
            if self.t >= self.total_time and not self.sim.live:
                self.t = float(self.total_time)
                self.playing = False
        if self.sim.live:
            # hand every whole step to the simulation as the animation reaches it
            while self.processed < int(self.t):
                self.processed += 1
                report = self.sim.tick(self.processed, self.take_intent())
                if report is not None:
                    for rid, _ in report.changed:
                        if rid != self.sim.human:
                            self.flash[rid] = self.anim_clock
                if self.sim.bump:
                    self.show_toast(self.sim.bump, WARN)

    def take_intent(self):
        """The driven robot's next move: the last key tapped, else a key held down."""
        move, self.intent = self.intent, None
        if move is None and self.sim.human is not None:
            pressed = pygame.key.get_pressed()
            move = next((d for k, d in STEER.items() if pressed[k]), None)
        return move

    # ------------------------------------------------------- static drawing
    def _render_background(self):
        surf = pygame.Surface((self.grid_w, self.grid_h))
        surf.fill(FLOOR)
        rng = random.Random(7)
        right = self.grid.width - DOCK_WIDTH

        # docks: warmer concrete
        for x0 in (0, right):
            pygame.draw.rect(surf, DOCK, (x0 * CELL, 0, DOCK_WIDTH * CELL, self.grid_h))
        # concrete texture: faint speckle, then slab seams
        for _ in range(2600):
            x, y = rng.randrange(self.grid_w), rng.randrange(self.grid_h)
            shade = rng.choice((-5, -3, 3, 5))
            base = surf.get_at((x, y))
            surf.set_at((x, y), tuple(max(0, min(255, c + shade)) for c in base[:3]))
        for x in range(0, self.grid.width + 1, 1):
            pygame.draw.line(surf, SEAM, (x * CELL, 0), (x * CELL, self.grid_h))
        for y in range(0, self.grid.height + 1, 1):
            pygame.draw.line(surf, SEAM, (0, y * CELL), (self.grid_w, y * CELL))

        # hazard stripes where the docks meet the storage floor
        for xs in (DOCK_WIDTH * CELL - 6, right * CELL):
            band = pygame.Rect(xs, 0, 6, self.grid_h)
            pygame.draw.rect(surf, STRIPE_DARK, band)
            prev = surf.get_clip()
            surf.set_clip(band)
            for k in range(-12, self.grid_h + 12, 12):
                pygame.draw.polygon(surf, ACCENT, [(xs, k), (xs + 6, k - 6), (xs + 6, k), (xs, k + 6)])
            surf.set_clip(prev)

        # dock labels, stencilled
        for text, x0 in (("LOADING DOCK", 0), ("PACKING DOCK", right)):
            label = spaced(self.f_head, text, ACCENT, 6)
            label.set_alpha(120)
            label = pygame.transform.rotate(label, 90)
            surf.blit(label, label.get_rect(center=(x0 * CELL + DOCK_WIDTH * CELL // 2, self.grid_h // 2)))

        # pallet racks: steel frame, orange beams, pallets with stock on them
        for x0, y0, x1, y1 in shelf_blocks(self.grid.blocked):
            rack = pygame.Rect(x0 * CELL + 2, y0 * CELL + 2, (x1 - x0 + 1) * CELL - 4, (y1 - y0 + 1) * CELL - 4)
            pygame.draw.rect(surf, (20, 20, 21), rack.move(2, 3), border_radius=3)
            pygame.draw.rect(surf, STEEL, rack, border_radius=3)
            for x in range(x0, x1 + 1):
                for y in range(y0, y1 + 1):
                    bay = pygame.Rect(x * CELL + 4, y * CELL + 4, CELL - 8, CELL - 8)
                    pygame.draw.rect(surf, DECK, bay, border_radius=2)
                    pallet = bay.inflate(-4, -4)
                    pygame.draw.rect(surf, PALLET, pallet, border_radius=1)
                    for k in (1, 2):  # pallet boards
                        py = pallet.top + k * pallet.h // 3
                        pygame.draw.line(surf, darken(PALLET, 0.25), (pallet.left, py), (pallet.right - 1, py))
                    for _ in range(rng.choice((1, 2, 2, 3))):
                        bw, bh = rng.randint(8, 12), rng.randint(7, 11)
                        bx = pallet.x + rng.randint(1, max(1, pallet.w - bw - 1))
                        by = pallet.y + rng.randint(1, max(1, pallet.h - bh - 1))
                        box = rng.choice(BOX_COLORS)
                        pygame.draw.rect(surf, darken(box, 0.35), (bx + 1, by + 1, bw, bh), border_radius=1)
                        pygame.draw.rect(surf, box, (bx, by, bw, bh), border_radius=1)
                        pygame.draw.line(surf, darken(box, 0.22), (bx + bw // 2, by), (bx + bw // 2, by + bh - 1))
            # beams along the long sides and uprights at the bay corners
            pygame.draw.line(surf, BEAM, (rack.left + 1, rack.top + 1), (rack.left + 1, rack.bottom - 2), 3)
            pygame.draw.line(surf, BEAM, (rack.right - 2, rack.top + 1), (rack.right - 2, rack.bottom - 2), 3)
            for y in range(y0, y1 + 2):
                for xx in (rack.left + 1, rack.right - 2):
                    pygame.draw.rect(surf, darken(BEAM, 0.35), (xx - 2, y * CELL - (2 if y > y0 else -1), 4, 4))

        pygame.draw.rect(surf, BORDER, surf.get_rect(), 1)
        return surf

    # ------------------------------------------------------------- drawing
    def cell_center(self, x, y):
        return int((x + 0.5) * CELL), int((y + 0.5) * CELL)

    def draw(self):
        self.screen.fill(BG)
        self.overlay.fill((0, 0, 0, 0))
        self.draw_crates()
        self.draw_orders()
        if self.trace is not None and self.mode == "search" and not self.playing:
            self.draw_trace()
        else:
            self.draw_paths_and_goals()
        self.draw_hover()
        self.draw_conflicts(badges=False)  # halo under the robots, so it does not hide them
        self.draw_robots()
        self.draw_conflicts(badges=True)
        grid_surf = self.bg.copy()
        grid_surf.blit(self.overlay, (0, 0))
        self.screen.blit(grid_surf, (PAD, PAD))
        self.draw_toolbar()
        self.draw_panel()

    def draw_crates(self):
        o = self.overlay
        for cell in self.sim.visible_obstacles(self.t):
            r = pygame.Rect(cell[0] * CELL + 5, cell[1] * CELL + 5, CELL - 10, CELL - 10)
            born = self.crate_flash.get(cell)
            if born is not None and self.anim_clock - born < 0.3:  # drop-in
                grow = int(8 * (1 - (self.anim_clock - born) / 0.3))
                r = r.inflate(grow, grow)
            pygame.draw.rect(o, (0, 0, 0, 120), r.move(2, 3), border_radius=2)
            pygame.draw.rect(o, CRATE, r, border_radius=2)
            pygame.draw.rect(o, CRATE_EDGE, r, 2, border_radius=2)
            inner = r.inflate(-8, -8)
            pygame.draw.line(o, CRATE_EDGE, inner.topleft, inner.bottomright, 2)
            pygame.draw.line(o, CRATE_EDGE, inner.topright, inner.bottomleft, 2)

    def draw_paths_and_goals(self):
        o = self.overlay
        for r in self.sim.robots:
            if self.t < r.born:
                continue
            color = robot_color(r.id)
            chosen = r.id == self.selected
            dim = self.selected is not None and not chosen
            local = self.t - r.born
            # remaining route, stronger for the selected robot
            pts = [self.cell_center(*pos_at(r.path, local))]
            pts += [self.cell_center(*c) for c in r.path[int(local) + 1:]]
            if len(pts) > 1:
                pygame.draw.lines(o, (*color, 45 if dim else 240 if chosen else 130), False, pts, 3 if chosen else 2)
            if r.id == self.sim.human:
                continue
            # goal: a ring with a dot, like a floor marker
            gx, gy = self.cell_center(*r.goal)
            alpha = 90 if dim else 235
            ring = 12 if chosen else 10
            for k in (0, 1):
                gfxdraw.aacircle(o, gx, gy, ring - k, (*color, alpha))
            gfxdraw.filled_circle(o, gx, gy, 3, (*color, alpha))
            gfxdraw.aacircle(o, gx, gy, 3, (*color, alpha))

    def draw_hover(self):
        cell = self.cell_under(pygame.mouse.get_pos())
        if cell is None or self.mode == "inspect":
            return
        if self.mode == "orders" and cell not in self.grid.blocked:
            return
        rect = pygame.Rect(cell[0] * CELL + 1, cell[1] * CELL + 1, CELL - 1, CELL - 1)
        if self.mode == "crate" and cell not in self.grid.blocked and cell not in self.sim.obstacles:
            pygame.draw.rect(self.overlay, (*CRATE, 120), rect.inflate(-10, -10), border_radius=2)
        pygame.draw.rect(self.overlay, (*ACCENT, 35), rect, border_radius=3)
        pygame.draw.rect(self.overlay, (*ACCENT, 230), rect, 2, border_radius=3)
        if self.mode == "goal" and self.selected is not None:
            r = self.sim.robot(self.selected)
            if r is not None and self.t >= r.born:
                start = self.cell_center(*pos_at(r.path, self.t - r.born))
                pygame.draw.line(self.overlay, (*ACCENT, 170), start, self.cell_center(*cell), 2)

    def badge(self, o, x, y, fill, kind):
        gfxdraw.filled_circle(o, x, y, 7, (*CHASSIS, 255))
        gfxdraw.filled_circle(o, x, y, 6, (*fill, 255))
        gfxdraw.aacircle(o, x, y, 6, (*fill, 255))
        dark = (16, 16, 16)
        if kind == "tick":
            pygame.draw.lines(o, dark, False, [(x - 3, y), (x - 1, y + 2), (x + 3, y - 2)], 2)
        else:
            pygame.draw.line(o, (255, 255, 255), (x - 2, y - 2), (x + 2, y + 2), 2)
            pygame.draw.line(o, (255, 255, 255), (x - 2, y + 2), (x + 2, y - 2), 2)

    def draw_robots(self):
        o = self.overlay
        body = int(CELL * 0.74)
        for r in self.sim.robots:
            if self.t < r.born:
                continue
            color = robot_color(r.id)
            local = self.t - r.born
            fx, fy = pos_at(r.path, local)
            cx, cy = self.cell_center(fx, fy)
            arrived = r.arrived(self.t)

            # ring that spreads out when the robot has just been re-routed
            since = self.anim_clock - self.flash.get(r.id, -9)
            if since < 1.0:
                rad = int(14 + 14 * since)
                a = int(220 * (1 - since))
                gfxdraw.aacircle(o, cx, cy, rad, (*ACCENT, a))
                gfxdraw.aacircle(o, cx, cy, rad - 1, (*ACCENT, a))

            rect = pygame.Rect(0, 0, body, body)
            rect.center = (cx, cy)
            if r.id == self.sim.human:
                pygame.draw.rect(o, (*ACCENT, 255), rect.inflate(8, 8), 2, border_radius=8)
            elif r.id == self.selected:
                pygame.draw.rect(o, (255, 255, 255, 235), rect.inflate(8, 8), 2, border_radius=8)
            # chassis, then the coloured lid
            pygame.draw.rect(o, (0, 0, 0, 120), rect.move(2, 3), border_radius=6)
            pygame.draw.rect(o, CHASSIS, rect, border_radius=6)
            lid = rect.inflate(-6, -6)
            pygame.draw.rect(o, color, lid, border_radius=4)

            # front light on the side the robot is heading (its last move, so a waiting robot keeps it)
            if not arrived:
                dx, dy = heading(r.path, min(int(local) + 1, len(r.path) - 1))
                if dx or dy:
                    light = (255, 250, 230)
                    if dx:
                        lx = rect.right - 3 if dx > 0 else rect.left + 1
                        pygame.draw.rect(o, light, (lx, rect.top + 7, 2, rect.h - 14))
                    else:
                        ly = rect.bottom - 3 if dy > 0 else rect.top + 1
                        pygame.draw.rect(o, light, (rect.left + 7, ly, rect.w - 14, 2))

            label = self.f_id.render(str(r.id), True, CHASSIS)
            o.blit(label, label.get_rect(center=(cx, cy)))

            if r.id == self.sim.human:
                tag = self.f_tag.render("YOU", True, ON_ACCENT)
                bg = tag.get_rect(midbottom=(cx, rect.top - 6)).inflate(8, 3)
                pygame.draw.rect(o, ACCENT, bg, border_radius=3)
                o.blit(tag, tag.get_rect(center=bg.center))
            orders = self.sim.orders
            task = orders.task(r.id) if orders else None
            if task is not None and task.stage == "to_drop":  # carrying a parcel
                box = pygame.Rect(rect.left - 5, rect.bottom - 10, 12, 10)
                pygame.draw.rect(o, BOX_COLORS[0], box, border_radius=1)
                pygame.draw.rect(o, darken(BOX_COLORS[0], 0.4), box, 1, border_radius=1)
                pygame.draw.line(o, darken(BOX_COLORS[0], 0.3), (box.centerx, box.top), (box.centerx, box.bottom - 1))

            if r.failed:
                self.badge(o, rect.right - 1, rect.top + 1, RED, "cross")
            elif arrived and r.id != self.sim.human:
                self.badge(o, rect.right - 1, rect.top + 1, GREEN, "tick")

    def draw_orders(self):
        orders = self.sim.orders
        if orders is None:
            return
        o = self.overlay
        for order in orders.orders:
            if order.stage == "done":
                continue
            x, y = order.shelf
            rect = pygame.Rect(x * CELL + 2, y * CELL + 2, CELL - 3, CELL - 3)
            color = ACCENT if order.stage == "queued" else robot_color(order.robot)
            pygame.draw.rect(o, (*color, 60), rect, border_radius=3)
            pygame.draw.rect(o, (*color, 255), rect, 2, border_radius=3)
            tag = self.f_tag.render(f"#{order.id}", True, CHASSIS)
            bg = tag.get_rect(center=rect.center).inflate(6, 3)
            pygame.draw.rect(o, color, bg, border_radius=3)
            o.blit(tag, tag.get_rect(center=bg.center))

    def trace_progress(self):
        """How many recorded expansions the A* view has revealed so far."""
        total = len(self.trace["expanded"])
        rate = max(40.0, total / 4.0)  # whole replay takes at most about 4 seconds
        return min(total, int(rate * (self.anim_clock - self.trace_clock)))

    def draw_trace(self):
        o = self.overlay
        tr = self.trace
        o.fill((10, 10, 11, 150))  # dim the floor so the search stands out
        shown = self.trace_progress()
        counts = {}
        for cell, _ in tr["expanded"][:shown]:
            counts[cell] = counts.get(cell, 0) + 1
        for (x, y), n in counts.items():
            rect = pygame.Rect(x * CELL + 2, y * CELL + 2, CELL - 3, CELL - 3)
            pygame.draw.rect(o, (*ACCENT, min(210, 80 + 35 * n)), rect, border_radius=2)
        crosses = {cell for i, cell, _ in tr["rejected"] if i < shown}
        for (x, y) in crosses:
            cx, cy = self.cell_center(x, y)
            pygame.draw.line(o, (*RED, 255), (cx - 6, cy - 6), (cx + 6, cy + 6), 3)
            pygame.draw.line(o, (*RED, 255), (cx - 6, cy + 6), (cx + 6, cy - 6), 3)
        if 0 < shown < len(tr["expanded"]):
            (x, y), _ = tr["expanded"][shown - 1]
            pygame.draw.rect(o, (255, 255, 255, 255), (x * CELL + 1, y * CELL + 1, CELL - 1, CELL - 1), 2,
                             border_radius=3)
        gx, gy = self.cell_center(*tr["goal"])
        for k in (0, 1, 2):
            gfxdraw.aacircle(o, gx, gy, 12 - k, (*GREEN, 255))
        if shown >= len(tr["expanded"]) and tr["path"]:
            pts = [self.cell_center(*c) for c in tr["path"]]
            if len(pts) > 1:
                pygame.draw.lines(o, (255, 255, 255, 250), False, pts, 3)
            for a, b in zip(tr["path"], tr["path"][1:]):
                if a == b:  # a wait: drawn as a ring on the cell
                    wx, wy = self.cell_center(*a)
                    for k in (8, 7):
                        gfxdraw.aacircle(o, wx, wy, k, (255, 255, 255, 255))

    def draw_conflicts(self, badges):
        o = self.overlay
        for c in self.sim.conflicts:
            if abs(self.t - c.at) >= 0.75:
                continue
            phase = (self.t - c.at + 0.75) / 1.5  # 0 -> 1 across the flash
            cells = [self.cell_center(*cell) for cell in c.cells]
            cx = sum(p[0] for p in cells) // len(cells)
            cy = sum(p[1] for p in cells) // len(cells)
            if not badges:
                r = int(14 + 16 * phase)
                alpha = int(220 * (1 - phase) + 35)
                gfxdraw.filled_circle(o, cx, cy, r, (*RED, alpha // 3))
                for k in (0, 1, 2):
                    gfxdraw.aacircle(o, cx, cy, r - k, (*RED, alpha))
                continue
            # exclamation badge (below the flash when it would leave the floor)
            by = cy - 22 if cy > 34 else cy + 22
            gfxdraw.filled_circle(o, cx, by, 9, (*RED, 255))
            gfxdraw.aacircle(o, cx, by, 9, (*RED, 255))
            pygame.draw.line(o, (255, 255, 255), (cx, by - 4), (cx, by + 1), 2)
            pygame.draw.rect(o, (255, 255, 255), (cx - 1, by + 3, 2, 2))

    # --------------------------------------------------------------- toolbar
    def text(self, string, font, color, pos, anchor="topleft"):
        img = font.render(string, True, color)
        self.screen.blit(img, img.get_rect(**{anchor: pos}))
        return img.get_width()

    def draw_toolbar(self):
        self.draw_mode_bar()
        y = PAD + self.grid_h + 14 + 36 + 10
        if self.toast and self.anim_clock - self.toast[2] < 3.5:
            message, color = self.toast[0], self.toast[1]
            dot = WARN if color == WARN else ACCENT
        else:
            message = next(h for k, _, h in MODES if k == self.mode)
            color, dot = MUTED, None
            if self.mode == "orders" and self.sim.orders is not None:
                message += f"  ·  automatic orders {'on' if self.sim.orders.auto else 'off'}"
            quiet = self.t <= 0 or self.playing or self.mode in ("inspect", "search") or self.sim.live
            if not quiet:
                message += f"  ·  applies from step {LiveSim.commit_step(self.t)}"
        x = PAD + 2
        if dot is not None:
            gfxdraw.filled_circle(self.screen, x + 3, y + 8, 3, dot)
            gfxdraw.aacircle(self.screen, x + 3, y + 8, 3, dot)
            x += 12
        self.text(message, self.f_log, color, (x, y))

    def draw_mode_bar(self):
        modes = [b for b in self.buttons if b.mode is not None]
        bar = modes[0].rect.unionall([b.rect for b in modes])
        pygame.draw.rect(self.screen, SURFACE, bar, border_radius=8)
        mouse = pygame.mouse.get_pos()
        for b in modes:
            active = b.mode == self.mode
            if active:
                pygame.draw.rect(self.screen, ACCENT, b.rect.inflate(-6, -6), border_radius=6)
            elif b.rect.collidepoint(mouse):
                pygame.draw.rect(self.screen, SUNKEN, b.rect.inflate(-6, -6), border_radius=6)
            elif b.index > 0 and modes[b.index - 1].mode != self.mode:
                pygame.draw.line(self.screen, HAIRLINE, (b.rect.left, b.rect.top + 10),
                                 (b.rect.left, b.rect.bottom - 10))
            key = self.f_mono.render(str(b.index + 1), True, (110, 80, 30) if active else FAINT)
            label = self.f_bold.render(b.text(), True, ON_ACCENT if active else INK_2)
            width = key.get_width() + 6 + label.get_width()
            x0 = b.rect.centerx - width // 2
            self.screen.blit(key, key.get_rect(midleft=(x0, b.rect.centery + 1)))
            self.screen.blit(label, label.get_rect(midleft=(x0 + key.get_width() + 6, b.rect.centery)))
        pygame.draw.rect(self.screen, BORDER, bar, 1, border_radius=8)

    # --------------------------------------------------------------- panel
    def draw_panel(self):
        px, py = self.panel_x, PAD
        panel = pygame.Rect(px, py, PANEL_W, self.panel_h)
        pygame.draw.rect(self.screen, SURFACE, panel, border_radius=10)
        pygame.draw.rect(self.screen, BORDER, panel, 1, border_radius=10)

        x = px + 22
        inner = PANEL_W - 44
        pygame.draw.rect(self.screen, ACCENT, (x, py + 22, 4, 22), border_radius=1)
        self.text("Warehouse Robots", self.f_title, INK, (x + 12, py + 18))
        self.text("Multi-agent path finding with live replanning", self.f_log, MUTED, (x, py + 48))

        # planner switch (segmented control; P also switches)
        track = self.planner_tabs["Naive A*"].union(self.planner_tabs["Cooperative A*"])
        pygame.draw.rect(self.screen, SUNKEN, track, border_radius=7)
        pygame.draw.rect(self.screen, BORDER, track, 1, border_radius=7)
        for name, rect in self.planner_tabs.items():
            if name == self.planner_name:
                seg = rect.inflate(-6, -6)
                pygame.draw.rect(self.screen, RAISED, seg, border_radius=5)
                self.text(name, self.f_bold, INK, rect.center, "center")
            else:
                self.text(name, self.f_body, MUTED, rect.center, "center")
        coop = self.planner_name == "Cooperative A*"
        note = "Robots reserve cells in space and time" if coop else "Each robot plans alone; collisions possible"
        self.text(note, self.f_small, MUTED, (x, track.bottom + 7))

        sim = self.sim
        n = len(sim.robots)
        arrived = sum(r.arrived(self.t) for r in sim.robots)
        so_far = sum(c.at <= self.t for c in sim.conflicts)
        if sim.live:
            what = "Driving" if sim.human is not None else "Orders"
            status, scolor = (f"{what} · live", ACCENT) if self.playing else (f"{what} · paused", FAINT)
        elif self.t >= self.total_time:
            unsolved = sum(r.failed for r in sim.robots)
            status, scolor = (f"Done, {unsolved} stuck", RED) if unsolved else ("Finished", GREEN)
        elif self.playing:
            status, scolor = "Running", ACCENT
        else:
            status, scolor = ("Paused" if self.t > 0 else "Ready"), FAINT
        if sim.orders is not None:
            arrived_row = ("Busy robots", f"{len(sim.orders.active)} / {n}", INK)
        else:
            arrived_row = ("Arrived", f"{arrived} / {n}", GREEN if n and arrived == n else INK)
        left = [
            ("Step", str(int(self.t)) if sim.live else f"{int(self.t)} / {self.total_time}", INK),
            arrived_row,
            ("Collisions", f"{so_far} / {len(sim.conflicts)}", RED if so_far else INK),
            ("Speed", f"{self.speed:.1f} /s", INK),
        ]
        right = [
            ("Path cost", str(sim.sum_of_costs), INK),
            ("Makespan", str(self.total_time), INK),
            ("Replans", str(sim.replans), INK),
            ("Last plan", f"{sim.last_ms:.1f} ms", INK),
        ]
        if sim.orders is not None:
            right[0] = ("Delivered", str(sim.orders.delivered), GREEN)
            right[1] = ("In queue", str(len(sim.orders.queued)), WARN if sim.orders.queued else INK)
            right[3] = ("Per 100 steps", f"{sim.orders.rate(int(self.t)):.1f}", INK)

        y = track.bottom + 34
        gfxdraw.filled_circle(self.screen, x + 4, y + 8, 4, scolor)
        gfxdraw.aacircle(self.screen, x + 4, y + 8, 4, scolor)
        self.text(status, self.f_bold, INK, (x + 14, y))
        self.text(f"Scenario {self.seed}", self.f_log, FAINT, (x + inner, y + 1), "topright")
        y += 26
        col = (inner - 20) // 2
        top = y
        for (l1, v1, c1), (l2, v2, c2) in zip(left, right):
            self.text(l1, self.f_log, MUTED, (x, y))
            self.text(v1, self.f_head, c1, (x + col, y), "topright")
            self.text(l2, self.f_log, MUTED, (x + col + 20, y))
            self.text(v2, self.f_head, c2, (x + inner, y), "topright")
            y += 21
        pygame.draw.line(self.screen, HAIRLINE, (x + col + 10, top), (x + col + 10, y - 4))

        y = self.draw_inspector(x, y + 10, inner)
        self.draw_log(x, y + 12, inner, self.buttons[0].rect.top - 12)
        self.draw_buttons()

        hint = "Space play  ·  ← → step  ·  P planner  ·  1–7 mode  ·  R restart"
        self.text(hint, self.f_small, FAINT, (px + PANEL_W // 2, py + self.panel_h - 16), "center")

    def section(self, title, x, y, inner, swatch=None):
        pygame.draw.line(self.screen, HAIRLINE, (x, y), (x + inner, y))
        y += 12
        tx = x
        if swatch is not None:
            pygame.draw.rect(self.screen, swatch, (x, y + 1, 10, 10), border_radius=2)
            tx += 16
        self.screen.blit(spaced(self.f_label, title.upper(), MUTED), (tx, y))
        return y + 22

    def draw_trace_info(self, x, y, inner):
        tr = self.trace
        y = self.section(f"A* search · Robot {self.selected}", x, y, inner, robot_color(self.selected))
        shown, total = self.trace_progress(), len(tr["expanded"])
        coop = tr["planner"] == "Cooperative A*"
        start, goal = tr["start"], tr["goal"]
        lines = [(f"Planned at step {tr['k']}, from ({start[0]},{start[1]}) to ({goal[0]},{goal[1]})", INK_2)]
        if coop:
            lines.append((f"States (cell, time) expanded: {shown} / {total}", INK_2))
            lines.append((f"Moves rejected by reservations: {sum(i < shown for i, _, _ in tr['rejected'])}", RED))
            lines.append(("f = g + h, with h = exact distance to the goal (BFS)", MUTED))
        else:
            lines.append((f"Cells expanded: {shown} / {total}", INK_2))
            lines.append(("Naive A* never looks at the other robots", WARN))
            lines.append(("f = g + h, with h = Manhattan distance", MUTED))
        if shown >= total:
            path = tr["path"]
            waits = sum(a == b for a, b in zip(path, path[1:]))
            lines.append((f"Route found: {len(path) - 1} steps, {waits} spent waiting (rings)", GREEN))
        else:
            lines.append(("Amber: explored, brighter = more time steps. Red ×: reserved by another robot", MUTED))
        for line, color in lines:
            for part in wrap(line, self.f_log, inner):
                self.text(part, self.f_log, color, (x, y))
                y += 18
        return y

    def draw_inspector(self, x, y, inner):
        if self.trace is not None and self.mode == "search" and not self.playing:
            return self.draw_trace_info(x, y, inner)
        r = self.sim.robot(self.selected) if self.selected is not None else None
        if r is None:
            y = self.section("Robot inspector", x, y, inner)
            for line in wrap("Select a robot in Inspect mode to see why the planner moves it the way it does.",
                             self.f_log, inner):
                self.text(line, self.f_log, FAINT, (x, y))
                y += 18
            return y
        y = self.section(f"Robot {r.id}", x, y, inner, robot_color(r.id))
        lines = []
        for line in self.sim.explain(r.id, self.t):
            color = (WARN if line.startswith("Waiting")
                     else RED if line.startswith(("No collision", "Collisions")) else INK_2)
            lines += [(part, color) for part in wrap(line, self.f_log, inner)]
        for part, c in lines[:7]:
            self.text(part, self.f_log, c, (x, y))
            y += 18
        return y

    def draw_log(self, x, y, inner, bottom):
        y = self.section("Event log", x, y, inner)
        for e in reversed(self.sim.events):
            parts = wrap(e.text, self.f_log, inner - 46)
            if y + 18 * len(parts) > bottom:
                break
            color = LOG_COLORS.get(e.kind, FAINT)
            gfxdraw.filled_circle(self.screen, x + 3, y + 8, 3, color)
            gfxdraw.aacircle(self.screen, x + 3, y + 8, 3, color)
            self.text(f"t{e.t}", self.f_mono, FAINT, (x + 12, y + 2))
            for part in parts:
                self.text(part, self.f_log, INK_2, (x + 46, y))
                y += 18
            y += 4

    def draw_buttons(self):
        mouse = pygame.mouse.get_pos()
        for b in self.buttons:
            if b.mode is not None:
                continue  # drawn by draw_mode_bar
            hover = b.rect.collidepoint(mouse)
            if b.primary:
                fill = (255, 184, 72) if hover else ACCENT
                pygame.draw.rect(self.screen, fill, b.rect, border_radius=7)
                self.text(b.text(), self.f_bold, ON_ACCENT, b.rect.center, "center")
            else:
                pygame.draw.rect(self.screen, RAISED if hover else SUNKEN, b.rect, border_radius=7)
                pygame.draw.rect(self.screen, BORDER, b.rect, 1, border_radius=7)
                font = self.f_small if b.rect.h <= 28 else self.f_body
                self.text(b.text(), font, INK, b.rect.center, "center")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--robots", type=int, default=8)
    parser.add_argument("--seed", type=int, default=None)
    parser.add_argument("--planner", choices=["coop", "naive"], default="coop")
    parser.add_argument("--screenshot", help="save a frame to this path and exit (for testing)")
    parser.add_argument("--at", type=float, default=0.0, help="time step for --screenshot")
    args = parser.parse_args()

    planner = "Cooperative A*" if args.planner == "coop" else "Naive A*"
    app = App(args.robots, args.seed, planner)
    if args.screenshot:
        app.t = min(args.at, app.total_time)
        app.draw()
        pygame.image.save(app.screen, args.screenshot)
        return
    app.run()


if __name__ == "__main__":
    main()
