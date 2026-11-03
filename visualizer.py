"""Pygame visualizer for the warehouse robots.

Two planners on the same scenario: Naive A* (robots ignore each other, so they
collide) and Cooperative A* (space-time search with a reservation table).

Run:  python visualizer.py [--robots 8] [--seed 1] [--planner naive|coop]
Keys: SPACE play/pause | LEFT/RIGHT step | R restart | N new scenario
      P switch planner | UP/DOWN speed | [ ] robots | ESC quit
"""
import argparse
import math
import random

import pygame
from pygame import gfxdraw

from warehouse.grid import DOCK_WIDTH, make_scenario, make_warehouse
from warehouse.planners import PLANNERS

CELL = 34
PAD = 20
PANEL_W = 330
GAP = 20

# Palette
BG = (13, 16, 26)
FLOOR_A = (23, 27, 41)
FLOOR_B = (26, 31, 47)
DOCK_L = (22, 44, 52)
DOCK_R = (44, 36, 56)
SHELF = (62, 72, 104)
SHELF_TOP = (84, 96, 136)
SHELF_SHADOW = (10, 12, 20)
PANEL = (28, 32, 49)
PANEL_EDGE = (44, 50, 74)
TEXT = (232, 236, 246)
MUTED = (132, 141, 168)
RED = (255, 84, 96)
GREEN = (74, 222, 128)
ORANGE = (255, 170, 64)
BTN = (46, 53, 80)
BTN_HOVER = (62, 71, 106)
ACCENT = (96, 165, 250)

ROBOT_COLORS = [
    (96, 165, 250), (251, 146, 60), (74, 222, 128), (244, 114, 182),
    (250, 204, 21), (167, 139, 250), (45, 212, 191), (248, 113, 113),
    (129, 140, 248), (163, 230, 53), (232, 121, 249), (56, 189, 248),
]
BOX_COLORS = [(196, 148, 92), (176, 128, 78), (214, 170, 112), (148, 160, 196)]


def lighten(color, amount):
    return tuple(min(255, int(c + (255 - c) * amount)) for c in color)


def darken(color, amount):
    return tuple(int(c * (1 - amount)) for c in color)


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


class Button:
    def __init__(self, rect, label, callback, primary=False):
        self.rect = pygame.Rect(rect)
        self.label = label  # text, or a function returning the current text
        self.callback = callback
        self.primary = primary

    def text(self):
        return self.label() if callable(self.label) else self.label


class App:
    def __init__(self, n_robots=8, seed=None, planner="Cooperative A*"):
        pygame.init()
        pygame.display.set_caption("Warehouse Robots - Multi-Agent Path Finding")
        self.grid = make_warehouse()
        self.grid_w = self.grid.width * CELL
        self.grid_h = self.grid.height * CELL
        self.size = (PAD + self.grid_w + GAP + PANEL_W + PAD, PAD * 2 + self.grid_h)
        self.screen = pygame.display.set_mode(self.size)
        self.clock = pygame.time.Clock()

        names = "helveticaneue,avenir,arial,helvetica"
        self.f_title = pygame.font.SysFont(names, 22, bold=True)
        self.f_body = pygame.font.SysFont(names, 15)
        self.f_bold = pygame.font.SysFont(names, 15, bold=True)
        self.f_small = pygame.font.SysFont(names, 12)
        self.f_id = pygame.font.SysFont(names, 14, bold=True)

        self.n_robots = n_robots
        self.planner_name = planner
        self.speed = 3.0  # time steps per second
        self.playing = False
        self.t = 0.0
        self.anim_clock = 0.0
        self.panel_x = PAD + self.grid_w + GAP
        self.bg = self._render_background()
        self.overlay = pygame.Surface((self.grid_w, self.grid_h), pygame.SRCALPHA)
        self.buttons = self._make_buttons()
        self.chip = pygame.Rect(self.panel_x + 20, PAD + 78, PANEL_W - 40, 30)
        self.new_scenario(seed)

    # ------------------------------------------------------------ scenario
    def new_scenario(self, seed=None):
        self.seed = seed if seed is not None else random.randrange(1000)
        self.scenario = make_scenario(self.grid, self.n_robots, self.seed)
        self.plan()

    def plan(self):
        """Run the selected planner on the current scenario."""
        self.result = PLANNERS[self.planner_name](self.grid, self.scenario)
        self.paths = self.result.paths
        self.conflicts = self.result.conflicts
        self.total_time = self.result.makespan
        self.t = 0.0
        self.playing = False

    def switch_planner(self):
        names = list(PLANNERS)
        self.planner_name = names[(names.index(self.planner_name) + 1) % len(names)]
        self.plan()

    def change_robots(self, delta):
        self.n_robots = max(1, min(20, self.n_robots + delta))
        self.new_scenario(self.seed)

    def change_speed(self, factor):
        self.speed = max(0.5, min(12.0, self.speed * factor))

    def step(self, delta):
        self.playing = False
        self.t = max(0.0, min(float(self.total_time), round(self.t) + delta))

    # ------------------------------------------------------------- buttons
    def _make_buttons(self):
        x = self.panel_x + 20
        w = PANEL_W - 40
        y = self.size[1] - PAD - 40 - 210  # leave room for the key hint
        half = (w - 10) // 2
        return [
            Button((x, y, w, 38), self.play_label, self.toggle_play, primary=True),
            Button((x, y + 46, half, 38), "< Step", lambda: self.step(-1)),
            Button((x + half + 10, y + 46, half, 38), "Step >", lambda: self.step(1)),
            Button((x, y + 92, half, 38), "Restart", self.restart),
            Button((x + half + 10, y + 92, half, 38), "New scenario", lambda: self.new_scenario()),
            Button((x, y + 138, half, 32), "Speed -", lambda: self.change_speed(0.7)),
            Button((x + half + 10, y + 138, half, 32), "Speed +", lambda: self.change_speed(1 / 0.7)),
            Button((x, y + 178, half, 32), "Robots -", lambda: self.change_robots(-1)),
            Button((x + half + 10, y + 178, half, 32), "Robots +", lambda: self.change_robots(1)),
        ]

    def play_label(self):
        if self.playing:
            return "Pause"
        return "Replay" if self.t >= self.total_time else "Play"

    def toggle_play(self):
        if self.t >= self.total_time:
            self.t = 0.0
        self.playing = not self.playing

    def restart(self):
        self.t = 0.0
        self.playing = False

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
                elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                    if self.chip.collidepoint(event.pos):
                        self.switch_planner()
                    for b in self.buttons:
                        if b.rect.collidepoint(event.pos):
                            b.callback()
            self.update(dt)
            self.draw()
            pygame.display.flip()
        pygame.quit()

    def on_key(self, key):
        if key == pygame.K_ESCAPE:
            return False
        if key == pygame.K_SPACE:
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
        return True

    def update(self, dt):
        self.anim_clock += dt
        if self.playing:
            self.t += dt * self.speed
            if self.t >= self.total_time:
                self.t = float(self.total_time)
                self.playing = False

    # ------------------------------------------------------- static drawing
    def _render_background(self):
        surf = pygame.Surface((self.grid_w, self.grid_h))
        rng = random.Random(7)
        for y in range(self.grid.height):
            for x in range(self.grid.width):
                rect = (x * CELL, y * CELL, CELL, CELL)
                if x < DOCK_WIDTH:
                    color = DOCK_L
                elif x >= self.grid.width - DOCK_WIDTH:
                    color = DOCK_R
                else:
                    color = FLOOR_A if (x + y) % 2 == 0 else FLOOR_B
                pygame.draw.rect(surf, color, rect)

        # dock labels
        for text, x0, color in (("LOADING", 0, (96, 190, 205)),
                                ("PACKING", self.grid.width - DOCK_WIDTH, (190, 150, 215))):
            label = self.f_bold.render("  ".join(text), True, color)
            label.set_alpha(110)
            label = pygame.transform.rotate(label, 90)
            surf.blit(label, label.get_rect(center=(x0 * CELL + DOCK_WIDTH * CELL // 2, self.grid_h // 2)))

        # shelves with a drop shadow and little parcels on top
        for (x, y) in self.grid.blocked:
            r = pygame.Rect(x * CELL + 2, y * CELL + 2, CELL - 4, CELL - 4)
            pygame.draw.rect(surf, SHELF_SHADOW, r.move(0, 3), border_radius=6)
        for (x, y) in self.grid.blocked:
            r = pygame.Rect(x * CELL + 2, y * CELL + 2, CELL - 4, CELL - 4)
            pygame.draw.rect(surf, SHELF, r, border_radius=6)
            pygame.draw.rect(surf, SHELF_TOP, r.inflate(-6, -6), border_radius=4)
            for _ in range(2):
                bw, bh = rng.randint(7, 11), rng.randint(6, 9)
                bx = r.x + rng.randint(5, r.w - bw - 5)
                by = r.y + rng.randint(5, r.h - bh - 5)
                box = rng.choice(BOX_COLORS)
                pygame.draw.rect(surf, box, (bx, by, bw, bh), border_radius=2)
                pygame.draw.line(surf, darken(box, 0.3), (bx, by + bh // 2), (bx + bw - 1, by + bh // 2))

        # soft frame around the whole floor
        pygame.draw.rect(surf, PANEL_EDGE, surf.get_rect(), 2)
        return surf

    # ------------------------------------------------------------- drawing
    def cell_center(self, x, y):
        return int((x + 0.5) * CELL), int((y + 0.5) * CELL)

    def draw(self):
        self.screen.fill(BG)
        self.overlay.fill((0, 0, 0, 0))
        self.draw_paths_and_goals()
        self.draw_robots()
        self.draw_conflicts()
        grid_surf = self.bg.copy()
        grid_surf.blit(self.overlay, (0, 0))
        self.screen.blit(grid_surf, (PAD, PAD))
        self.draw_panel()

    def draw_paths_and_goals(self):
        o = self.overlay
        pulse = 0.5 + 0.5 * math.sin(self.anim_clock * 3)
        for i, path in enumerate(self.paths):
            color = ROBOT_COLORS[i % len(ROBOT_COLORS)]
            # remaining route as a faint line
            pts = [self.cell_center(*pos_at(path, self.t))]
            pts += [self.cell_center(*c) for c in path[int(self.t) + 1:]]
            if len(pts) > 1:
                pygame.draw.lines(o, (*color, 95), False, pts, 3)
            # start marker
            sx, sy = self.cell_center(*path[0])
            pygame.draw.rect(o, (*color, 140), (sx - 6, sy - 6, 12, 12), 2, border_radius=3)
            # goal marker: pulsing ring + dot
            gx, gy = self.cell_center(*self.scenario.goals[i])
            r = int(11 + 2 * pulse)
            gfxdraw.aacircle(o, gx, gy, r, (*color, 230))
            gfxdraw.aacircle(o, gx, gy, r - 1, (*color, 230))
            gfxdraw.filled_circle(o, gx, gy, 4, (*color, 230))
            gfxdraw.aacircle(o, gx, gy, 4, (*color, 230))

    def draw_robots(self):
        o = self.overlay
        body = int(CELL * 0.72)
        for i, path in enumerate(self.paths):
            color = ROBOT_COLORS[i % len(ROBOT_COLORS)]
            fx, fy = pos_at(path, self.t)
            cx, cy = self.cell_center(fx, fy)
            arrived = self.result.reached(i) and self.t >= len(path) - 1

            rect = pygame.Rect(0, 0, body, body)
            rect.center = (cx, cy)
            pygame.draw.rect(o, (0, 0, 0, 90), rect.move(0, 3), border_radius=8)
            pygame.draw.rect(o, darken(color, 0.25), rect, border_radius=8)
            pygame.draw.rect(o, color, rect.inflate(-4, -6).move(0, -1), border_radius=6)

            # heading indicator: direction of the last move, so a waiting robot keeps facing the same way
            if not arrived:
                dx, dy = heading(path, min(int(self.t) + 1, len(path) - 1))
                if dx or dy:
                    hx, hy = cx + dx * (body // 2 - 3), cy + dy * (body // 2 - 3)
                    gfxdraw.filled_circle(o, hx, hy, 3, (255, 255, 255, 235))
                    gfxdraw.aacircle(o, hx, hy, 3, (255, 255, 255, 235))

            label = self.f_id.render(str(i + 1), True, (14, 18, 30))
            o.blit(label, label.get_rect(center=(cx, cy - 1)))

            if i in self.result.failed:
                bx, by = rect.right - 2, rect.top + 2
                gfxdraw.filled_circle(o, bx, by, 7, (*RED, 255))
                gfxdraw.aacircle(o, bx, by, 7, (*RED, 255))
                pygame.draw.line(o, (255, 255, 255), (bx - 3, by - 3), (bx + 3, by + 3), 2)
                pygame.draw.line(o, (255, 255, 255), (bx - 3, by + 3), (bx + 3, by - 3), 2)
            if arrived:
                bx, by = rect.right - 2, rect.top + 2
                gfxdraw.filled_circle(o, bx, by, 7, (*GREEN, 255))
                gfxdraw.aacircle(o, bx, by, 7, (*GREEN, 255))
                pygame.draw.lines(o, (12, 40, 24), False,
                                  [(bx - 3, by), (bx - 1, by + 3), (bx + 3, by - 3)], 2)

    def draw_conflicts(self):
        o = self.overlay
        for c in self.conflicts:
            if abs(self.t - c.at) >= 0.75:
                continue
            phase = (self.t - c.at + 0.75) / 1.5  # 0 -> 1 across the flash
            cells = [self.cell_center(*cell) for cell in c.cells]
            cx = sum(p[0] for p in cells) // len(cells)
            cy = sum(p[1] for p in cells) // len(cells)
            wobble = math.sin(self.anim_clock * 14) * 1.5
            r = int(14 + 18 * phase + wobble)
            alpha = int(200 * (1 - phase) + 40)
            gfxdraw.filled_circle(o, cx, cy, r, (*RED, alpha // 3))
            for k in (0, 1, 2):
                gfxdraw.aacircle(o, cx, cy, r - k, (*RED, min(255, alpha + 40)))
            # exclamation badge (below the flash when it would leave the floor)
            by = cy - 22 if cy > 34 else cy + 22
            gfxdraw.filled_circle(o, cx, by, 9, (*RED, 255))
            gfxdraw.aacircle(o, cx, by, 9, (*RED, 255))
            pygame.draw.line(o, (255, 255, 255), (cx, by - 4), (cx, by + 1), 2)
            pygame.draw.rect(o, (255, 255, 255), (cx - 1, by + 4, 2, 2))

    # --------------------------------------------------------------- panel
    def text(self, string, font, color, pos, anchor="topleft"):
        img = font.render(string, True, color)
        self.screen.blit(img, img.get_rect(**{anchor: pos}))

    def draw_panel(self):
        px, py = self.panel_x, PAD
        panel = pygame.Rect(px, py, PANEL_W, self.grid_h)
        pygame.draw.rect(self.screen, PANEL, panel, border_radius=14)
        pygame.draw.rect(self.screen, PANEL_EDGE, panel, 1, border_radius=14)

        x = px + 20
        self.text("Warehouse Robots", self.f_title, TEXT, (x, py + 18))
        self.text("Multi-Agent Path Finding", self.f_body, MUTED, (x, py + 48))

        # planner chip (click or press P to switch)
        coop = self.planner_name == "Cooperative A*"
        accent = GREEN if coop else ORANGE
        fill = (22, 58, 40) if coop else (60, 44, 30)
        if self.chip.collidepoint(pygame.mouse.get_pos()):
            fill = lighten(fill, 0.12)
        pygame.draw.rect(self.screen, fill, self.chip, border_radius=8)
        pygame.draw.rect(self.screen, accent, self.chip, 1, border_radius=8)
        note = "reserves space-time" if coop else "no coordination"
        self.text(f"{self.planner_name}  ({note})", self.f_bold, accent, self.chip.center, "center")

        arrived = sum(self.result.reached(i) and self.t >= len(p) - 1 for i, p in enumerate(self.paths))
        so_far = sum(c.at <= self.t for c in self.conflicts)
        if self.t >= self.total_time:
            unsolved = len(self.result.failed)
            status, scolor = (f"Finished ({unsolved} unsolved)", RED) if unsolved else ("Finished", GREEN)
        elif self.playing:
            status, scolor = "Running", ACCENT
        else:
            status, scolor = "Paused" if self.t > 0 else "Ready", MUTED
        rows = [
            ("Status", status, scolor),
            ("Robots", str(self.n_robots), TEXT),
            ("Time step", f"{int(self.t)} / {self.total_time}", TEXT),
            ("Arrived", f"{arrived} / {self.n_robots}", GREEN if arrived == self.n_robots else TEXT),
            ("Collisions", f"{so_far} / {len(self.conflicts)}", RED if so_far else TEXT),
            ("Sum of path costs", str(self.result.sum_of_costs), TEXT),
            ("Makespan", str(self.result.makespan), TEXT),
            ("Nodes expanded", str(self.result.expanded), TEXT),
            ("Planning time", f"{self.result.runtime_ms:.1f} ms", TEXT),
            ("Speed", f"{self.speed:.1f} steps/s", TEXT),
            ("Seed", str(self.seed), MUTED),
        ]
        y = py + 122
        for label, value, color in rows:
            self.text(label, self.f_body, MUTED, (x, y))
            self.text(value, self.f_bold, color, (px + PANEL_W - 20, y), "topright")
            y += 23

        self.draw_buttons()

        hint = "SPACE play | <- -> step | R restart | N new | P planner"
        self.text(hint, self.f_small, MUTED, (px + PANEL_W // 2, self.size[1] - PAD - 14), "center")

    def draw_buttons(self):
        mouse = pygame.mouse.get_pos()
        for b in self.buttons:
            hover = b.rect.collidepoint(mouse)
            if b.primary:
                color, tcolor = (lighten(ACCENT, 0.15) if hover else ACCENT), (12, 20, 38)
            else:
                color, tcolor = (BTN_HOVER if hover else BTN), TEXT
            pygame.draw.rect(self.screen, color, b.rect, border_radius=9)
            self.text(b.text(), self.f_bold, tcolor, b.rect.center, "center")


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
