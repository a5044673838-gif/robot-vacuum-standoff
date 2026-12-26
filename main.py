#!/usr/bin/env python3
"""Wordless western standoff: robot vacuum versus one stubborn sock.

Pure standard-library rasterizer. The scene is drawn at twice the final
resolution and box-downsampled, which gives smooth edges without any
third-party imaging library. Output is a 1024x1024 PNG.
"""

import math, os, struct, zlib

SIZE, SS = 1024, 2
W = H = SIZE * SS

# A warm, slightly dusty palette: high-noon living room.
CREAM, WALL_DARK = (246, 226, 188), (214, 176, 132)
FLOOR_DARK, INK = (112, 70, 40), (38, 34, 40)
RUG_RED, RUG_DEEP = (158, 52, 44), (112, 34, 38)
RUG_GOLD, RUG_TEAL = (222, 166, 82), (44, 104, 106)
VAC_BODY, VAC_TOP = (42, 58, 66), (74, 102, 112)
VAC_LIGHT, AMBER = (150, 196, 202), (255, 176, 48)
SOCK, SOCK_SHADE = (238, 232, 216), (196, 188, 168)
SOCK_RED, SOCK_BLUE = (196, 54, 48), (52, 86, 140)
DUST, WHITE = (222, 198, 160), (255, 252, 244)


def clamp(v, lo=0, hi=255):
    return lo if v < lo else hi if v > hi else int(v)


def mix(a, b, t):
    return tuple(clamp(a[i] + (b[i] - a[i]) * t) for i in range(3))


class Canvas:
    def __init__(self):
        self.px = bytearray(W * H * 3)

    def span(self, y, x0, x1, color, alpha=255):
        """Fill one supersampled scanline span, clipped to the canvas."""
        if y < 0 or y >= H:
            return
        x0 = max(0, x0)
        x1 = min(W, x1)
        if x1 <= x0:
            return
        base = (y * W + x0) * 3
        n = x1 - x0
        if alpha >= 255:
            self.px[base:base + n * 3] = bytes(color) * n
            return
        a = alpha / 255.0
        ia = 1.0 - a
        r, g, b = color
        px = self.px
        for i in range(base, base + n * 3, 3):
            px[i] = int(px[i] * ia + r * a)
            px[i + 1] = int(px[i + 1] * ia + g * a)
            px[i + 2] = int(px[i + 2] * ia + b * a)

    def rect(self, x, y, w, h, color, alpha=255):
        y0, y1 = int(y * SS), int((y + h) * SS)
        x0, x1 = int(x * SS), int((x + w) * SS)
        for yy in range(y0, y1):
            self.span(yy, x0, x1, color, alpha)

    def ellipse(self, cx, cy, rx, ry, color, alpha=255):
        if rx <= 0 or ry <= 0:
            return
        y0 = int((cy - ry) * SS)
        y1 = int((cy + ry) * SS)
        for yy in range(y0, y1 + 1):
            t = ((yy / SS) - cy) / ry
            if abs(t) >= 1.0:
                continue
            dx = rx * math.sqrt(1.0 - t * t)
            self.span(yy, int((cx - dx) * SS), int((cx + dx) * SS),
                      color, alpha)

    def circle(self, cx, cy, r, color, alpha=255):
        self.ellipse(cx, cy, r, r, color, alpha)

    def polygon(self, pts, color, alpha=255):
        ys = [p[1] for p in pts]
        y0, y1 = int(min(ys) * SS), int(max(ys) * SS)
        n = len(pts)
        for yy in range(y0, y1 + 1):
            y = yy / SS
            xs = []
            for i in range(n):
                x1, yy1 = pts[i]
                x2, yy2 = pts[(i + 1) % n]
                if (yy1 <= y < yy2) or (yy2 <= y < yy1):
                    xs.append(x1 + (y - yy1) * (x2 - x1) / (yy2 - yy1))
            xs.sort()
            for i in range(0, len(xs) - 1, 2):
                self.span(yy, int(xs[i] * SS), int(xs[i + 1] * SS),
                          color, alpha)

    def line(self, x1, y1, x2, y2, width, color, alpha=255):
        dx, dy = x2 - x1, y2 - y1
        length = math.hypot(dx, dy) or 1.0
        nx, ny = -dy / length * width / 2.0, dx / length * width / 2.0
        self.polygon([(x1 + nx, y1 + ny), (x2 + nx, y2 + ny),
                      (x2 - nx, y2 - ny), (x1 - nx, y1 - ny)], color, alpha)
        self.circle(x1, y1, width / 2.0, color, alpha)
        self.circle(x2, y2, width / 2.0, color, alpha)

    def ellipse_outline(self, cx, cy, rx, ry, width, color, alpha=255,
                        start=0.0, end=math.tau):
        steps = max(24, int(max(rx, ry) * 1.6))
        prev = None
        for i in range(steps + 1):
            a = start + (end - start) * i / steps
            p = (cx + rx * math.cos(a), cy + ry * math.sin(a))
            if prev is not None:
                self.line(prev[0], prev[1], p[0], p[1], width, color, alpha)
            prev = p

    def poly_outline(self, pts, width, color, alpha=255):
        for i in range(len(pts)):
            x1, y1 = pts[i]
            x2, y2 = pts[(i + 1) % len(pts)]
            self.line(x1, y1, x2, y2, width, color, alpha)


def draw_room(c):
    # Wall: gentle vertical gradient, warmer near the skirting board.
    for y in range(0, 452):
        c.rect(0, y, SIZE, 1, mix(CREAM, WALL_DARK, y / 452.0))
    # Picture rail and skirting board.
    c.rect(0, 118, SIZE, 6, (196, 154, 104))
    c.rect(0, 428, SIZE, 24, (236, 214, 178))
    c.rect(0, 428, SIZE, 4, (190, 150, 104))
    # Floorboards running away from the viewer.
    for y in range(452, SIZE):
        t = (y - 452) / (SIZE - 452)
        c.rect(0, y, SIZE, 1, mix((176, 118, 70), FLOOR_DARK, t))
    for i in range(-4, 13):
        c.line(512 + i * 46, 452, 512 + i * 150, SIZE, 3,
               FLOOR_DARK, 110)
    for y in (520, 612, 728, 872):
        c.line(0, y, SIZE, y, 3, FLOOR_DARK, 90)
    # Window on the left wall, the source of the noon light.
    c.rect(58, 58, 212, 300, (120, 84, 52))
    c.rect(72, 72, 184, 272, (255, 238, 188))
    c.rect(72, 72, 184, 120, (255, 248, 214))
    c.rect(158, 58, 12, 300, (120, 84, 52))
    c.rect(58, 196, 212, 12, (120, 84, 52))
    c.circle(118, 122, 30, (255, 214, 110))
    c.circle(118, 122, 44, (255, 224, 140), 90)
    # A plain framed picture, deliberately blank of any marks.
    c.rect(700, 84, 220, 150, (110, 76, 48))
    c.rect(714, 98, 192, 122, (232, 204, 158))
    c.ellipse(810, 190, 86, 34, (198, 146, 96))
    c.circle(762, 132, 22, (240, 190, 100))
    # Sofa back peeking in on the right, kept quiet and out of focus.
    c.ellipse(915, 348, 112, 34, (116, 138, 140))
    c.rect(806, 340, 218, 140, (96, 116, 118))
    c.rect(842, 380, 76, 92, (84, 104, 106))
    c.rect(930, 380, 76, 92, (84, 104, 106))
    c.line(880, 384, 880, 468, 4, (70, 90, 92), 180)
    c.line(968, 384, 968, 468, 4, (70, 90, 92), 180)
    # Floor lamp on the far left.
    c.line(330, 452, 330, 250, 7, (90, 70, 54))
    c.polygon([(292, 250), (368, 250), (348, 176), (312, 176)],
              (240, 196, 128))
    c.ellipse(330, 456, 42, 9, (90, 70, 54))


def draw_rug(c):
    outer = [(128, 512), (896, 512), (992, 968), (32, 968)]
    c.polygon(outer, RUG_DEEP)
    c.polygon([(150, 532), (874, 532), (958, 944), (66, 944)], RUG_GOLD)
    c.polygon([(172, 552), (852, 552), (926, 920), (98, 920)], RUG_RED)
    c.polygon([(212, 584), (812, 584), (882, 888), (142, 888)], RUG_TEAL)
    c.polygon([(238, 606), (786, 606), (848, 866), (176, 866)],
              (172, 66, 52))
    # Diamond pattern, squashed by perspective toward the back edge.
    for row, y in enumerate((640, 712, 796, 856)):
        spread = 62 + row * 16
        size = 20 + row * 6
        for x in range(250, 800, spread):
            cx = x + (spread // 2 if row % 2 else 0)
            if cx > 800:
                continue
            c.polygon([(cx, y - size), (cx + size * 1.5, y),
                       (cx, y + size), (cx - size * 1.5, y)],
                      RUG_GOLD, 150)
            c.circle(cx, y, 4 + row, RUG_TEAL, 180)
    # Border studs.
    for i in range(17):
        t = i / 16.0
        c.circle(150 + 724 * t, 532, 5, RUG_DEEP, 200)
        c.circle(66 + 892 * t, 944, 6, RUG_DEEP, 200)
    # Fringe along the front edge.
    for x in range(48, 984, 18):
        c.line(x, 966, x - 6, 992, 4, DUST, 220)
    # Deterministic fibre speckle so the rug does not look like plastic.
    seed = 1234567
    for _ in range(2600):
        seed = (seed * 1103515245 + 12345) & 0x7FFFFFFF
        x = 90 + seed % 844
        seed = (seed * 1103515245 + 12345) & 0x7FFFFFFF
        y = 560 + seed % 380
        c.circle(x, y, 1.6, DUST if seed % 3 else RUG_DEEP, 70)


def draw_light(c):
    # Shaft of noon sun falling from the window across the duel ground.
    c.polygon([(90, 90), (260, 90), (760, 900), (330, 940)],
              (255, 240, 190), 30)
    c.polygon([(130, 90), (220, 90), (640, 880), (420, 910)],
              (255, 246, 210), 24)
    # Bright pool where the rivals face each other.
    c.ellipse(512, 742, 430, 168, (255, 238, 196), 40)
    c.ellipse(512, 742, 300, 112, (255, 246, 216), 36)


def dust_puff(c, cx, cy, scale, alpha=150):
    for dx, dy, r in ((-26, 4, 20), (0, -6, 27), (28, 5, 19),
                      (-8, 12, 22), (16, 14, 16)):
        c.circle(cx + dx * scale, cy + dy * scale, r * scale, DUST, alpha)
    for dx, dy, r in ((-14, -2, 12), (12, 2, 11)):
        c.circle(cx + dx * scale, cy + dy * scale, r * scale, WHITE,
                  alpha // 2)


def draw_vacuum(c):
    cx, cy = 316, 664
    # Long shadow reaching toward the sock, like a drawn line in the dust.
    c.polygon([(cx - 120, cy + 84), (cx + 210, cy + 118),
               (cx + 300, cy + 96), (cx + 60, cy + 62)], INK, 74)
    c.ellipse(cx + 40, cy + 92, 230, 34, INK, 70)
    # Dust kicked up behind the wheels.
    dust_puff(c, cx - 196, cy + 74, 0.9, 130)
    dust_puff(c, cx - 150, cy + 96, 0.65, 110)
    # Main disc body: dark skirt, glossy top shell.
    c.ellipse(cx, cy + 34, 196, 92, (24, 32, 38))
    c.ellipse(cx, cy + 8, 196, 98, VAC_BODY)
    c.ellipse(cx, cy - 16, 182, 86, VAC_TOP)
    c.ellipse(cx - 26, cy - 34, 140, 58, (92, 126, 134))
    # Front bumper facing the opponent, with cliff-sensor windows.
    c.ellipse_outline(cx, cy + 6, 192, 94, 20, (30, 40, 46),
                      255, -0.72, 0.86)
    for a in (-0.48, -0.16, 0.18, 0.5):
        x = cx + 188 * math.cos(a)
        y = cy + 6 + 92 * math.sin(a)
        c.ellipse(x, y, 13, 8, (16, 22, 26))
        c.circle(x - 3, y - 2, 3, VAC_LIGHT, 200)
    # Lidar turret on top, tilted like a gunslinger's hat brim.
    c.ellipse(cx - 58, cy - 96, 74, 26, (30, 42, 48))
    c.ellipse(cx - 58, cy - 112, 58, 34, VAC_BODY)
    c.ellipse(cx - 58, cy - 128, 58, 20, VAC_TOP)
    c.rect(cx - 116, cy - 118, 116, 13, (18, 26, 30))
    c.circle(cx - 18, cy - 112, 7, AMBER)
    c.circle(cx - 18, cy - 112, 13, AMBER, 80)
    # Buttons and a dustbin seam on the shell.
    c.circle(cx + 66, cy - 66, 13, (30, 42, 48))
    c.circle(cx + 66, cy - 66, 6, VAC_LIGHT)
    c.circle(cx + 104, cy - 44, 10, (30, 42, 48))
    c.ellipse_outline(cx - 8, cy - 22, 150, 66, 4, (52, 76, 84),
                      180, 0.25, 2.7)
    # The narrowed sensor eye: one glowing amber slit, aimed right.
    c.ellipse(cx + 128, cy - 58, 42, 30, (22, 30, 34))
    c.ellipse(cx + 132, cy - 58, 30, 17, AMBER)
    c.ellipse(cx + 140, cy - 58, 13, 13, (60, 32, 8))
    c.circle(cx + 145, cy - 64, 5, WHITE)
    # Angry brow pressed down over the eye.
    c.line(cx + 88, cy - 96, cx + 168, cy - 76, 13, INK)
    # Side brush splayed like fingers hovering over a holster.
    hx, hy = cx + 168, cy + 88
    for ang in (-0.5, -0.18, 0.14, 0.46, 0.78, 1.08):
        x2 = hx + 76 * math.cos(ang)
        y2 = hy + 40 * math.sin(ang)
        c.line(hx, hy, x2, y2, 7, (244, 196, 84))
        c.circle(x2, y2, 5, (244, 196, 84))
    c.circle(hx, hy, 17, (30, 42, 48))
    c.circle(hx, hy, 8, AMBER)
    # Wheel hint and underside shadow gap.
    c.ellipse(cx - 96, cy + 96, 44, 16, (16, 20, 24))
    c.ellipse(cx + 92, cy + 100, 40, 14, (16, 20, 24))


def draw_sock(c):
    # Long shadow reaching back toward the vacuum.
    c.polygon([(700, 800), (452, 846), (470, 818), (690, 772)], INK, 74)
    c.ellipse(706, 806, 150, 28, INK, 70)
    # Body leaning defiantly toward its rival: cuff up, toe planted left.
    body = [(664, 402), (756, 388), (772, 560), (784, 660),
            (762, 736), (706, 778), (606, 792), (562, 772),
            (560, 736), (606, 708), (642, 668), (652, 540)]
    c.polygon(body, SOCK)
    # Lumpy stuffing bumps, kept mostly inside the silhouette.
    for x, y, r in ((676, 478, 20), (748, 512, 18), (758, 622, 20),
                    (660, 696, 18), (706, 430, 24)):
        c.circle(x, y, r, SOCK)
    # Soft shading down the right side and under the heel.
    c.polygon([(724, 396), (756, 388), (772, 560), (786, 664),
               (760, 742), (716, 762), (730, 560)], SOCK_SHADE, 170)
    c.ellipse(640, 748, 72, 30, SOCK_SHADE, 150)
    # Heel pouch bulging toward the vacuum.
    c.ellipse(648, 672, 34, 46, SOCK)
    c.ellipse_outline(648, 672, 34, 46, 5, SOCK_SHADE, 220, 1.2, 4.4)
    # Toe cap, planted and pointing at the enemy.
    c.ellipse(588, 762, 38, 27, SOCK_RED)
    c.ellipse_outline(588, 762, 38, 27, 5, (150, 38, 34), 255, 1.4, 4.9)
    # Striped cuff at the top, slightly flopped.
    cuff = [(656, 402), (764, 386), (768, 452), (660, 468)]
    c.polygon(cuff, SOCK_BLUE)
    c.polygon([(658, 424), (766, 408), (767, 430), (659, 446)], SOCK_RED)
    c.polygon([(659, 446), (767, 430), (768, 452), (660, 468)], WHITE)
    for x in range(676, 756, 16):
        top = 404 - (x - 656) * 16 // 108
        c.line(x, top, x + 2, top + 58, 4, (36, 62, 104), 140)
    c.poly_outline(body, 6, (150, 142, 122), 200)
    # Knit rows across the leg.
    for y in range(500, 700, 26):
        c.line(660, y, 768, y - 12, 3, SOCK_SHADE, 110)
    # Two narrowed eyes under the cuff, staring the vacuum down.
    c.ellipse(684, 512, 17, 12, WHITE)
    c.ellipse(726, 506, 17, 12, WHITE)
    c.circle(676, 512, 6, INK)
    c.circle(718, 506, 6, INK)
    c.line(662, 488, 702, 500, 9, INK)
    c.line(748, 478, 708, 494, 9, INK)
    # Gritted mouth: a short wavy seam.
    pts = [(676 + i * 9, 556 + (6 if i % 2 else -4)) for i in range(7)]
    for i in range(len(pts) - 1):
        c.line(pts[i][0], pts[i][1], pts[i + 1][0], pts[i + 1][1],
               6, (120, 96, 84))
    # Dust at its planted toe, and one nervous sweat drop.
    dust_puff(c, 580, 796, 0.55, 120)
    c.polygon([(792, 452), (806, 486), (778, 486)], (140, 196, 230))
    c.circle(792, 488, 14, (140, 196, 230))
    c.circle(787, 482, 5, WHITE, 220)


def draw_tumbleweed(c):
    cx, cy = 514, 862
    c.ellipse(cx + 8, cy + 40, 64, 13, INK, 80)
    # Tangled dry fibres: many short arcs in dusty browns.
    seed = 987654
    for _ in range(90):
        seed = (seed * 1103515245 + 12345) & 0x7FFFFFFF
        a = (seed % 628) / 100.0
        seed = (seed * 1103515245 + 12345) & 0x7FFFFFFF
        r = 14 + seed % 34
        x1 = cx + r * math.cos(a)
        y1 = cy + r * 0.82 * math.sin(a)
        x2 = cx + (r + 16) * math.cos(a + 0.7)
        y2 = cy + (r + 16) * 0.82 * math.sin(a + 0.7)
        tone = (176, 140, 92) if seed % 3 else (140, 108, 70)
        c.line(x1, y1, x2, y2, 4, tone, 220)
    c.circle(cx, cy, 10, (150, 116, 76), 200)


def draw_battle_scars(c):
    """Small storytelling details: scuffs, a patch, and kicked-up grit."""
    # Scuff arcs on the vacuum shell from earlier duels with furniture.
    for rx, ry, a0, a1 in ((150, 62, 2.4, 3.4), (120, 48, 2.7, 3.8),
                           (168, 74, 0.4, 1.1)):
        c.ellipse_outline(308, 642, rx, ry, 4, VAC_LIGHT, 110, a0, a1)
    # A stitched patch on the sock: proof it has survived many wash days.
    c.polygon([(700, 616), (748, 608), (752, 652), (704, 660)],
              (214, 176, 110))
    for i in range(5):
        x = 706 + i * 10
        c.line(x, 614 - i, x + 6, 626 - i, 3, (120, 84, 52))
        c.line(x + 2, 648 - i, x + 8, 660 - i, 3, (120, 84, 52))
    # Grit sprayed along the line between the two shadows.
    seed = 13579
    for _ in range(160):
        seed = (seed * 1103515245 + 12345) & 0x7FFFFFFF
        x = 380 + seed % 320
        seed = (seed * 1103515245 + 12345) & 0x7FFFFFFF
        y = 800 + seed % 46
        c.circle(x, y, 2.0, DUST if seed % 2 else INK, 110)
    # Charging dock abandoned in the back corner, its cable trailing off.
    c.ellipse(72, 404, 38, 16, (74, 88, 94))
    c.rect(34, 404, 76, 52, (52, 62, 68))
    c.rect(48, 416, 48, 9, AMBER, 200)
    c.line(110, 448, 178, 468, 5, INK, 150)
    c.line(178, 468, 232, 458, 5, INK, 150)


def draw_tension(c):
    # Motion ticks: the vacuum trembles, the sock does not blink.
    for x, y, dx, dy in ((104, 586, -26, -12), (94, 648, -30, 0),
                         (104, 712, -26, 12)):
        c.line(x, y, x + dx, y + dy, 7, INK, 140)
    # A glint halfway between the two stares.
    gx, gy = 548, 592
    c.polygon([(gx, gy - 34), (gx + 9, gy - 9), (gx + 34, gy),
               (gx + 9, gy + 9), (gx, gy + 34), (gx - 9, gy + 9),
               (gx - 34, gy), (gx - 9, gy - 9)], WHITE, 235)
    c.circle(gx, gy, 7, (255, 226, 150))
    # Drifting dust motes in the sun shaft.
    seed = 24680
    for _ in range(120):
        seed = (seed * 1103515245 + 12345) & 0x7FFFFFFF
        x = 180 + seed % 560
        seed = (seed * 1103515245 + 12345) & 0x7FFFFFFF
        y = 160 + seed % 640
        c.circle(x, y, 2.2, WHITE, 90)


def draw_rim_light(c):
    """Noon highlights that separate both rivals from the rug."""
    # Bright rim along the vacuum's sunlit upper edge.
    c.ellipse_outline(316, 648, 188, 90, 5, (214, 238, 238), 95,
                      3.6, 5.3)
    c.ellipse_outline(258, 552, 56, 20, 5, WHITE, 110, 3.6, 5.4)
    # Warm edge down the sock's lit side and across its cuff.
    c.line(664, 420, 654, 640, 7, (255, 246, 224), 190)
    c.line(656, 404, 764, 388, 7, (255, 246, 224), 170)
    c.ellipse_outline(588, 762, 38, 27, 5, (255, 210, 190), 140,
                      2.6, 4.2)
    # A faint pool-of-light ring on the rug, like a duel circle.
    c.ellipse_outline(512, 768, 420, 138, 3, (255, 240, 200), 42,
                      0.2, math.pi - 0.2)
    # Lens sparkle on the lidar glass.
    c.circle(282, 540, 5, WHITE, 230)
    c.line(282, 524, 282, 556, 3, WHITE, 160)
    c.line(266, 540, 298, 540, 3, WHITE, 160)


def vignette(c):
    # Cinematic darkening toward the corners, in soft steps.
    for cx, cy in ((0, 0), (SIZE, 0), (0, SIZE), (SIZE, SIZE)):
        for r, alpha in ((420, 7), (330, 9), (250, 11), (180, 13)):
            c.ellipse(cx, cy, r, r, (30, 18, 12), alpha)


def render():
    c = Canvas()
    draw_room(c)
    draw_rug(c)
    draw_light(c)
    draw_vacuum(c)
    draw_sock(c)
    draw_tumbleweed(c)
    draw_battle_scars(c)
    draw_tension(c)
    draw_rim_light(c)
    vignette(c)
    return c


def downsample(c):
    """Average each 2x2 supersampled block into one final pixel."""
    out = bytearray(SIZE * SIZE * 3)
    px = c.px
    row = W * 3
    for y in range(SIZE):
        src = (2 * y) * row
        dst = y * SIZE * 3
        for x in range(SIZE):
            i = src + x * 6
            j = dst + x * 3
            out[j] = (px[i] + px[i + 3] + px[i + row] +
                      px[i + row + 3]) >> 2
            out[j + 1] = (px[i + 1] + px[i + 4] + px[i + row + 1] +
                          px[i + row + 4]) >> 2
            out[j + 2] = (px[i + 2] + px[i + 5] + px[i + row + 2] +
                          px[i + row + 5]) >> 2
    return out


def png_bytes(rgb):
    raw = bytearray()
    stride = SIZE * 3
    for y in range(SIZE):
        raw.append(0)
        raw += rgb[y * stride:(y + 1) * stride]

    def chunk(tag, data):
        body = tag + data
        return (struct.pack(">I", len(data)) + body +
                struct.pack(">I", zlib.crc32(body) & 0xFFFFFFFF))

    ihdr = struct.pack(">IIBBBBB", SIZE, SIZE, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) +
            chunk(b"IDAT", zlib.compress(bytes(raw), 9)) +
            chunk(b"IEND", b""))


def main():
    data = png_bytes(downsample(render()))
    out_dir = "/output"
    try:
        os.makedirs(out_dir, exist_ok=True)
        path = os.path.join(out_dir, "entry.png")
        with open(path, "wb") as fh:
            fh.write(data)
    except OSError:
        path = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                            "entry.png")
        with open(path, "wb") as fh:
            fh.write(data)
    print("%s %d bytes %dx%d" % (path, len(data), SIZE, SIZE))


if __name__ == "__main__":
    main()
