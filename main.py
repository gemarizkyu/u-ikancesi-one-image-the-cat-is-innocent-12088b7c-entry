#!/usr/bin/env python3
"""One Image: The Cat Is Innocent.

A flat-shape picture drawn with nothing but the Python standard library:
a saintly orange cat sits in perfect, haloed calm while a trail of blue
pawprints runs from a tipped paint can straight to its one blue paw.

The scene is rendered at twice the final size and box-downsampled, which
gives clean anti-aliased edges without any imaging library.  Everything is
deterministic: no clock, no randomness, no network, no model calls.
"""

import math
import os
import struct
import zlib

SIZE = 1024          # final image is SIZE x SIZE (the gate allows 1024x1024)
SS = 2               # supersampling factor while drawing
W = SIZE * SS


def rgb(hex_color):
    """'#rrggbb' -> (r, g, b)."""
    h = hex_color.lstrip("#")
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))


# Palette: warm room, orange cat, one loud blue for the evidence.
WALL = rgb("#f3e5c3")
WALL_DOT = rgb("#e9d5a8")
GLOW = rgb("#fbeec0")
FLOOR = rgb("#d99a63")
FLOOR_LINE = rgb("#c4834e")
BASEBOARD = rgb("#fff6e0")
RUG = rgb("#c96f5a")
RUG_EDGE = rgb("#e8a58c")
INK = rgb("#5b3a29")
CAT = rgb("#f59a3c")
CAT_DARK = rgb("#dd7c22")
CAT_CREAM = rgb("#fff1d6")
PINK = rgb("#f6a8b8")
NOSE = rgb("#e56b7f")
HALO = rgb("#f7c948")
HALO_DARK = rgb("#e0a81e")
PAINT = rgb("#1d6fe0")
PAINT_DARK = rgb("#1553ad")
PAINT_LIGHT = rgb("#5b9bf0")
CAN = rgb("#b9c4cc")
CAN_DARK = rgb("#8b99a3")
SHADOW = rgb("#c07a45")


class Canvas:
    """A tiny RGB raster with scanline shape fills, in 1024-space coords."""

    def __init__(self):
        self.buf = bytearray(W * W * 3)

    def _span(self, y, x0, x1, color):
        """Fill one horizontal run on supersampled row y."""
        if y < 0 or y >= W:
            return
        x0 = max(0, x0)
        x1 = min(W - 1, x1)
        if x1 < x0:
            return
        start = (y * W + x0) * 3
        self.buf[start:start + (x1 - x0 + 1) * 3] = bytes(color) * (x1 - x0 + 1)

    def rect(self, x0, y0, x1, y1, color):
        for y in range(int(y0 * SS), int(y1 * SS)):
            self._span(y, int(x0 * SS), int(x1 * SS) - 1, color)

    def ellipse(self, cx, cy, rx, ry, color, rot=0.0):
        if rot:
            pts = []
            cr, sr = math.cos(rot), math.sin(rot)
            for i in range(56):
                a = 2 * math.pi * i / 56
                ex, ey = rx * math.cos(a), ry * math.sin(a)
                pts.append((cx + ex * cr - ey * sr, cy + ex * sr + ey * cr))
            self.polygon(pts, color)
            return
        for row in range(int((cy - ry) * SS), int((cy + ry) * SS) + 1):
            yy = (row / SS - cy) / ry
            if abs(yy) >= 1:
                continue
            dx = rx * math.sqrt(1 - yy * yy)
            self._span(row, int((cx - dx) * SS), int((cx + dx) * SS), color)

    def circle(self, cx, cy, r, color):
        self.ellipse(cx, cy, r, r, color)

    def polygon(self, pts, color):
        ys = [p[1] for p in pts]
        for row in range(int(min(ys) * SS), int(max(ys) * SS) + 1):
            y = row / SS
            nodes = []
            for i in range(len(pts)):
                x1, y1 = pts[i]
                x2, y2 = pts[(i + 1) % len(pts)]
                if (y1 <= y < y2) or (y2 <= y < y1):
                    nodes.append(x1 + (y - y1) * (x2 - x1) / (y2 - y1))
            nodes.sort()
            for i in range(0, len(nodes) - 1, 2):
                self._span(row, int(nodes[i] * SS), int(nodes[i + 1] * SS), color)

    def stroke(self, pts, width, color):
        """Thick polyline: stamp circles along each segment."""
        r = width / 2
        for i in range(len(pts) - 1):
            x1, y1 = pts[i]
            x2, y2 = pts[i + 1]
            steps = max(2, int(math.hypot(x2 - x1, y2 - y1) / 2))
            for s in range(steps + 1):
                t = s / steps
                self.circle(x1 + (x2 - x1) * t, y1 + (y2 - y1) * t, r, color)

    def curve(self, p0, p1, p2, width, color):
        """Quadratic Bezier stroke through control point p1."""
        pts = []
        for i in range(33):
            t = i / 32
            x = (1 - t) ** 2 * p0[0] + 2 * (1 - t) * t * p1[0] + t * t * p2[0]
            y = (1 - t) ** 2 * p0[1] + 2 * (1 - t) * t * p1[1] + t * t * p2[1]
            pts.append((x, y))
        self.stroke(pts, width, color)

    def ring(self, cx, cy, rx, ry, width, color, rot=0.0):
        """Ellipse outline (the halo), drawn as a closed thick stroke."""
        pts = []
        cr, sr = math.cos(rot), math.sin(rot)
        for i in range(65):
            a = 2 * math.pi * i / 64
            ex, ey = rx * math.cos(a), ry * math.sin(a)
            pts.append((cx + ex * cr - ey * sr, cy + ex * sr + ey * cr))
        self.stroke(pts, width, color)


def pawprint(c, cx, cy, scale, rot, color):
    """One painty pawprint: a main pad with four toes ahead of it."""
    cr, sr = math.cos(rot), math.sin(rot)

    def place(dx, dy):
        return (cx + (dx * cr - dy * sr) * scale,
                cy + (dx * sr + dy * cr) * scale)

    px, py = place(0, 8)
    c.ellipse(px, py, 17 * scale, 14 * scale, color, rot)
    for dx, dy, r in ((-20, -10, 7.5), (-7, -17, 8.5),
                      (7, -17, 8.5), (20, -10, 7.5)):
        tx, ty = place(dx, dy)
        c.circle(tx, ty, r * scale, color)


def sparkle(c, cx, cy, r, color):
    c.polygon([(cx, cy - r), (cx + r * 0.28, cy - r * 0.28),
               (cx + r, cy), (cx + r * 0.28, cy + r * 0.28),
               (cx, cy + r), (cx - r * 0.28, cy + r * 0.28),
               (cx - r, cy), (cx - r * 0.28, cy - r * 0.28)], color)


def draw_room(c):
    c.rect(0, 0, SIZE, 706, WALL)
    # Quiet wallpaper dots, kept away from the cat's halo of calm.
    for gy in range(70, 680, 92):
        for gx in range(60, 1000, 92):
            if math.hypot(gx - 735, gy - 400) > 300:
                c.circle(gx + (46 if (gy // 92) % 2 else 0), gy, 7, WALL_DOT)
    # A saintly glow behind the cat: innocence, radiating.
    c.circle(735, 430, 292, GLOW)
    c.rect(0, 688, SIZE, 716, BASEBOARD)
    c.rect(0, 716, SIZE, SIZE, FLOOR)
    for x in range(90, SIZE, 150):
        c.stroke([(x, 716), (x - 60, SIZE)], 5, FLOOR_LINE)
    c.stroke([(0, 716), (SIZE, 716)], 5, FLOOR_LINE)
    # Rug the whole crime scene sits on.
    c.ellipse(512, 884, 478, 118, RUG_EDGE)
    c.ellipse(512, 884, 438, 100, RUG)
    c.ellipse(512, 884, 372, 78, RUG_EDGE)
    c.ellipse(512, 884, 340, 66, RUG)


def draw_evidence(c):
    """The tipped paint can, its puddle, and the trail to the culprit."""
    c.ellipse(215, 862, 170, 34, SHADOW)
    # Puddle first, so the can lies in it.
    c.ellipse(318, 848, 168, 42, PAINT)
    c.ellipse(238, 862, 118, 34, PAINT)
    c.ellipse(408, 834, 76, 26, PAINT)
    c.ellipse(300, 836, 92, 20, PAINT_LIGHT)
    for x, y, r in ((150, 828, 11), (468, 862, 9), (428, 796, 7),
                    (196, 792, 8), (500, 822, 6), (118, 866, 8)):
        c.circle(x, y, r, PAINT)
    # Can on its side, mouth toward the cat, paint pouring out.
    c.polygon([(112, 716), (238, 700), (252, 824), (126, 842)], CAN)
    c.polygon([(112, 716), (238, 700), (242, 742), (116, 758)], CAN_DARK)
    c.polygon([(120, 772), (246, 756), (250, 800), (124, 816)], PAINT)
    c.ellipse(118, 779, 17, 63, CAN_DARK, rot=0.1)
    c.ellipse(247, 762, 34, 64, CAN_DARK, rot=-0.06)
    c.ellipse(247, 762, 25, 54, PAINT_DARK, rot=-0.06)
    c.ellipse(252, 782, 17, 34, PAINT, rot=-0.06)
    c.stroke([(262, 800), (300, 838)], 20, PAINT)
    # A drip running down the can's label.
    c.stroke([(182, 774), (184, 818)], 11, PAINT)
    c.circle(184, 824, 9, PAINT)
def draw_trail(c):
    """Blue pawprints across the front of the rug, puddle to blue paw.

    Drawn after the cat so no print hides behind a haunch: the whole
    joke is that anyone can follow this trail at thumbnail size.
    """
    # Toes up with a slight alternating tilt: the classic pawprint icon
    # reads instantly even at thumbnail size.
    # Two clear prints; the blue paw itself is the trail's end point.
    trail = [(464, 920, 1.3, 0.38), (550, 954, 1.36, -0.16)]
    for x, y, s, rot in trail:
        pawprint(c, x, y, s, rot, PAINT)


def draw_cat(c):
    """The defendant: serene, haloed, one paw dipped in blue paint."""
    cx = 735
    c.ellipse(cx, 892, 238, 44, SHADOW)
    # Tail curling round the front, striped, tip pointing at the trail.
    c.curve((884, 800), (936, 908), (742, 928), 54, INK)
    c.curve((884, 800), (936, 908), (742, 928), 42, CAT)
    for t in (0.55, 0.72, 0.88):
        x = (1 - t) ** 2 * 884 + 2 * (1 - t) * t * 936 + t * t * 742
        y = (1 - t) ** 2 * 800 + 2 * (1 - t) * t * 908 + t * t * 928
        c.stroke([(x - 6, y - 18), (x + 8, y + 16)], 13, CAT_DARK)
    # Sitting body: a calm pear, haunches either side.
    c.ellipse(cx - 148, 788, 96, 118, INK)
    c.ellipse(cx + 148, 788, 96, 118, INK)
    c.ellipse(cx, 648, 196, 238, INK)
    c.ellipse(cx - 148, 788, 88, 110, CAT)
    c.ellipse(cx + 148, 788, 88, 110, CAT)
    c.ellipse(cx, 648, 188, 230, CAT)
    c.ellipse(cx, 706, 108, 152, CAT_CREAM)          # chest bib
    for sx, sy in ((-160, 640), (-168, 706), (160, 640), (168, 706)):
        c.stroke([(cx + sx, sy), (cx + sx * 0.82, sy + 12)], 15, CAT_DARK)
    # Left front leg straight down, ending in the incriminating blue paw.
    c.stroke([(cx - 66, 700), (cx - 70, 862)], 62, INK)
    c.stroke([(cx - 66, 700), (cx - 70, 862)], 50, CAT)
    c.stroke([(cx - 69, 806), (cx - 70, 862)], 50, PAINT)   # dipped in paint
    c.ellipse(cx - 70, 882, 46, 30, PAINT)
    c.stroke([(cx - 92, 884), (cx - 92, 900)], 7, PAINT_DARK)
    c.stroke([(cx - 68, 888), (cx - 68, 904)], 7, PAINT_DARK)
    c.stroke([(cx - 44, 884), (cx - 44, 900)], 7, PAINT_DARK)
    c.circle(cx - 104, 916, 8, PAINT)                        # one last drip
    # Right front paw pressed to the chest: "Who, me?"
    c.stroke([(cx + 132, 806), (cx + 58, 676)], 60, INK)
    c.stroke([(cx + 132, 806), (cx + 58, 676)], 48, CAT)
    c.ellipse(cx + 50, 668, 38, 32, INK, rot=-0.5)
    c.ellipse(cx + 50, 668, 32, 26, CAT_CREAM, rot=-0.5)
    c.stroke([(cx + 36, 652), (cx + 30, 670)], 6, CAT_DARK)
    c.stroke([(cx + 56, 648), (cx + 52, 668)], 6, CAT_DARK)
    # Head.
    for side in (-1, 1):
        ear = [(cx + side * 128, 318), (cx + side * 152, 168),
               (cx + side * 34, 240)]
        c.polygon([(x + side * 5, y - 4) for x, y in ear], INK)
        c.polygon(ear, CAT)
        inner = [(cx + side * 112, 296), (cx + side * 130, 202),
                 (cx + side * 58, 248)]
        c.polygon(inner, PINK)
    c.circle(cx, 384, 164, INK)
    c.circle(cx, 384, 156, CAT)
    for dx in (-52, 0, 52):                                   # forehead stripes
        c.stroke([(cx + dx, 238), (cx + dx, 282)], 15, CAT_DARK)
    c.ellipse(cx - 58, 452, 62, 46, CAT_CREAM)                # muzzle
    c.ellipse(cx + 58, 452, 62, 46, CAT_CREAM)
    c.ellipse(cx - 112, 436, 30, 19, PINK)                    # blush
    c.ellipse(cx + 112, 436, 30, 19, PINK)
    # Eyes serenely closed, brows raised: butter would not melt.
    c.curve((cx - 108, 372), (cx - 72, 398), (cx - 36, 372), 11, INK)
    c.curve((cx + 36, 372), (cx + 72, 398), (cx + 108, 372), 11, INK)
    c.curve((cx - 104, 330), (cx - 72, 316), (cx - 40, 330), 8, CAT_DARK)
    c.curve((cx + 40, 330), (cx + 72, 316), (cx + 104, 330), 8, CAT_DARK)
    c.polygon([(cx - 17, 428), (cx + 17, 428), (cx, 448)], NOSE)
    c.curve((cx, 448), (cx - 4, 466), (cx - 30, 468), 8, INK)
    c.curve((cx, 448), (cx + 4, 466), (cx + 30, 468), 8, INK)
    for side in (-1, 1):                                      # whiskers
        for dy, tilt in ((-16, -14), (2, 0), (20, 14)):
            c.stroke([(cx + side * 92, 442 + dy),
                      (cx + side * 196, 442 + dy + tilt)], 6, INK)
    # The halo, tilted just a little, with sparkles of pure innocence.
    c.ring(cx + 6, 168, 104, 30, 19, HALO_DARK, rot=-0.09)
    c.ring(cx + 6, 164, 104, 30, 13, HALO, rot=-0.09)
    sparkle(c, cx - 168, 150, 26, HALO)
    sparkle(c, cx + 182, 196, 20, HALO)
    sparkle(c, cx + 150, 96, 15, HALO)


def downsample(buf):
    """Box-downsample the supersampled buffer to SIZE x SIZE RGB rows."""
    rows = []
    stride = W * 3
    for y in range(SIZE):
        top = (2 * y) * stride
        bot = top + stride
        row = bytearray(SIZE * 3)
        for x in range(SIZE):
            i = top + x * 6
            j = bot + x * 6
            o = x * 3
            row[o] = (buf[i] + buf[i + 3] + buf[j] + buf[j + 3] + 2) >> 2
            row[o + 1] = (buf[i + 1] + buf[i + 4] + buf[j + 1] + buf[j + 4] + 2) >> 2
            row[o + 2] = (buf[i + 2] + buf[i + 5] + buf[j + 2] + buf[j + 5] + 2) >> 2
        rows.append(bytes(row))
    return rows


def write_png(path, rows):
    raw = b"".join(b"\x00" + row for row in rows)

    def chunk(kind, data):
        return (struct.pack(">I", len(data)) + kind + data
                + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF))

    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", SIZE, SIZE, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(raw, 9))
           + chunk(b"IEND", b""))
    with open(path, "wb") as fh:
        fh.write(png)
    return len(png)


def main():
    canvas = Canvas()
    draw_room(canvas)
    draw_evidence(canvas)
    draw_cat(canvas)
    draw_trail(canvas)
    rows = downsample(canvas.buf)
    out = os.environ.get("OUTPUT_PATH", "/output/entry.png")
    try:
        os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
        size = write_png(out, rows)
    except OSError:
        out = "entry.png"
        size = write_png(out, rows)
    print(f"wrote {out}: {SIZE}x{SIZE} PNG, {size} bytes")


if __name__ == "__main__":
    main()
