#!/usr/bin/env python3
"""Corgi Astronaut Slurping Ramen in Zero Gravity.

A deterministic, dependency-free raster illustration.  The scene is drawn
at twice the final resolution with simple shape primitives (ellipses,
polygons, capsules and bezier strokes) and box-downsampled, which gives
clean anti-aliased edges without any imaging library.  Output is a
1024x1024 PNG written to /output/entry.png (or ./entry.png locally).
"""
import math
import os
import random
import struct
import zlib

S = 2                      # supersample factor
W = 1024 * S
H = 1024 * S
px = bytearray(W * H * 3)


def _set(x, y, c, a=255):
    if 0 <= x < W and 0 <= y < H:
        i = (y * W + x) * 3
        if a >= 255:
            px[i], px[i + 1], px[i + 2] = c
        elif a > 0:
            ia = 255 - a
            px[i] = (c[0] * a + px[i] * ia) // 255
            px[i + 1] = (c[1] * a + px[i + 1] * ia) // 255
            px[i + 2] = (c[2] * a + px[i + 2] * ia) // 255


def ellipse(cx, cy, rx, ry, c, a=255, clip=None):
    cx, cy, rx, ry = cx * S, cy * S, rx * S, ry * S
    x0, x1 = int(cx - rx), int(cx + rx)
    y0, y1 = int(cy - ry), int(cy + ry)
    for y in range(max(0, y0), min(H, y1 + 1)):
        dy = (y - cy) / ry
        if dy * dy > 1:
            continue
        span = rx * math.sqrt(1 - dy * dy)
        xa, xb = int(cx - span), int(cx + span)
        for x in range(max(0, xa), min(W, xb + 1)):
            if clip is not None:
                ccx, ccy, cr = clip[0] * S, clip[1] * S, clip[2] * S
                if (x - ccx) ** 2 + (y - ccy) ** 2 > cr * cr:
                    continue
            _set(x, y, c, a)


def ring(cx, cy, r, wdt, c, a=255, a0=0.0, a1=360.0):
    cx, cy, r, wdt = cx * S, cy * S, r * S, wdt * S
    ro = r + wdt / 2
    for y in range(max(0, int(cy - ro)), min(H, int(cy + ro) + 1)):
        for x in range(max(0, int(cx - ro)), min(W, int(cx + ro) + 1)):
            d = math.hypot(x - cx, y - cy)
            if abs(d - r) <= wdt / 2:
                if a1 - a0 < 360:
                    ang = math.degrees(math.atan2(y - cy, x - cx)) % 360
                    lo, hi = a0 % 360, a1 % 360
                    inside = lo <= ang <= hi if lo <= hi else (ang >= lo or ang <= hi)
                    if not inside:
                        continue
                _set(x, y, c, a)


def polygon(pts, c, a=255):
    pts = [(x * S, y * S) for x, y in pts]
    ys = [p[1] for p in pts]
    for y in range(max(0, int(min(ys))), min(H, int(max(ys)) + 1)):
        nodes = []
        n = len(pts)
        for i in range(n):
            x1, y1 = pts[i]
            x2, y2 = pts[(i + 1) % n]
            if (y1 <= y < y2) or (y2 <= y < y1):
                nodes.append(x1 + (y - y1) * (x2 - x1) / (y2 - y1))
        nodes.sort()
        for i in range(0, len(nodes) - 1, 2):
            for x in range(max(0, int(nodes[i])), min(W, int(nodes[i + 1]) + 1)):
                _set(x, y, c, a)


def capsule(x1, y1, x2, y2, wdt, c, a=255):
    """Thick round-ended line."""
    x1, y1, x2, y2, wdt = x1 * S, y1 * S, x2 * S, y2 * S, wdt * S
    r = wdt / 2
    dx, dy = x2 - x1, y2 - y1
    ln2 = dx * dx + dy * dy or 1
    for y in range(max(0, int(min(y1, y2) - r)), min(H, int(max(y1, y2) + r) + 1)):
        for x in range(max(0, int(min(x1, x2) - r)), min(W, int(max(x1, x2) + r) + 1)):
            t = max(0.0, min(1.0, ((x - x1) * dx + (y - y1) * dy) / ln2))
            if math.hypot(x - (x1 + t * dx), y - (y1 + t * dy)) <= r:
                _set(x, y, c, a)


def bezier(p0, p1, p2, p3, wdt, c, a=255):
    steps = 90
    prev = p0
    for i in range(1, steps + 1):
        t = i / steps
        u = 1 - t
        x = u**3 * p0[0] + 3 * u * u * t * p1[0] + 3 * u * t * t * p2[0] + t**3 * p3[0]
        y = u**3 * p0[1] + 3 * u * u * t * p1[1] + 3 * u * t * t * p2[1] + t**3 * p3[1]
        capsule(prev[0], prev[1], x, y, wdt, c, a)
        prev = (x, y)


def rrect(x, y, w, h, r, c, a=255):
    polygon([(x + r, y), (x + w - r, y), (x + w, y + r), (x + w, y + h - r),
             (x + w - r, y + h), (x + r, y + h), (x, y + h - r), (x, y + r)], c, a)
    for cx, cy in ((x + r, y + r), (x + w - r, y + r), (x + r, y + h - r), (x + w - r, y + h - r)):
        ellipse(cx, cy, r, r, c, a)


FONT = {
    'S': ["01110", "10001", "10000", "01110", "00001", "10001", "01110"],
    'L': ["10000", "10000", "10000", "10000", "10000", "10000", "11111"],
    'U': ["10001", "10001", "10001", "10001", "10001", "10001", "01110"],
    'R': ["11110", "10001", "10001", "11110", "10100", "10010", "10001"],
    'P': ["11110", "10001", "10001", "11110", "10000", "10000", "10000"],
    '!': ["00100", "00100", "00100", "00100", "00100", "00000", "00100"],
    'A': ["01110", "10001", "10001", "11111", "10001", "10001", "10001"],
    'M': ["10001", "11011", "10101", "10101", "10001", "10001", "10001"],
    'E': ["11111", "10000", "10000", "11110", "10000", "10000", "11111"],
    'N': ["10001", "11001", "10101", "10011", "10001", "10001", "10001"],
    'O': ["01110", "10001", "10001", "10001", "10001", "10001", "01110"],
    'G': ["01110", "10001", "10000", "10111", "10001", "10001", "01111"],
    'Z': ["11111", "00001", "00010", "00100", "01000", "10000", "11111"],
    '-': ["00000", "00000", "00000", "01110", "00000", "00000", "00000"],
    ' ': ["00000"] * 7,
}


def text(x, y, s, scale, c):
    for ch in s:
        glyph = FONT[ch]
        for gy, row in enumerate(glyph):
            for gx, bit in enumerate(row):
                if bit == '1':
                    rrect(x + gx * scale, y + gy * scale, scale * 1.02, scale * 1.02,
                          scale * 0.22, c)
        x += scale * 6.2


# ---------------------------------------------------------------- palette
INK = (38, 32, 54)
WALL_T, WALL_B = (30, 46, 78), (13, 20, 40)
METAL, METAL_D, METAL_L = (92, 108, 140), (52, 64, 92), (168, 186, 214)
SUIT, SUIT_SH = (244, 247, 252), (196, 208, 228)
ORANGE, ORANGE_D, CREAM = (232, 148, 74), (196, 108, 44), (255, 243, 224)
PINK, BLUSH = (244, 154, 168), (250, 160, 140)
RED, TEAL, YELLOW = (224, 74, 62), (46, 178, 170), (250, 196, 64)
NOODLE, NOODLE_D, BROTH = (252, 214, 120), (224, 168, 72), (246, 178, 84)
EARTH, LAND, LAND2 = (56, 132, 214), (86, 186, 110), (238, 206, 130)


def background():
    for y in range(H):
        t = y / H
        c = tuple(int(WALL_T[i] + (WALL_B[i] - WALL_T[i]) * t) for i in range(3))
        row = bytes(c) * W
        px[y * W * 3:(y + 1) * W * 3] = row
    # cabin wall panels
    for x in (128, 896):
        capsule(x, 0, x, 1024, 3, (255, 255, 255), 22)
    capsule(0, 880, 1024, 880, 3, (255, 255, 255), 22)
    for x in range(48, 1024, 96):
        ellipse(x, 908, 5, 5, METAL_L, 90)
    # soft warm glow behind the corgi (concentric, fading out)
    for r in range(470, 170, -24):
        ellipse(430, 520, r, r, (255, 196, 120), 4)


def window():
    cx, cy, r = 716, 332, 300
    ellipse(cx + 10, cy + 16, r + 26, r + 26, (0, 0, 0), 90)      # drop shadow
    ellipse(cx, cy, r + 26, r + 26, METAL_D)
    ellipse(cx, cy, r + 14, r + 14, METAL)
    # space inside
    ellipse(cx, cy, r, r, (8, 14, 38))
    rng = random.Random(561)
    for _ in range(150):
        ang, rad = rng.uniform(0, 6.283), r * math.sqrt(rng.uniform(0, 1))
        x, y = cx + rad * math.cos(ang), cy + rad * math.sin(ang)
        ellipse(x, y, rng.uniform(0.8, 2.4), rng.uniform(0.8, 2.4),
                (255, 255, 255), rng.randint(90, 255))
    # Earth filling the lower window
    clip = (cx, cy, r)
    ellipse(cx - 30, cy + 330, 400, 400, EARTH, clip=clip)
    # irregular continents: clusters of overlapping blobs, not ovals
    for (ex, ey, er, col) in [
            (540, 480, 62, LAND), (600, 452, 48, LAND), (640, 500, 55, LAND),
            (580, 530, 44, LAND2), (700, 560, 66, LAND), (770, 530, 50, LAND),
            (740, 610, 58, LAND2), (850, 480, 54, LAND2), (900, 530, 46, LAND),
            (860, 600, 60, LAND), (510, 590, 42, LAND), (660, 650, 52, LAND)]:
        ellipse(ex, ey, er, er * 0.72, col, clip=clip)
    for (ex, ey, erx, ery) in [(580, 438, 84, 18), (770, 492, 104, 20),
                               (660, 572, 118, 22), (880, 556, 76, 17),
                               (540, 636, 90, 18), (820, 648, 96, 18)]:
        ellipse(ex, ey, erx, ery, (255, 255, 255), 120, clip=clip)
    ellipse(cx + 190, cy + 330, 400, 400, (6, 20, 60), 90, clip=clip)  # terminator
    ring(cx - 30, cy + 330, 400, 10, (150, 215, 255), 160, 180, 360)   # atmosphere
    # moon + a tiny satellite
    ellipse(884, 150, 34, 34, (226, 232, 242))
    ellipse(872, 140, 8, 8, (196, 204, 218))
    ellipse(896, 164, 6, 6, (196, 204, 218))
    rrect(524, 132, 48, 28, 4, (38, 110, 170))
    rrect(608, 132, 48, 28, 4, (38, 110, 170))
    capsule(548, 132, 548, 160, 3, METAL_L)
    capsule(632, 132, 632, 160, 3, METAL_L)
    rrect(572, 136, 36, 22, 6, METAL_L)
    ellipse(590, 147, 7, 7, YELLOW)
    # glass sheen + frame details
    polygon([(590, 84), (648, 74), (520, 430), (478, 414)], (255, 255, 255), 18)
    ring(cx, cy, r + 7, 7, METAL_L)
    ring(cx, cy, r - 4, 5, (20, 28, 50))
    for i in range(14):
        ang = i / 14 * 6.283
        x, y = cx + (r + 19) * math.cos(ang), cy + (r + 19) * math.sin(ang)
        ellipse(x, y, 7, 7, METAL_L)
        ellipse(x - 2, y - 2, 2.5, 2.5, (255, 255, 255))


def control_panel():
    rrect(36, 742, 168, 118, 18, METAL_D)
    rrect(48, 754, 144, 94, 12, (24, 34, 58))
    for i, col in enumerate((RED, YELLOW, TEAL, TEAL)):
        ellipse(76 + i * 36, 786, 11, 11, col)
        ellipse(72 + i * 36, 782, 4, 4, (255, 255, 255), 200)
    for i in range(3):
        capsule(66, 820 + i * 14, 66 + 60 + (i * 37) % 50, 820 + i * 14, 6, TEAL, 170)


def corgi():
    # backpack with twin tanks, peeking out behind the suit
    rrect(196, 470, 120, 230, 34, TEAL)
    rrect(196, 470, 120, 230, 34, (0, 0, 0), 0)
    ellipse(232, 500, 26, 60, METAL_L)
    ellipse(282, 500, 26, 60, METAL_L)
    capsule(256, 470, 256, 700, 5, (20, 90, 90), 120)
    # stubby legs kicking in zero gravity (outline pass, then suit)
    for (x1, y1, x2, y2) in ((360, 740, 282, 842), (512, 748, 592, 838)):
        capsule(x1, y1, x2, y2, 96, INK)
        capsule(x1, y1, x2, y2, 82, SUIT)
        capsule(x1, y1 + 26, x2, y2 + 18, 82, SUIT_SH, 90)
    for (bx, by, ang) in ((268, 856, -0.5), (606, 850, 0.5)):
        ellipse(bx, by, 52, 36, INK)
        ellipse(bx, by - 4, 46, 31, RED)
        ellipse(bx - 14, by - 16, 18, 10, (255, 255, 255), 150)
    # tail nub
    ellipse(232, 668, 42, 36, ORANGE)
    ellipse(222, 658, 24, 20, CREAM)
    # body suit
    ellipse(438, 622, 218, 188, INK)
    ellipse(438, 616, 208, 178, SUIT)
    ellipse(438, 690, 190, 120, SUIT_SH, 110)
    ellipse(438, 640, 128, 118, (255, 255, 255))
    # suit stripes + chest control pack
    capsule(300, 540, 576, 540, 16, RED, 220)
    rrect(382, 576, 112, 88, 16, METAL_D)
    rrect(390, 584, 96, 72, 12, (238, 244, 252))
    for i, col in enumerate((RED, YELLOW, TEAL)):
        ellipse(412 + i * 28, 606, 10, 10, col)
    capsule(404, 634, 472, 634, 8, METAL)
    capsule(404, 648, 448, 648, 8, TEAL)
    # mission patch
    ellipse(330, 600, 30, 30, YELLOW)
    ellipse(330, 600, 24, 24, (38, 70, 140))
    ellipse(330, 606, 13, 13, EARTH)
    ellipse(326, 602, 6, 4, LAND)
    # left arm waving
    capsule(268, 560, 176, 452, 92, INK)
    capsule(268, 560, 176, 452, 78, SUIT)
    ellipse(166, 438, 44, 44, INK)
    ellipse(166, 434, 38, 38, ORANGE)
    for dx in (-22, 0, 22):
        capsule(166 + dx, 410, 166 + dx * 1.3, 380, 17, ORANGE)
        ellipse(166 + dx * 1.3, 378, 10, 10, CREAM)
    # right arm reaching for the chopsticks
    capsule(596, 580, 668, 640, 92, INK)
    capsule(596, 580, 668, 640, 78, SUIT)
    # head inside the helmet bubble
    ellipse(438, 372, 196, 196, (170, 220, 255), 60)
    # ears: one up, one folded against the glass (the comedy)
    polygon([(332, 332), (322, 196), (404, 264)], INK)
    polygon([(336, 324), (330, 216), (394, 270)], ORANGE)
    polygon([(342, 302), (338, 240), (378, 274)], PINK)
    polygon([(518, 284), (600, 212), (618, 302), (554, 348)], INK)
    polygon([(522, 290), (590, 230), (604, 296), (550, 338)], ORANGE)
    polygon([(538, 298), (582, 252), (590, 292), (554, 322)], PINK)
    # face
    ellipse(438, 392, 158, 136, INK)
    ellipse(438, 386, 150, 128, ORANGE)
    ellipse(438, 330, 52, 74, CREAM)                    # forehead blaze
    ellipse(438, 452, 104, 72, CREAM)                   # muzzle
    ellipse(352, 452, 34, 22, BLUSH, 150)
    ellipse(524, 452, 34, 22, BLUSH, 150)
    # eyes glancing down-right at the noodles
    for ex in (376, 500):
        ellipse(ex, 392, 27, 32, (255, 255, 255))
        ellipse(ex + 9, 400, 16, 19, INK)
        ellipse(ex + 14, 392, 6, 6, (255, 255, 255))
    bezier((346, 348), (362, 328), (388, 326), (402, 342), 11, ORANGE_D)
    bezier((474, 342), (488, 326), (514, 328), (530, 348), 11, ORANGE_D)
    # nose + open slurping mouth
    ellipse(438, 436, 30, 21, INK)
    ellipse(428, 429, 10, 6, (255, 255, 255), 170)
    ellipse(438, 488, 56, 38, (120, 44, 48))
    ellipse(438, 468, 60, 24, CREAM)                    # upper lip line -> smile
    ellipse(452, 506, 34, 19, PINK)                     # tongue lolling sideways
    capsule(452, 506, 452, 522, 5, (214, 110, 128))
    ellipse(438, 434, 30, 21, INK)                      # nose back on top
    ellipse(428, 427, 10, 6, (255, 255, 255), 170)
    for fx in (392, 484):                               # freckles
        for dx, dy in ((0, 0), (16, 8), (-14, 10)):
            ellipse(fx + dx, 462 + dy, 3.5, 3.5, ORANGE_D, 160)
    # helmet rim + collar + glass highlight
    ring(438, 372, 196, 13, METAL_L)
    ring(438, 372, 196, 5, (255, 255, 255), 200, 130, 250)
    ellipse(438, 574, 104, 24, METAL)
    ellipse(438, 567, 104, 20, METAL_L)
    ring(438, 372, 178, 16, (255, 255, 255), 90, 150, 235)
    ellipse(330, 262, 26, 13, (255, 255, 255), 170)


def ramen():
    cx, cy = 742, 716
    # escaping zero-gravity noodle loops (behind cup rim, above all else later)
    for wdt, col in ((13, NOODLE_D), (8, NOODLE)):
        bezier((700, 650), (618, 566), (742, 528), (676, 452), wdt, col)
        bezier((676, 452), (646, 416), (700, 392), (724, 424), wdt, col)
        bezier((790, 646), (884, 574), (792, 496), (866, 440), wdt, col)
        bezier((866, 440), (900, 412), (862, 384), (838, 412), wdt, col)
    # cup body
    polygon([(cx - 118, cy - 58), (cx + 118, cy - 58), (cx + 88, cy + 128),
             (cx - 88, cy + 128)], INK)
    polygon([(cx - 110, cy - 58), (cx + 110, cy - 58), (cx + 81, cy + 120),
             (cx - 81, cy + 120)], RED)
    polygon([(cx - 104, cy + 6), (cx + 104, cy + 6), (cx + 96, cy + 62),
             (cx - 96, cy + 62)], CREAM)
    text(cx - 62, cy + 16, "RAMEN", 4.2, RED)
    ellipse(cx, cy + 96, 30, 18, YELLOW)
    ellipse(cx, cy + 92, 30, 15, CREAM)
    # broth surface + toppings
    ellipse(cx, cy - 58, 118, 34, INK)
    ellipse(cx, cy - 60, 110, 30, BROTH)
    for i in range(7):
        ang = i / 7 * 6.283
        ellipse(cx + 62 * math.cos(ang), cy - 62 + 15 * math.sin(ang),
                30, 11, NOODLE)
    ellipse(cx - 58, cy - 68, 30, 17, (255, 255, 255))       # egg white
    ellipse(cx - 58, cy - 70, 15, 10, YELLOW)                # yolk
    ellipse(cx + 62, cy - 66, 24, 15, (255, 255, 255))       # narutomaki
    ring(cx + 62, cy - 66, 9, 6, PINK)
    rng = random.Random(42)
    for _ in range(16):                                      # spring onions
        ellipse(cx + rng.uniform(-92, 92), cy - 62 + rng.uniform(-16, 16),
                5, 3.5, (84, 190, 96))
    # chopsticks from the paw, lifting a noodle bundle
    capsule(676, 632, 828, 560, 13, (120, 74, 40))
    capsule(684, 656, 836, 592, 13, (146, 92, 50))
    for i in range(5):
        x = 800 + i * 9
        bezier((x, 578 + i * 3), (x - 16, 620), (x + 14, 640), (x - 4, 664),
               7, NOODLE_D)
        bezier((x, 578 + i * 3), (x - 16, 620), (x + 14, 640), (x - 4, 664),
               4.5, NOODLE)
    # paw gripping the sticks
    ellipse(678, 644, 42, 42, INK)
    ellipse(678, 640, 36, 36, ORANGE)
    for dx in (-18, 2, 20):
        ellipse(678 + dx, 618, 11, 13, CREAM)
    # the hero strand: cup -> looping through the air -> mouth
    bezier((690, 648), (600, 600), (560, 520), (492, 500), 14, NOODLE_D)
    bezier((690, 648), (600, 600), (560, 520), (492, 500), 9, NOODLE)
    bezier((492, 500), (472, 494), (458, 492), (446, 490), 9, NOODLE)
    # steam wisps curling up in zero gravity, ending in a tiny heart
    for (sx, ph) in ((706, 0), (742, 18), (778, -14)):
        bezier((sx, 620), (sx - 26, 566), (sx + 30, 524), (sx + ph, 472),
               9, (255, 255, 255), 70)
        bezier((sx, 620), (sx - 26, 566), (sx + 30, 524), (sx + ph, 472),
               4, (255, 255, 255), 110)
    ellipse(730, 446, 13, 13, PINK, 220)
    ellipse(756, 446, 13, 13, PINK, 220)
    polygon([(719, 452), (767, 452), (743, 486)], PINK, 220)
    # floating broth droplets + a runaway narutomaki + onion rings
    for (dx, dy, dr) in ((612, 452, 13), (656, 402, 9), (872, 640, 11),
                         (906, 560, 8), (580, 700, 10), (640, 770, 8)):
        ellipse(dx, dy, dr, dr, BROTH)
        ellipse(dx - dr * 0.35, dy - dr * 0.35, dr * 0.35, dr * 0.35,
                (255, 255, 255), 210)
    ellipse(884, 372, 30, 30, (255, 255, 255))
    ring(884, 372, 17, 9, PINK)
    ring(884, 372, 6, 6, PINK)
    for (dx, dy) in ((560, 330), (924, 716), (636, 262)):
        ring(dx, dy, 11, 6, (84, 190, 96))


def speech():
    ellipse(196, 150, 132, 74, INK)
    ellipse(196, 146, 124, 67, (255, 255, 255))
    polygon([(268, 196), (330, 252), (238, 208)], (255, 255, 255))
    text(112, 122, "SLURP!", 7.5, RED)


def sparkles():
    # drifting paw-print trail across the cabin wall
    for (x, y) in ((150, 668), (196, 714), (150, 762)):
        ellipse(x, y, 13, 10, (255, 255, 255), 46)
        for dx in (-14, -5, 5, 14):
            ellipse(x + dx, y - 14, 4.5, 6, (255, 255, 255), 46)
    for (x, y, r) in ((96, 330, 16), (948, 250, 13), (880, 872, 15),
                      (120, 560, 11), (952, 452, 10), (64, 128, 10)):
        polygon([(x, y - r), (x + r * 0.28, y - r * 0.28), (x + r, y),
                 (x + r * 0.28, y + r * 0.28), (x, y + r),
                 (x - r * 0.28, y + r * 0.28), (x - r, y),
                 (x - r * 0.28, y - r * 0.28)], YELLOW, 220)


def main():
    background()
    window()
    control_panel()
    corgi()
    ramen()
    speech()
    sparkles()
    # box downsample 2048 -> 1024
    out = bytearray(1024 * 1024 * 3)
    for y in range(1024):
        r0 = (2 * y) * W * 3
        r1 = (2 * y + 1) * W * 3
        o = y * 1024 * 3
        for x in range(1024):
            i0 = r0 + 6 * x
            i1 = r1 + 6 * x
            j = o + 3 * x
            out[j] = (px[i0] + px[i0 + 3] + px[i1] + px[i1 + 3]) >> 2
            out[j + 1] = (px[i0 + 1] + px[i0 + 4] + px[i1 + 1] + px[i1 + 4]) >> 2
            out[j + 2] = (px[i0 + 2] + px[i0 + 5] + px[i1 + 2] + px[i1 + 5]) >> 2
    raw = b"".join(b"\x00" + bytes(out[y * 3072:(y + 1) * 3072]) for y in range(1024))

    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data
                + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", 1024, 1024, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(raw, 9))
           + chunk(b"IEND", b""))
    dest = "/output/entry.png" if os.path.isdir("/output") else "entry.png"
    with open(dest, "wb") as fh:
        fh.write(png)
    print(f"wrote {dest}: {len(png)} bytes, 1024x1024")


if __name__ == "__main__":
    main()
