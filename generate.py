"""One Egg, One Legendary Breakfast -- procedural food photograph.

Pure Python stdlib (math, os, struct, zlib). No PIL, no network, no
external files. Renders a 1024x1024 PNG of a single-egg breakfast and
returns the PNG bytes. Deterministic: the same variant always renders
byte-identical output.

Variants (ENTRY_VARIANT):
  A -- "The Solo Yolk": one crispy-edged sunny-side-up egg with a glossy
       runny yolk on thick toasted sourdough, blistered cherry tomatoes,
       wilted spinach, chilli-oil drizzle, on a warm ceramic plate.
  B -- "The Solo Yolk, Shakshuka": one egg poached in tomato sauce in a
       small cast-iron skillet, feta, herbs, torn bread for dipping.
"""

import math
import os
import struct
import zlib

W = 1024
H = 1024

# ---------------------------------------------------------------- utilities

def _clamp(v):
    if v < 0:
        return 0
    if v > 255:
        return 255
    return int(v + 0.5)


def _mix(c0, c1, t):
    return (
        _clamp(c0[0] + (c1[0] - c0[0]) * t),
        _clamp(c0[1] + (c1[1] - c0[1]) * t),
        _clamp(c0[2] + (c1[2] - c0[2]) * t),
    )


def _hash2(x, y, seed):
    """Deterministic 0..1 pseudo-random from integer coords + seed."""
    n = (x * 374761393 + y * 668265263 + seed * 2246822519) & 0xFFFFFFFF
    n ^= n >> 13
    n = (n * 1274126177) & 0xFFFFFFFF
    n ^= n >> 16
    return (n & 0xFFFF) / 65535.0


_NOISE_TILE = None


def _noise_tile(seed):
    global _NOISE_TILE
    if _NOISE_TILE is None:
        tile = [0.0] * (256 * 256)
        for yy in range(256):
            for xx in range(256):
                tile[yy * 256 + xx] = _hash2(xx, yy, seed)
        _NOISE_TILE = tile
    return _NOISE_TILE


# ------------------------------------------------------------- 5x7 bitmap font

_FONT = {
    "A": ("01110", "10001", "10001", "11111", "10001", "10001", "10001"),
    "B": ("11110", "10001", "10001", "11110", "10001", "10001", "11110"),
    "D": ("11110", "10001", "10001", "10001", "10001", "10001", "11110"),
    "E": ("11111", "10000", "10000", "11110", "10000", "10000", "11111"),
    "F": ("11111", "10000", "10000", "11110", "10000", "10000", "10000"),
    "G": ("01110", "10001", "10000", "10111", "10001", "10001", "01111"),
    "H": ("10001", "10001", "10001", "11111", "10001", "10001", "10001"),
    "I": ("01110", "00100", "00100", "00100", "00100", "00100", "01110"),
    "K": ("10001", "10010", "10100", "11000", "10100", "10010", "10001"),
    "L": ("10000", "10000", "10000", "10000", "10000", "10000", "11111"),
    "N": ("10001", "11001", "10101", "10011", "10001", "10001", "10001"),
    "O": ("01110", "10001", "10001", "10001", "10001", "10001", "01110"),
    "P": ("11110", "10001", "10001", "11110", "10000", "10000", "10000"),
    "R": ("11110", "10001", "10001", "11110", "10100", "10010", "10001"),
    "S": ("01111", "10000", "10000", "01110", "00001", "00001", "11110"),
    "T": ("11111", "00100", "00100", "00100", "00100", "00100", "00100"),
    "U": ("10001", "10001", "10001", "10001", "10001", "10001", "01110"),
    "Y": ("10001", "10001", "01010", "00100", "00100", "00100", "00100"),
    "1": ("00100", "01100", "00100", "00100", "00100", "00100", "01110"),
    " ": ("00000", "00000", "00000", "00000", "00000", "00000", "00000"),
    ",": ("00000", "00000", "00000", "00000", "00100", "00100", "01000"),
    ".": ("00000", "00000", "00000", "00000", "00000", "01100", "01100"),
    "-": ("00000", "00000", "00000", "01110", "00000", "00000", "00000"),
}


def _text_width(text, scale):
    return len(text) * 6 * scale - scale


# ------------------------------------------------------------------- canvas

class Canvas(object):
    def __init__(self, w, h):
        self.w = w
        self.h = h
        self.px = bytearray(w * h * 3)

    def blend(self, x, y, r, g, b, a):
        if a <= 0.0:
            return
        if x < 0 or y < 0 or x >= self.w or y >= self.h:
            return
        i = (y * self.w + x) * 3
        px = self.px
        if a >= 1.0:
            px[i] = _clamp(r)
            px[i + 1] = _clamp(g)
            px[i + 2] = _clamp(b)
            return
        ia = 1.0 - a
        px[i] = _clamp(px[i] * ia + r * a)
        px[i + 1] = _clamp(px[i + 1] * ia + g * a)
        px[i + 2] = _clamp(px[i + 2] * ia + b * a)

    def fill_rect(self, x0, y0, x1, y1, color, alpha=1.0):
        x0 = max(0, int(x0))
        y0 = max(0, int(y0))
        x1 = min(self.w - 1, int(x1))
        y1 = min(self.h - 1, int(y1))
        r, g, b = color
        for y in range(y0, y1 + 1):
            for x in range(x0, x1 + 1):
                self.blend(x, y, r, g, b, alpha)

    def ellipse(self, cx, cy, rx, ry, c0, c1=None, alpha=1.0, rot=0.0,
                soft=0.0, fade=0.0):
        """Filled ellipse, colour lerps centre->edge. soft fades the rim,
        fade fades alpha from centre (1) to edge (0)."""
        if c1 is None:
            c1 = c0
        px = self.px
        w = self.w
        h = self.h
        ca = math.cos(rot)
        sa = math.sin(rot)
        irx2 = 1.0 / (rx * rx)
        iry2 = 1.0 / (ry * ry)
        # t2 = acoef*dx^2 + bcoef*dx + ccoef per row; solve t2 <= 1 for dx
        acoef = ca * ca * irx2 + sa * sa * iry2
        ex = abs(ca) * rx + abs(sa) * ry
        ey = abs(sa) * rx + abs(ca) * ry
        x0 = max(0, int(cx - ex - 1))
        x1 = min(w - 1, int(cx + ex + 1))
        y0 = max(0, int(cy - ey - 1))
        y1 = min(h - 1, int(cy + ey + 1))
        r0, g0, b0 = c0
        dr = c1[0] - r0
        dg = c1[1] - g0
        db = c1[2] - b0
        for y in range(y0, y1 + 1):
            dy = y - cy
            bcoef = 2.0 * dy * ca * sa * (irx2 - iry2)
            ccoef = dy * dy * (sa * sa * irx2 + ca * ca * iry2)
            disc = bcoef * bcoef - 4.0 * acoef * (ccoef - 1.0)
            if disc < 0.0:
                continue
            sq = math.sqrt(disc)
            xa = int(math.floor(cx + (-bcoef - sq) / (2.0 * acoef)))
            xb = int(math.ceil(cx + (-bcoef + sq) / (2.0 * acoef)))
            if xa < x0:
                xa = x0
            if xb > x1:
                xb = x1
            base = (y * w) * 3
            for x in range(xa, xb + 1):
                dx = x - cx
                t2 = acoef * dx * dx + bcoef * dx + ccoef
                if t2 > 1.0:
                    continue
                t = math.sqrt(t2)
                a = alpha
                if fade > 0.0:
                    a *= 1.0 - fade * t
                if soft > 0.0 and t > 1.0 - soft:
                    a *= (1.0 - t) / soft
                if a <= 0.003:
                    continue
                r = r0 + dr * t
                g = g0 + dg * t
                b = b0 + db * t
                i = base + x * 3
                ia = 1.0 - a
                px[i] = int(px[i] * ia + r * a)
                px[i + 1] = int(px[i + 1] * ia + g * a)
                px[i + 2] = int(px[i + 2] * ia + b * a)

    def disc(self, cx, cy, r, c0, c1=None, alpha=1.0, soft=0.0, fade=0.0):
        self.ellipse(cx, cy, r, r, c0, c1, alpha, 0.0, soft, fade)

    def rot_rect(self, cx, cy, rw, rh, angle, color, alpha=1.0):
        px = self.px
        w = self.w
        h = self.h
        ca = math.cos(angle)
        sa = math.sin(angle)
        ex = abs(ca) * rw / 2.0 + abs(sa) * rh / 2.0
        ey = abs(sa) * rw / 2.0 + abs(ca) * rh / 2.0
        x0 = max(0, int(cx - ex - 1))
        x1 = min(w - 1, int(cx + ex + 1))
        y0 = max(0, int(cy - ey - 1))
        y1 = min(h - 1, int(cy + ey + 1))
        r, g, b = color
        hw = rw / 2.0
        hh = rh / 2.0
        for y in range(y0, y1 + 1):
            dy = y - cy
            base = (y * w) * 3
            for x in range(x0, x1 + 1):
                dx = x - cx
                u = ca * dx + sa * dy
                v = -sa * dx + ca * dy
                if abs(u) > hw or abs(v) > hh:
                    continue
                i = base + x * 3
                ia = 1.0 - alpha
                px[i] = int(px[i] * ia + r * alpha)
                px[i + 1] = int(px[i + 1] * ia + g * alpha)
                px[i + 2] = int(px[i + 2] * ia + b * alpha)

    def speckle(self, cx, cy, rx, ry, count, seed, colors, size=3,
                alpha=0.8, rot=0.0):
        ca = math.cos(rot)
        sa = math.sin(rot)
        for k in range(count):
            u = _hash2(k, 11, seed) * 2.0 - 1.0
            v = _hash2(k, 29, seed + 5) * 2.0 - 1.0
            if u * u + v * v > 1.0:
                continue
            x = int(cx + (ca * u * rx - sa * v * ry))
            y = int(cy + (sa * u * rx + ca * v * ry))
            c = colors[int(_hash2(k, 77, seed + 9) * len(colors)) % len(colors)]
            s = size
            for dy in range(-s // 2, s // 2 + 1):
                for dx in range(-s // 2, s // 2 + 1):
                    self.blend(x + dx, y + dy, c[0], c[1], c[2], alpha)

    def polyline(self, points, width, color, alpha=0.9):
        r, g, b = color
        half = max(1, width // 2)
        for a in range(len(points) - 1):
            x0, y0 = points[a]
            x1, y1 = points[a + 1]
            dist = math.hypot(x1 - x0, y1 - y0)
            steps = max(2, int(dist / 2.0))
            for s in range(steps + 1):
                t = s / float(steps)
                x = int(x0 + (x1 - x0) * t)
                y = int(y0 + (y1 - y0) * t)
                for dy in range(-half, half + 1):
                    for dx in range(-half, half + 1):
                        if dx * dx + dy * dy <= half * half + 1:
                            self.blend(x + dx, y + dy, r, g, b, alpha)

    def draw_text(self, x, y, text, scale, color):
        r, g, b = color
        cx = x
        for ch in text:
            glyph = _FONT.get(ch.upper(), _FONT[" "])
            for row in range(7):
                bits = glyph[row]
                for col in range(5):
                    if bits[col] == "1":
                        self.fill_rect(cx + col * scale, y + row * scale,
                                       cx + col * scale + scale - 1,
                                       y + row * scale + scale - 1,
                                       (r, g, b), 1.0)
            cx += 6 * scale

    def steam(self, cx, top_y, height, seed, count=4):
        """Thin rising steam: stacked soft white ellipses, slightly wavy."""
        for k in range(count):
            off = int((_hash2(k, 3, seed) - 0.5) * 70)
            wob = int(math.sin(k * 1.7 + seed) * 22)
            y = top_y + k * (height // count)
            ry = height // 3
            rx = 26 + int(_hash2(k, 7, seed) * 22)
            self.ellipse(cx + off + wob, y, rx, ry, (255, 252, 244),
                         (255, 252, 244), alpha=0.17, soft=0.55, fade=0.85)

    def label_card(self, line1, line2):
        """Small dark menu card, top-left, naming the one-egg dish."""
        self.rot_rect(228, 86, 392, 104, 0.0, (44, 30, 20), 0.94)
        self.rot_rect(228, 86, 376, 88, 0.0, (96, 64, 38), 0.55)
        self.rot_rect(228, 86, 368, 80, 0.0, (44, 30, 20), 1.0)
        cream = (250, 238, 210)
        w1 = _text_width(line1, 4)
        self.draw_text(228 - w1 // 2, 52, line1, 4, cream)
        w2 = _text_width(line2, 2)
        self.draw_text(228 - w2 // 2, 92, line2, 2, (232, 196, 130))


# ------------------------------------------------------------- shared pieces

def _wood_table(cv, dark=False):
    """Warm rustic wooden table: horizontal planks, grain, morning light."""
    tile = _noise_tile(7)
    top = (116, 78, 46) if not dark else (96, 62, 36)
    bot = (82, 54, 30) if not dark else (62, 40, 22)
    col_sin = [math.sin(x * 0.045) * 5.0 + math.sin(x * 0.011) * 4.0
               for x in range(W)]
    px = cv.px
    for y in range(H):
        t = y / float(H - 1)
        br = top[0] + (bot[0] - top[0]) * t
        bg = top[1] + (bot[1] - top[1]) * t
        bb = top[2] + (bot[2] - top[2]) * t
        # each plank its own slight tone; seam lines between planks
        plank = 1.0 + 0.035 * math.sin((y // 180) * 2.1 + 0.7)
        seam = 1.0
        for sy in (180, 360, 540, 720, 900):
            if abs(y - sy) <= 1:
                seam = 0.88
        f = plank * seam
        base = y * W * 3
        for x in range(W):
            n = tile[((y >> 2) & 255) * 256 + ((x >> 2) & 255)]
            g = col_sin[x] + (n - 0.5) * 16.0
            i = base + x * 3
            px[i] = int((br + g) * f)
            px[i + 1] = int((bg + g * 0.9) * f)
            px[i + 2] = int((bb + g * 0.8) * f)
    # warm morning light washing in from the top-left window
    cv.ellipse(240, 120, 620, 420, (255, 214, 150), (255, 214, 150),
               alpha=0.16, soft=0.4, fade=0.9)
    # soft vignette corners
    for (vx, vy) in ((0, 0), (W, 0), (0, H), (W, H)):
        cv.ellipse(vx, vy, 420, 420, (30, 18, 8), (30, 18, 8),
                   alpha=0.20, soft=0.5, fade=0.9)


def _yolk(cv, cx, cy, r):
    """Big glossy runny yolk: deep orange dome + specular shine + drip."""
    cv.disc(cx, cy, r + 6, (238, 118, 12), (214, 96, 8), alpha=0.95,
            soft=0.25)
    cv.disc(cx, cy, r, (255, 178, 44), (248, 132, 16), alpha=1.0, soft=0.12)
    cv.disc(cx - int(r * 0.18), cy - int(r * 0.22), int(r * 0.62),
            (255, 206, 92), (255, 178, 44), alpha=0.85, soft=0.3)
    # specular highlight: the "fresh and runny" gloss
    cv.ellipse(cx - int(r * 0.34), cy - int(r * 0.38), int(r * 0.34),
               int(r * 0.20), (255, 255, 246), (255, 255, 246),
               alpha=0.85, soft=0.5, fade=0.4)
    cv.ellipse(cx + int(r * 0.28), cy + int(r * 0.30), int(r * 0.16),
               int(r * 0.10), (255, 244, 210), (255, 244, 210),
               alpha=0.5, soft=0.5, fade=0.4)
    # one runny drip escaping down the white
    cv.ellipse(cx + int(r * 0.30), cy + int(r * 0.78), int(r * 0.20),
               int(r * 0.34), (255, 168, 36), (244, 128, 14),
               alpha=0.95, soft=0.35)


def _egg_white(cv, cx, cy, rx, ry, seed):
    """Sunny-side-up white: crispy golden lace edge, soft set white."""
    for k in range(5):
        ox = int((_hash2(k, 1, seed) - 0.5) * 46)
        oy = int((_hash2(k, 2, seed) - 0.5) * 30)
        cv.ellipse(cx + ox, cy + oy, rx + 14, ry + 10,
                   (206, 148, 66), (176, 118, 44), alpha=0.95, soft=0.35)
    for k in range(6):
        ox = int((_hash2(k, 5, seed + 3) - 0.5) * 60)
        oy = int((_hash2(k, 6, seed + 3) - 0.5) * 40)
        srx = rx - 8 - int(_hash2(k, 9, seed) * 26)
        sry = ry - 6 - int(_hash2(k, 10, seed) * 18)
        cv.ellipse(cx + ox, cy + oy, srx, sry,
                   (253, 250, 240), (238, 228, 204), alpha=0.98, soft=0.3)
    # crispy bubbles on the lace edge
    cv.speckle(cx, cy, rx + 6, ry + 4, 90, seed + 21,
               [(190, 132, 52), (214, 160, 78), (168, 110, 40)],
               size=3, alpha=0.85)


def _tomato(cv, cx, cy, r, halved=False, seed=3):
    cv.disc(cx + 3, cy + 4, r + 2, (120, 26, 16), (120, 26, 16),
            alpha=0.35, soft=0.4)
    cv.disc(cx, cy, r, (228, 76, 44), (164, 36, 22), alpha=1.0, soft=0.15)
    cv.disc(cx - int(r * 0.22), cy - int(r * 0.22), int(r * 0.66),
            (240, 104, 62), (210, 62, 34), alpha=0.8, soft=0.3)
    cv.ellipse(cx - int(r * 0.34), cy - int(r * 0.36), int(r * 0.30),
               int(r * 0.18), (255, 226, 200), (255, 226, 200),
               alpha=0.75, soft=0.5, fade=0.4)
    if halved:
        cv.disc(cx, cy, int(r * 0.72), (244, 128, 84), (214, 84, 48),
                alpha=0.95, soft=0.2)
        for k in range(6):
            ang = k * 1.047 + 0.3
            sx = cx + int(math.cos(ang) * r * 0.36)
            sy = cy + int(math.sin(ang) * r * 0.36)
            cv.disc(sx, sy, 5, (250, 214, 170), (250, 214, 170), alpha=0.9)
        cv.disc(cx, cy, 8, (246, 190, 140), (246, 190, 140), alpha=0.9)
    else:
        cv.ellipse(cx, cy - r + 2, 10, 6, (52, 96, 44), (52, 96, 44),
                   alpha=1.0, soft=0.3)
        cv.polyline([(cx, cy - r + 2), (cx - 8, cy - r - 8)], 4,
                    (52, 96, 44), 0.9)


def _leaf(cv, cx, cy, length, angle, seed):
    """One wilted spinach leaf: dark green pointed ellipse + pale vein."""
    cv.ellipse(cx, cy, length // 2, length // 4, (40, 88, 40),
               (26, 62, 28), alpha=0.97, rot=angle, soft=0.3)
    ca = math.cos(angle)
    sa = math.sin(angle)
    x1 = cx - int(ca * length * 0.42)
    y1 = cy - int(sa * length * 0.42)
    x2 = cx + int(ca * length * 0.42)
    y2 = cy + int(sa * length * 0.42)
    cv.polyline([(x1, y1), (x2, y2)], 3, (110, 160, 92), 0.75)
    cv.ellipse(cx, cy, length // 4, length // 10, (74, 128, 62),
               (52, 100, 48), alpha=0.5, rot=angle, soft=0.5)


def _herbs(cv, cx, cy, rx, ry, count, seed):
    cv.speckle(cx, cy, rx, ry, count, seed,
               [(58, 122, 52), (84, 150, 66), (40, 96, 40)],
               size=3, alpha=0.9)


def _wave_points(x0, y0, x1, y1, amp, waves, seed):
    """Gentle sine-wave path, for an organic drizzle instead of zigzags."""
    pts = []
    steps = 24
    for s in range(steps + 1):
        t = s / float(steps)
        x = x0 + (x1 - x0) * t
        y = y0 + (y1 - y0) * t + math.sin(t * math.pi * 2 * waves) * amp
        pts.append((int(x), int(y)))
    return pts


def _chilli_drizzle(cv, points, seed):
    cv.polyline(points, 5, (198, 66, 18), 0.65)
    cv.polyline(points, 2, (232, 110, 30), 0.5)
    for k in range(6):
        t = _hash2(k, 4, seed)
        x = int(points[0][0] + (points[-1][0] - points[0][0]) * t)
        y = int(points[0][1] + (points[-1][1] - points[0][1]) * t)
        cv.disc(x + int((_hash2(k, 8, seed) - 0.5) * 60),
                y + int((_hash2(k, 12, seed) - 0.5) * 40), 3,
                (206, 70, 20), (206, 70, 20), alpha=0.7)


def _fork(cv, cx, cy):
    """Simple brushed-steel fork resting right of the plate."""
    cv.rot_rect(cx, cy + 120, 30, 260, 0.05, (120, 124, 130), 1.0)
    cv.rot_rect(cx - 3, cy + 120, 16, 250, 0.05, (196, 200, 206), 1.0)
    cv.rot_rect(cx, cy - 30, 44, 60, 0.05, (150, 154, 160), 1.0)
    for k in range(4):
        tx = cx - 18 + k * 12
        cv.rot_rect(tx, cy - 78, 8, 62, 0.05, (168, 172, 178), 1.0)
    cv.disc(cx, cy + 236, 8, (140, 144, 150), (140, 144, 150), alpha=0.9)


# ---------------------------------------------------------------- variant A

def scene_a(cv):
    _wood_table(cv, dark=False)
    # linen napkin under the plate
    cv.rot_rect(512, 668, 800, 560, -0.05, (236, 226, 202), 1.0)
    cv.rot_rect(512, 668, 772, 532, -0.05, (244, 236, 216), 1.0)
    cv.speckle(512, 668, 380, 260, 120, 41,
               [(228, 216, 188), (250, 242, 224)], size=2, alpha=0.5)
    # plate shadow + warm ceramic plate
    cv.ellipse(512, 668, 448, 312, (20, 10, 4), (20, 10, 4),
               alpha=0.32, soft=0.55, fade=0.5)
    cv.ellipse(512, 606, 428, 300, (247, 240, 224), (228, 216, 192),
               alpha=1.0, soft=0.06)
    cv.ellipse(512, 606, 380, 258, (226, 212, 188), (214, 200, 176),
               alpha=1.0, soft=0.05)
    cv.ellipse(512, 606, 352, 236, (252, 246, 232), (242, 232, 210),
               alpha=1.0, soft=0.05)
    cv.ellipse(452, 512, 300, 130, (255, 252, 244), (255, 252, 244),
               alpha=0.28, soft=0.6, fade=0.8)
    # thick sourdough toast, buttered and golden
    cv.ellipse(512, 616, 288, 190, (150, 92, 38), (122, 72, 28),
               alpha=1.0, rot=-0.06, soft=0.08)
    cv.ellipse(512, 612, 270, 174, (234, 200, 134), (210, 164, 96),
               alpha=1.0, rot=-0.06, soft=0.08)
    cv.speckle(512, 612, 256, 158, 260, 55,
               [(198, 150, 84), (240, 208, 148), (176, 128, 62),
                (226, 188, 120)],
               size=3, alpha=0.7, rot=-0.06)
    # toasted grill stripes
    for k in range(3):
        x0 = 330 + k * 120
        cv.polyline([(x0, 500), (x0 + 60, 730)], 12, (168, 110, 48), 0.28)
    # butter sheen on the toast
    cv.ellipse(430, 560, 120, 60, (250, 226, 140), (250, 226, 140),
               alpha=0.30, rot=-0.3, soft=0.5, fade=0.7)
    # wilted spinach peeking out under the toast edges
    _leaf(cv, 300, 700, 150, 0.5, 61)
    _leaf(cv, 730, 690, 140, -0.6, 62)
    _leaf(cv, 268, 560, 120, 1.1, 63)
    _leaf(cv, 756, 540, 120, -1.2, 64)
    # the egg, centre stage
    _egg_white(cv, 512, 556, 212, 150, seed=71)
    _yolk(cv, 512, 536, 100)
    # blistered cherry tomatoes
    _tomato(cv, 330, 470, 58, halved=False, seed=81)
    _tomato(cv, 700, 460, 62, halved=True, seed=82)
    _tomato(cv, 716, 700, 54, halved=False, seed=83)
    _tomato(cv, 318, 690, 50, halved=True, seed=84)
    # chilli-oil drizzle over egg and toast
    _chilli_drizzle(cv, _wave_points(360, 640, 690, 636, 14, 1.5, 91),
                    seed=91)
    _chilli_drizzle(cv, _wave_points(400, 470, 640, 442, 10, 1.5, 92),
                    seed=92)
    # herbs + cracked pepper
    _herbs(cv, 512, 556, 220, 150, 36, seed=101)
    cv.speckle(512, 556, 210, 140, 30, 111,
               [(40, 30, 22), (60, 44, 30)], size=2, alpha=0.8)
    # fork at the right edge
    _fork(cv, 946, 560)
    # steam rising off the hot plate
    cv.steam(512, 300, 130, seed=121, count=4)
    cv.steam(360, 330, 110, seed=122, count=3)
    # morning light kiss on the plate rim
    cv.ellipse(512, 606, 428, 300, (255, 240, 200), (255, 240, 200),
               alpha=0.05, soft=0.2, fade=0.95)
    cv.label_card("ONE EGG", "SUNNY SIDE UP ON SOURDOUGH")


# ---------------------------------------------------------------- variant B

def scene_b(cv):
    _wood_table(cv, dark=True)
    # cast-iron skillet + handle
    cv.disc(512, 540, 392, (20, 10, 6), (20, 10, 6), alpha=0.35, soft=0.5)
    cv.rot_rect(896, 500, 220, 70, 0.12, (52, 48, 44), 1.0)
    cv.disc(972, 516, 12, (30, 26, 22), (30, 26, 22), alpha=1.0)
    cv.disc(512, 520, 388, (66, 60, 54), (40, 36, 32), alpha=1.0, soft=0.04)
    cv.disc(512, 520, 372, (48, 44, 40), (34, 30, 26), alpha=1.0, soft=0.04)
    # rich tomato sauce, bubbling and glossy
    cv.disc(512, 520, 340, (198, 64, 38), (146, 38, 22), alpha=1.0,
            soft=0.05)
    cv.disc(470, 470, 220, (216, 88, 52), (190, 60, 34), alpha=0.75,
            soft=0.35)
    cv.speckle(512, 520, 330, 330, 220, 131,
               [(170, 48, 28), (226, 96, 58), (140, 34, 20),
                (210, 78, 44)],
               size=4, alpha=0.5)
    # tomato chunks and peppers in the sauce
    for (tx, ty, tr, ta) in ((360, 400, 46, 0.4), (660, 380, 52, -0.5),
                             (700, 640, 44, 0.3), (350, 640, 40, -0.4),
                             (620, 300, 34, 0.2)):
        cv.ellipse(tx, ty, tr, int(tr * 0.72), (214, 82, 50),
                   (172, 48, 28), alpha=0.95, rot=ta, soft=0.25)
    # oil sheen on the sauce
    cv.ellipse(430, 420, 150, 80, (255, 170, 80), (255, 170, 80),
               alpha=0.16, rot=-0.4, soft=0.5, fade=0.8)
    # the one egg, poached in the sauce
    _egg_white(cv, 512, 500, 205, 150, seed=171)
    _yolk(cv, 512, 482, 102)
    # crumbled feta snow
    for k in range(22):
        x = int(512 + (_hash2(k, 21, 141) - 0.5) * 620)
        y = int(520 + (_hash2(k, 23, 141) - 0.5) * 600)
        if (x - 512) ** 2 + (y - 520) ** 2 > 330 ** 2:
            continue
        if (x - 512) ** 2 + (y - 500) ** 2 < 190 ** 2:
            continue
        cv.rot_rect(x, y, 10, 7, _hash2(k, 25, 141) * 1.5,
                    (250, 246, 236), 0.95)
    # herbs, chilli flakes, cumin dust
    _herbs(cv, 512, 520, 320, 320, 80, seed=151)
    cv.speckle(512, 520, 320, 320, 50, 161,
               [(190, 50, 22), (214, 70, 30)], size=3, alpha=0.9)
    # torn sourdough for dipping, bottom-left, one piece in the sauce
    for (bx, by, br, ba) in ((250, 800, 120, 0.5), (430, 850, 110, -0.3),
                             (180, 640, 95, -0.7)):
        cv.ellipse(bx, by, br, int(br * 0.68), (150, 92, 38),
                   (122, 72, 28), alpha=1.0, rot=ba, soft=0.1)
        cv.ellipse(bx, by, br - 14, int(br * 0.68) - 12,
                   (234, 200, 134), (210, 164, 96), alpha=1.0, rot=ba,
                   soft=0.1)
        cv.speckle(bx, by, br - 20, int(br * 0.68) - 16, 60, 181,
                   [(198, 150, 84), (240, 208, 148)], size=3, alpha=0.7,
                   rot=ba)
    cv.ellipse(268, 760, 46, 30, (198, 64, 38), (170, 44, 26),
               alpha=0.85, rot=0.5, soft=0.3)
    # steam over the hot skillet
    cv.steam(512, 180, 170, seed=191, count=5)
    cv.steam(700, 220, 130, seed=192, count=3)
    cv.label_card("ONE EGG", "SHAKSHUKA FOR ONE")


# ------------------------------------------------------------------- PNG out

def _png_bytes(w, h, px):
    raw = bytearray()
    stride = w * 3
    prev = bytearray(stride)
    for y in range(h):
        row = px[y * stride:(y + 1) * stride]
        up = bytearray(stride)
        for i in range(stride):
            up[i] = (row[i] - prev[i]) & 0xFF
        cost0 = 0
        cost2 = 0
        for i in range(stride):
            v0 = row[i]
            cost0 += v0 if v0 < 128 else 256 - v0
            v2 = up[i]
            cost2 += v2 if v2 < 128 else 256 - v2
        if cost2 < cost0:
            raw.append(2)
            raw += up
        else:
            raw.append(0)
            raw += row
        prev = bytearray(row)
    comp = zlib.compress(bytes(raw), 9)

    def chunk(kind, data):
        out = struct.pack(">I", len(data)) + kind + data
        out += struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)
        return out

    ihdr = struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) +
            chunk(b"IDAT", comp) + chunk(b"IEND", b""))


def render(variant="A"):
    cv = Canvas(W, H)
    if str(variant).strip().upper() == "B":
        scene_b(cv)
    else:
        scene_a(cv)
    return _png_bytes(W, H, cv.px)


def main():
    import sys
    variant = sys.argv[1].upper() if len(sys.argv) > 1 else "A"
    out = sys.argv[2] if len(sys.argv) > 2 else "entry-%s.png" % variant.lower()
    data = render(variant)
    with open(out, "wb") as f:
        f.write(data)
    print("wrote %s (%d bytes)" % (out, len(data)))


if __name__ == "__main__":
    main()
