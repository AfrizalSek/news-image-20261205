#!/usr/bin/env python3
"""THE WORLD DISPATCH -- Saturday 5 December 2026.

One newspaper page summing up the day's world news, drawn in pure
standard-library Python. The bitmap, the serif/sans type (a minimal
TrueType rasterizer over the bundled Liberation fonts) and the PNG
writer are all hand-built, so two runs produce byte-identical output.
46 stories, 13 regions, 13 drawn scenes. Every number verified
against a named wire source (see SOURCES.md); claims are labelled
CLAIM, never shown as fact.
"""
import math
import os
import struct
import zlib

W, H = 1024, 1024

PAPER = (253, 252, 247)
INK = (22, 22, 22)
SOFT = (94, 92, 84)
RED = (176, 30, 36)
DARKRED = (140, 20, 26)
BLUE = (28, 68, 138)
NAVY = (24, 34, 56)
SKY = (212, 229, 238)
LAND = (216, 212, 196)
GOLD = (198, 148, 32)
GREEN = (38, 120, 70)
ORANGE = (214, 110, 30)
RULE = (180, 176, 166)
DARK = (32, 34, 44)
CREAM = (245, 240, 224)
LIGHT = (238, 234, 222)
TEAL = (22, 96, 96)

buf = bytearray(W * H * 3)
_row = bytes(PAPER) * W
for _yy in range(H):
    buf[_yy * W * 3:(_yy + 1) * W * 3] = _row


def put(x, y, c):
    if 0 <= x < W and 0 <= y < H:
        o = (y * W + x) * 3
        buf[o] = c[0]
        buf[o + 1] = c[1]
        buf[o + 2] = c[2]


def fill(x, y, w, h, c):
    x0 = max(0, int(x))
    y0 = max(0, int(y))
    x1 = min(W, int(x + w))
    y1 = min(H, int(y + h))
    if x1 <= x0 or y1 <= y0:
        return
    row = bytes(c) * (x1 - x0)
    for yy in range(y0, y1):
        o = (yy * W + x0) * 3
        buf[o:o + len(row)] = row


def hline(x, y, w, c, t=1):
    fill(x, y, w, t, c)


def vline(x, y, h, c, t=1):
    fill(x, y, t, h, c)


def rect(x, y, w, h, c, t=1):
    hline(x, y, w, c, t)
    hline(x, y + h - t, w, c, t)
    vline(x, y, h, c, t)
    vline(x + w - t, y, h, c, t)


def line(x0, y0, x1, y1, c):
    dx = abs(x1 - x0)
    dy = -abs(y1 - y0)
    sx = 1 if x0 < x1 else -1
    sy = 1 if y0 < y1 else -1
    err = dx + dy
    while True:
        put(x0, y0, c)
        if x0 == x1 and y0 == y1:
            return
        e2 = 2 * err
        if e2 >= dy:
            err += dy
            x0 += sx
        if e2 <= dx:
            err += dx
            y0 += sy


def circle(cx, cy, r, c, filled=True):
    if r <= 0:
        return
    if filled:
        for yy in range(-r, r + 1):
            half = int(math.sqrt(r * r - yy * yy))
            fill(cx - half, cy + yy, half * 2 + 1, 1, c)
    else:
        steps = max(24, int(2 * math.pi * r))
        for i in range(steps):
            a = 2 * math.pi * i / steps
            put(int(cx + r * math.cos(a)), int(cy + r * math.sin(a)), c)


def polyfill(points, c):
    """Even-odd scanline fill of a polygon given as [(x, y), ...]."""
    if len(points) < 3:
        return
    edges = []
    n = len(points)
    for i in range(n):
        ax, ay = points[i]
        bx, by = points[(i + 1) % n]
        if ay != by:
            edges.append((ax, ay, bx, by))
    if not edges:
        return
    y0 = max(0, int(math.floor(min(p[1] for p in points))))
    y1 = min(H, int(math.ceil(max(p[1] for p in points))))
    for yy in range(y0, y1):
        yc = yy + 0.5
        xs = []
        for (ax, ay, bx, by) in edges:
            if (ay <= yc < by) or (by <= yc < ay):
                t = (yc - ay) / (by - ay)
                xs.append(ax + t * (bx - ax))
        xs.sort()
        for k in range(0, len(xs) - 1, 2):
            xa = max(0, int(math.ceil(xs[k])))
            xb = min(W, int(math.floor(xs[k + 1])))
            if xb > xa:
                fill(xa, yy, xb - xa, 1, c)


def vgrad(x, y, w, h, c0, c1):
    """Vertical gradient in h strips."""
    for i in range(h):
        t = i / max(1, h - 1)
        c = (int(c0[0] + (c1[0] - c0[0]) * t),
             int(c0[1] + (c1[1] - c0[1]) * t),
             int(c0[2] + (c1[2] - c0[2]) * t))
        fill(x, y + i, w, 1, c)


def blend(dst, src, a):
    """Blend src colour over dst colour, a in 0..255."""
    if a <= 0:
        return dst
    if a >= 255:
        return src
    return (dst[0] + (src[0] - dst[0]) * a // 255,
            dst[1] + (src[1] - dst[1]) * a // 255,
            dst[2] + (src[2] - dst[2]) * a // 255)


# ---------------------------------------------------------------- TTF font

def _flatten_contour(cont):
    """Expand a TrueType contour (quadratic outlines) to a polygon."""
    if not cont:
        return []
    pts = []
    n = len(cont)
    for i in range(n):
        x, y, on = cont[i]
        pts.append((x, y, on))
        if not on:
            nx, ny, non = cont[(i + 1) % n]
            if not non:
                pts.append(((x + nx) / 2.0, (y + ny) / 2.0, True))
    si = 0
    while si < len(pts) and not pts[si][2]:
        si += 1
    if si >= len(pts):
        return []
    pts = pts[si:] + pts[:si]
    out = [(pts[0][0], pts[0][1])]
    cx, cy = pts[0][0], pts[0][1]
    i = 1
    while i < len(pts):
        x, y, on = pts[i]
        if on:
            out.append((x, y))
            cx, cy = x, y
            i += 1
        else:
            nx, ny, _ = pts[(i + 1) % len(pts)]
            for t in range(1, 9):
                tt = t / 8.0
                u = 1.0 - tt
                out.append((u * u * cx + 2 * u * tt * x + tt * tt * nx,
                            u * u * cy + 2 * u * tt * y + tt * tt * ny))
            cx, cy = nx, ny
            i += 2
    return out


class TTFont:
    """Minimal TrueType reader: cmap fmt4, simple + composite glyf."""

    def __init__(self, path):
        d = open(path, 'rb').read()
        self.d = d
        ntab = struct.unpack('>H', d[4:6])[0]
        tables = {}
        for i in range(ntab):
            off = 12 + i * 16
            tag = d[off:off + 4].decode('latin1')
            toff, tlen = struct.unpack('>II', d[off + 8:off + 16])
            tables[tag] = (toff, tlen)
        self.tables = tables
        head = tables['head'][0]
        self.upm = struct.unpack('>H', d[head + 18:head + 20])[0]
        self.locfmt = struct.unpack('>h', d[head + 50:head + 52])[0]
        maxp = tables['maxp'][0]
        self.nglyphs = struct.unpack('>H', d[maxp + 4:maxp + 6])[0]
        hhea = tables['hhea'][0]
        self.asc = struct.unpack('>h', d[hhea + 4:hhea + 6])[0]
        self.desc = struct.unpack('>h', d[hhea + 6:hhea + 8])[0]
        self.nhm = struct.unpack('>H', d[hhea + 34:hhea + 36])[0]
        self.cmap = {}
        cmap = tables['cmap'][0]
        nsub = struct.unpack('>H', d[cmap + 2:cmap + 4])[0]
        sub = None
        for i in range(nsub):
            plat, enc, so = struct.unpack('>HHI', d[cmap + 4 + i * 8:cmap + 12 + i * 8])
            if (plat, enc) in ((3, 1), (0, 3), (0, 4), (3, 10)):
                sub = cmap + so
                break
        if sub is None:
            sub = cmap + struct.unpack('>I', d[cmap + 8:cmap + 12])[0]
        fmt = struct.unpack('>H', d[sub:sub + 2])[0]
        if fmt == 4:
            seg = struct.unpack('>H', d[sub + 6:sub + 8])[0] // 2
            end_off = sub + 14
            start_off = end_off + 2 * seg + 2
            delta_off = start_off + 2 * seg
            range_off = delta_off + 2 * seg
            for i in range(seg):
                end = struct.unpack('>H', d[end_off + 2 * i:end_off + 2 * i + 2])[0]
                start = struct.unpack('>H', d[start_off + 2 * i:start_off + 2 * i + 2])[0]
                delta = struct.unpack('>h', d[delta_off + 2 * i:delta_off + 2 * i + 2])[0]
                ro = struct.unpack('>H', d[range_off + 2 * i:range_off + 2 * i + 2])[0]
                if end == 0xFFFF and start == 0xFFFF:
                    continue
                for cp in range(start, end + 1):
                    if ro == 0:
                        gid = (cp + delta) % 65536
                    else:
                        addr = range_off + 2 * i + ro + 2 * (cp - start)
                        gid = struct.unpack('>H', d[addr:addr + 2])[0]
                        if gid:
                            gid = (gid + delta) % 65536
                    if gid:
                        self.cmap[cp] = gid
        hmtx = tables['hmtx'][0]
        self.adv = []
        for i in range(self.nglyphs):
            if i < self.nhm:
                a = struct.unpack('>H', d[hmtx + 4 * i:hmtx + 4 * i + 2])[0]
            else:
                a = self.adv[-1] if self.adv else 0
            self.adv.append(a)
        self._glyph_cache = {}
        self._bmp_cache = {}

    def _glyph_points(self, gid):
        if gid in self._glyph_cache:
            return self._glyph_cache[gid]
        d = self.d
        loca_off = self.tables['loca'][0]
        glyf_off = self.tables['glyf'][0]
        if self.locfmt == 0:
            g0 = struct.unpack('>H', d[loca_off + 2 * gid:loca_off + 2 * gid + 2])[0] * 2
            g1 = struct.unpack('>H', d[loca_off + 2 * gid + 2:loca_off + 2 * gid + 4])[0] * 2
        else:
            g0 = struct.unpack('>I', d[loca_off + 4 * gid:loca_off + 4 * gid + 4])[0]
            g1 = struct.unpack('>I', d[loca_off + 4 * gid + 4:loca_off + 4 * gid + 8])[0]
        if g0 == g1:
            self._glyph_cache[gid] = []
            return []
        o = glyf_off + g0
        ncont = struct.unpack('>h', d[o:o + 2])[0]
        if ncont < 0:
            contours = []
            p = o + 10
            while True:
                flags, cgid = struct.unpack('>HH', d[p:p + 4])
                p += 4
                if flags & 0x0001:
                    ax, ay = struct.unpack('>hh', d[p:p + 4])
                    p += 4
                else:
                    ax, ay = struct.unpack('>bb', d[p:p + 2])
                    p += 2
                sx = sy = 1.0
                x01 = y10 = 0.0
                if flags & 0x0008:
                    s = struct.unpack('>h', d[p:p + 2])[0] / 16384.0
                    p += 2
                    sx = sy = s
                elif flags & 0x0040:
                    sx = struct.unpack('>h', d[p:p + 2])[0] / 16384.0
                    p += 2
                    sy = struct.unpack('>h', d[p:p + 2])[0] / 16384.0
                    p += 2
                elif flags & 0x0080:
                    sx = struct.unpack('>h', d[p:p + 2])[0] / 16384.0
                    p += 2
                    x01 = struct.unpack('>h', d[p:p + 2])[0] / 16384.0
                    p += 2
                    y10 = struct.unpack('>h', d[p:p + 2])[0] / 16384.0
                    p += 2
                for cont in self._glyph_points(cgid):
                    nc = []
                    for (x, y, on) in cont:
                        nc.append((x * sx + y * x01 + ax,
                                   x * y10 + y * sy + ay, on))
                    contours.append(nc)
                if not (flags & 0x0020):
                    break
            self._glyph_cache[gid] = contours
            return contours
        ends = [struct.unpack('>H', d[o + 10 + 2 * i:o + 12 + 2 * i])[0]
                for i in range(ncont)]
        npts = ends[-1] + 1 if ends else 0
        ilen = struct.unpack('>H', d[o + 10 + 2 * ncont:o + 12 + 2 * ncont])[0]
        p = o + 12 + 2 * ncont + ilen
        flags = []
        while len(flags) < npts:
            f = d[p]
            p += 1
            flags.append(f)
            if f & 0x08:
                rep = d[p]
                p += 1
                flags.extend([f] * rep)
        xs = []
        x = 0
        for f in flags:
            if f & 0x02:
                dx = d[p]
                p += 1
                if not (f & 0x10):
                    dx = -dx
            elif f & 0x10:
                dx = 0
            else:
                dx = struct.unpack('>h', d[p:p + 2])[0]
                p += 2
            x += dx
            xs.append(x)
        ys = []
        y = 0
        for f in flags:
            if f & 0x04:
                dy = d[p]
                p += 1
                if not (f & 0x20):
                    dy = -dy
            elif f & 0x20:
                dy = 0
            else:
                dy = struct.unpack('>h', d[p:p + 2])[0]
                p += 2
            y += dy
            ys.append(y)
        contours = []
        start = 0
        for e in ends:
            contours.append([(xs[i], ys[i], bool(flags[i] & 0x01))
                             for i in range(start, e + 1)])
            start = e + 1
        self._glyph_cache[gid] = contours
        return contours

    def _raster(self, gid, px):
        """Return (w, h, xoff, yoff, alpha bytes) for glyph at pixel size px."""
        key = (gid, px)
        if key in self._bmp_cache:
            return self._bmp_cache[key]
        contours = self._glyph_points(gid)
        scale = px / self.upm
        polys = []
        for cont in contours:
            poly = _flatten_contour(cont)
            if len(poly) >= 3:
                polys.append([(x * scale, -y * scale) for (x, y) in poly])
        if not polys:
            self._bmp_cache[key] = (0, 0, 0, 0, b'')
            return (0, 0, 0, 0, b'')
        allx = [p[0] for poly in polys for p in poly]
        ally = [p[1] for poly in polys for p in poly]
        x0 = math.floor(min(allx))
        x1 = math.ceil(max(allx))
        y0 = math.floor(min(ally))
        y1 = math.ceil(max(ally))
        w = max(1, x1 - x0)
        h = max(1, y1 - y0)
        SS = 2
        sw = w * SS
        sh = h * SS
        cov = bytearray(sw * sh)
        # Collect edges from ALL contours first, then fill once with the
        # even-odd rule: a glyph's counter (the hole in O, A, D, ...) must
        # stay empty, which per-contour filling would wrongly paint over.
        edges = []
        for poly in polys:
            n = len(poly)
            for i in range(n):
                ax, ay = poly[i]
                bx, by = poly[(i + 1) % n]
                if ay != by:
                    edges.append((ax, ay, bx, by))
        for sy in range(sh):
            yc = y0 + (sy + 0.5) / SS
            xs = []
            for (ax, ay, bx, by) in edges:
                if (ay <= yc < by) or (by <= yc < ay):
                    t = (yc - ay) / (by - ay)
                    xs.append(ax + t * (bx - ax))
            xs.sort()
            for k in range(0, len(xs) - 1, 2):
                sxa = max(0, int(math.ceil((xs[k] - x0) * SS)))
                sxb = min(sw, int(math.floor((xs[k + 1] - x0) * SS)))
                base = sy * sw
                for sx in range(sxa, sxb):
                    cov[base + sx] = 1
        out = bytearray(w * h)
        for yy in range(h):
            for xx in range(w):
                s = 0
                for dy in range(SS):
                    b = (yy * SS + dy) * sw + xx * SS
                    s += cov[b] + cov[b + 1]
                out[yy * w + xx] = (s * 255) // 4
        res = (w, h, x0, y0, bytes(out))
        self._bmp_cache[key] = res
        return res

    def advance(self, ch, px):
        gid = self.cmap.get(ord(ch), 0)
        return self.adv[gid] * px / self.upm if gid < len(self.adv) else 0

    def text_width(self, s, px):
        return sum(self.advance(ch, px) for ch in s)

    def draw(self, s, px, x, ybase, color):
        """Draw string s at pixel size px; (x, ybase) = left, baseline."""
        pen = x
        for ch in s:
            if ch == ' ':
                pen += self.advance(' ', px)
                continue
            gid = self.cmap.get(ord(ch), 0)
            if gid == 0:
                pen += self.advance(ch, px)
                continue
            w, h, x0, y0, data = self._raster(gid, px)
            dx = int(round(pen)) + x0
            dy = int(round(ybase)) + y0
            for yy in range(h):
                row = yy * w
                for xx in range(w):
                    a = data[row + xx]
                    if a:
                        px2, py2 = dx + xx, dy + yy
                        if 0 <= px2 < W and 0 <= py2 < H:
                            o = (py2 * W + px2) * 3
                            old = (buf[o], buf[o + 1], buf[o + 2])
                            nc = blend(old, color, a)
                            buf[o] = nc[0]
                            buf[o + 1] = nc[1]
                            buf[o + 2] = nc[2]
            pen += self.advance(ch, px)
        return pen


_HERE = os.path.dirname(os.path.abspath(__file__))
SERIF = TTFont(os.path.join(_HERE, 'fonts', 'LiberationSerif-Regular.ttf'))
SERIFB = TTFont(os.path.join(_HERE, 'fonts', 'LiberationSerif-Bold.ttf'))
SANS = TTFont(os.path.join(_HERE, 'fonts', 'LiberationSans-Regular.ttf'))
SANSB = TTFont(os.path.join(_HERE, 'fonts', 'LiberationSans-Bold.ttf'))


def tw(font, px, s):
    return font.text_width(s, px)


def txt(font, px, x, y, s, color=INK, align='l'):
    if align == 'c':
        x -= tw(font, px, s) / 2
    elif align == 'r':
        x -= tw(font, px, s)
    return font.draw(s, px, x, y, color)


def wrap(font, px, s, maxw):
    words = s.split(' ')
    lines = []
    cur = ''
    for wrd in words:
        trial = (cur + ' ' + wrd).strip()
        if tw(font, px, trial) <= maxw or not cur:
            cur = trial
        else:
            lines.append(cur)
            cur = wrd
    if cur:
        lines.append(cur)
    return lines


def para(font, px, x, y, s, maxw, color=INK, leading=None):
    if leading is None:
        leading = int(px * 1.18)
    for ln in wrap(font, px, s, maxw):
        txt(font, px, x, y, ln, color)
        y += leading
    return y

# ---------------------------------------------------------------- scenes

def _sky(x, y, w, h, c0, c1):
    vgrad(x, y, w, h, c0, c1)


def scene_kyiv(x, y, w, h):
    _sky(x, y, w, h, (16, 22, 44), (52, 44, 66))
    circle(x + int(w * 0.78), y + int(h * 0.20), max(4, h // 14), (232, 220, 180))
    for fx, fw in ((0.12, 0.16), (0.42, 0.12), (0.66, 0.18)):
        bx = x + int(w * fx)
        by = y + int(h * 0.72)
        polyfill([(bx, by), (bx + int(fw * w * 0.5), by - int(h * 0.34)),
                  (bx + int(fw * w), by)], (214, 110, 30))
        polyfill([(bx + int(fw * w * 0.25), by),
                  (bx + int(fw * w * 0.5), by - int(h * 0.22)),
                  (bx + int(fw * w * 0.75), by)], (242, 180, 60))
    fill(x, y + int(h * 0.55), w, int(h * 0.45), (18, 20, 34))
    for bx, bw, bh in ((0.02, 0.16, 0.30), (0.22, 0.12, 0.38), (0.38, 0.18, 0.26),
                       (0.60, 0.14, 0.34), (0.78, 0.18, 0.28)):
        fill(x + int(w * bx), y + int(h * (0.98 - bh)), int(w * bw), int(h * bh), (10, 12, 24))
        for wy in range(3):
            for wx in range(int(bw * w) // 12):
                if (wx + wy) % 3 == 0:
                    fill(x + int(w * bx) + 3 + wx * 12, y + int(h * (0.98 - bh)) + 5 + wy * 9, 3, 4, (240, 200, 90))
    cx = x + int(w * 0.52)
    cy = y + int(h * 0.62)
    fill(cx - 2, cy - int(h * 0.30), 4, int(h * 0.30), (120, 120, 130))
    circle(cx, cy - int(h * 0.30), max(5, h // 12), (198, 148, 32))
    for i in range(5):
        circle(x + int(w * (0.20 + i * 0.03)), y + int(h * (0.30 - i * 0.04)),
               max(3, h // 16 - i), (120, 118, 128))


def scene_kospi(x, y, w, h):
    fill(x, y, w, h, (248, 246, 240))
    for i in range(1, 4):
        gy = y + int(h * i / 4)
        line(x + 6, gy, x + w - 6, gy, (220, 216, 206))
    pts = [(0.04, 0.22), (0.16, 0.14), (0.30, 0.10), (0.44, 0.30),
           (0.58, 0.44), (0.72, 0.62), (0.86, 0.74), (0.96, 0.82)]
    prev = None
    for (fx, fy) in pts:
        px = x + int(w * fx)
        py = y + int(h * fy)
        if prev:
            line(prev[0], prev[1], px, py, RED)
            line(prev[0], prev[1] + 1, px, py + 1, RED)
        circle(px, py, 3, RED)
        prev = (px, py)
    txt(SANSB, 10, x + 6, y + 15, "5,682", RED)
    txt(SANSB, 10, x + w - 36, y + h - 6, "5,241", RED)
    txt(SANSB, 9, x + 6, y + h - 6, "OPEN 5,619", SOFT)


def scene_bitcoin(x, y, w, h):
    _sky(x, y, w, h, (12, 14, 30), (30, 26, 52))
    # falling chart behind the coin
    pts = [(0.04, 0.30), (0.18, 0.26), (0.34, 0.34), (0.50, 0.46), (0.66, 0.58), (0.84, 0.70), (0.97, 0.78)]
    prev = None
    for (fx, fy) in pts:
        px = x + int(w * fx)
        py = y + int(h * fy)
        if prev:
            line(prev[0], prev[1], px, py, (240, 80, 70))
            line(prev[0], prev[1] + 1, px, py + 1, (240, 80, 70))
        prev = (px, py)
    # big gold coin, cracked
    cx = x + int(w * 0.50)
    cy = y + int(h * 0.48)
    r = int(h * 0.34)
    circle(cx, cy, r, (198, 148, 32))
    circle(cx, cy, r - 4, (242, 176, 60))
    txt(SERIFB, 26, cx, cy + 9, "B", (140, 90, 10), 'c')
    line(cx - 6, cy - r + 4, cx + 8, cy - 4, (140, 90, 10))
    line(cx + 8, cy - 4, cx - 2, cy + r - 6, (140, 90, 10))
    # small coins falling
    for (fx, fy, fr) in ((0.12, 0.72, 7), (0.86, 0.60, 6), (0.80, 0.86, 5)):
        circle(x + int(w * fx), y + int(h * fy), fr, (242, 176, 60))
        circle(x + int(w * fx), y + int(h * fy), fr - 2, (198, 148, 32))


def scene_rbi(x, y, w, h):
    _sky(x, y, w, h, (170, 205, 230), (235, 228, 200))
    fill(x, y + int(h * 0.62), w, int(h * 0.38), (70, 80, 100))
    for bx, bw, bh in ((0.00, 0.14, 0.22), (0.16, 0.10, 0.30), (0.28, 0.16, 0.20),
                       (0.46, 0.12, 0.34), (0.60, 0.14, 0.24), (0.76, 0.12, 0.30),
                       (0.88, 0.12, 0.18)):
        fill(x + int(w * bx), y + int(h * (1.0 - bh)), int(w * bw), int(h * bh), (44, 52, 70))
    cx = x + int(w * 0.50)
    cy = y + int(h * 0.52)
    r = int(h * 0.30)
    for a in range(180, 361, 6):
        rad = math.radians(a)
        x1 = cx + int(r * math.cos(rad))
        y1 = cy - int(r * math.sin(rad))
        x2 = cx + int((r - 7) * math.cos(rad))
        y2 = cy - int((r - 7) * math.sin(rad))
        col = GREEN if a < 270 else (GOLD if a < 315 else RED)
        line(x1, y1, x2, y2, col)
    na = math.radians(320)
    line(cx, cy, cx + int((r - 2) * math.cos(na)), cy - int((r - 2) * math.sin(na)), INK)
    circle(cx, cy, 4, INK)
    txt(SANSB, 11, cx, cy + int(h * 0.16), "6.00%", INK, 'c')


def scene_sarov(x, y, w, h):
    _sky(x, y, w, h, (14, 18, 32), (60, 50, 60))
    gx = x + int(w * 0.62)
    gy = y + int(h * 0.55)
    for r, c in ((26, (120, 60, 30)), (18, (200, 100, 40)), (10, (250, 190, 80))):
        circle(gx, gy, r, c)
    for tx in (0.08, 0.20, 0.86):
        bx = x + int(w * tx)
        by = y + int(h * 0.92)
        polyfill([(bx, by - int(h * 0.42)), (bx - 9, by), (bx + 9, by)], (12, 26, 16))
        polyfill([(bx, by - int(h * 0.30)), (bx - 7, by - int(h * 0.10)),
                  (bx + 7, by - int(h * 0.10))], (16, 34, 20))
    for fx in range(0, w, 14):
        vline(x + fx, y + int(h * 0.78), int(h * 0.14), (120, 120, 124), 1)
    hline(x, y + int(h * 0.80), w, (120, 120, 124), 1)
    hline(x, y + int(h * 0.88), w, (120, 120, 124), 1)
    tx = x + int(w * 0.38)
    ty = y + int(h * 0.66)
    polyfill([(tx, ty - 12), (tx + 12, ty + 8), (tx - 12, ty + 8)], (240, 200, 40))
    rect(tx - 12, ty - 12, 24, 20, INK, 1)
    txt(SANSB, 10, tx, ty + 6, "!", INK, 'c')


def scene_kim(x, y, w, h):
    _sky(x, y, w, h, (250, 190, 120), (240, 150, 140))
    circle(x + int(w * 0.72), y + int(h * 0.26), max(5, h // 12), (250, 120, 60))
    polyfill([(x, y + h), (x + int(w * 0.25), y + int(h * 0.45)),
              (x + int(w * 0.50), y + h)], (90, 80, 110))
    polyfill([(x + int(w * 0.40), y + h), (x + int(w * 0.68), y + int(h * 0.52)),
              (x + w, y + h)], (70, 62, 92))
    by = y + int(h * 0.72)
    hline(x, by, w, (60, 50, 60), 3)
    for bx in range(0, w, 18):
        vline(x + bx, by, int(h * 0.16), (60, 50, 60), 2)
    tx = x + int(w * 0.08)
    fill(tx, by - 14, int(w * 0.62), 14, (24, 24, 34))
    for i in range(6):
        fill(tx + 6 + i * int(w * 0.10), by - 11, int(w * 0.06), 8, (250, 220, 140))
    circle(tx + int(w * 0.62) + 4, by - 4, 4, (24, 24, 34))


def scene_gonzalez(x, y, w, h):
    _sky(x, y, w, h, (200, 220, 235), (240, 232, 210))
    fill(x, y + int(h * 0.42), w, int(h * 0.30), (120, 128, 140))
    for i in range(7):
        fill(x + 6 + i * int(w * 0.14), y + int(h * 0.48), int(w * 0.09), int(h * 0.16), (40, 60, 90))
    fy = y + int(h * 0.16)
    fill(x + int(w * 0.06), fy, int(w * 0.30), 5, (250, 200, 40))
    fill(x + int(w * 0.06), fy + 5, int(w * 0.30), 5, (30, 80, 180))
    fill(x + int(w * 0.06), fy + 10, int(w * 0.30), 5, (200, 40, 40))
    for i in range(14):
        cx = x + int(w * (0.06 + i * 0.065))
        cy = y + int(h * (0.80 + (i % 3) * 0.05))
        circle(cx, cy, 4, (30, 30, 40))
        fill(cx - 4, cy + 4, 8, 8, (30 + (i * 13) % 90, 40 + (i * 29) % 80, 90))
    polyfill([(x + int(w * 0.86), y + int(h * 0.30)), (x + int(w * 0.98), y + int(h * 0.30)),
              (x + int(w * 0.94), y + int(h * 0.52)), (x + int(w * 0.86), y + int(h * 0.52))],
             (200, 40, 40))


def scene_forthood(x, y, w, h):
    _sky(x, y, w, h, (190, 205, 225), (235, 230, 215))
    fx = x + int(w * 0.08)
    fy = y + int(h * 0.14)
    fw = int(w * 0.44)
    fh = int(h * 0.30)
    for i in range(7):
        fill(fx, fy + i * (fh // 7), fw, fh // 7 + 1,
             (178, 34, 52) if i % 2 == 0 else (245, 245, 240))
    fill(fx, fy, fw // 2, (fh // 7) * 4, (28, 48, 100))
    for r in range(3):
        for c in range(4):
            circle(fx + 5 + c * 11, fy + 5 + r * 8, 1, (245, 245, 240))
    cx = x + int(w * 0.62)
    for i in range(3):
        colx = cx + i * int(w * 0.12)
        fill(colx, y + int(h * 0.52), 8, int(h * 0.34), (200, 196, 184))
        fill(colx - 3, y + int(h * 0.48), 14, 5, (200, 196, 184))
    fill(cx - 8, y + int(h * 0.44), int(w * 0.40), 6, (170, 164, 150))
    fill(cx - 8, y + int(h * 0.86), int(w * 0.40), 6, (170, 164, 150))


def scene_bolton(x, y, w, h):
    _sky(x, y, w, h, (24, 30, 52), (70, 78, 110))
    # courthouse pediment + columns
    cx = x + int(w * 0.50)
    polyfill([(cx - int(w * 0.34), y + int(h * 0.34)), (cx, y + int(h * 0.16)),
              (cx + int(w * 0.34), y + int(h * 0.34))], (200, 196, 184))
    fill(cx - int(w * 0.34), y + int(h * 0.34), int(w * 0.68), 5, (170, 164, 150))
    for i in range(4):
        colx = cx - int(w * 0.28) + i * int(w * 0.18)
        fill(colx, y + int(h * 0.36), 8, int(h * 0.44), (210, 206, 194))
        fill(colx - 3, y + int(h * 0.34), 14, 4, (210, 206, 194))
    fill(x, y + int(h * 0.80), w, int(h * 0.20), (40, 44, 62))
    # stack of classified documents, one stamped
    dx = x + int(w * 0.08)
    dy = y + int(h * 0.62)
    for i in range(3):
        fill(dx + i * 3, dy - i * 5, 34, 4, (240, 238, 228))
    fill(dx + 40, dy - 16, 30, 12, (200, 40, 40))
    txt(SANSB, 8, dx + 55, dy - 6, "TOP", (245, 245, 240), 'c')
    txt(SANSB, 8, dx + 55, dy + 3, "SECRET", (245, 245, 240), 'c')
    # gavel
    gx = x + int(w * 0.80)
    gy = y + int(h * 0.68)
    fill(gx, gy, 22, 8, (120, 80, 40))
    line(gx + 11, gy + 8, gx + 18, gy + 22, (120, 80, 40))


def scene_gaza(x, y, w, h):
    _sky(x, y, w, h, (60, 66, 78), (110, 110, 118))
    for cx, cy, cr in ((0.22, 0.16, 16), (0.45, 0.10, 20), (0.72, 0.18, 15)):
        circle(x + int(w * cx), y + int(h * cy), cr, (52, 56, 66))
        circle(x + int(w * cx) + cr, y + int(h * cy) + 4, cr - 4, (52, 56, 66))
    for i in range(26):
        rx = x + (i * 37) % w
        ry = y + int(h * 0.28) + (i * 23) % int(h * 0.5)
        line(rx, ry, rx - 3, ry + 12, (180, 190, 205))
    for tx, tw in ((0.06, 0.26), (0.36, 0.26), (0.66, 0.26)):
        bx = x + int(w * tx)
        by = y + int(h * 0.86)
        bw = int(w * tw)
        polyfill([(bx, by), (bx + bw // 2, by - int(h * 0.26)), (bx + bw, by)],
                 (225, 222, 210))
        polyfill([(bx + bw // 2 - 6, by), (bx + bw // 2, by - 12),
                  (bx + bw // 2 + 6, by)], (90, 80, 70))
        line(bx + bw // 2, by - int(h * 0.26), bx + bw // 2, by - int(h * 0.26) - 8, (60, 60, 70))
    fill(x + int(w * 0.10), y + int(h * 0.92), int(w * 0.80), 4, (90, 120, 150))


def scene_nepal(x, y, w, h):
    _sky(x, y, w, h, (150, 190, 220), (235, 228, 205))
    # Himalaya: three peaks, snow caps
    for (px0, pw, ph) in ((0.00, 0.42, 0.52), (0.30, 0.46, 0.62), (0.62, 0.40, 0.46)):
        bx = x + int(w * px0)
        bw = int(w * pw)
        top = y + int(h * (0.78 - ph))
        polyfill([(bx, y + int(h * 0.78)), (bx + bw // 2, top), (bx + bw, y + int(h * 0.78))],
                 (90, 100, 120))
        polyfill([(bx + bw // 2 - bw // 6, top + int(h * ph * 0.28)),
                  (bx + bw // 2, top),
                  (bx + bw // 2 + bw // 6, top + int(h * ph * 0.28))],
                 (250, 250, 248))
    # flood wave + debris
    fy = y + int(h * 0.78)
    fill(x, fy, w, y + h - fy, (40, 80, 120))
    for i in range(8):
        wx = x + (i * 53) % w
        line(wx, fy + 6 + (i % 3) * 4, wx + 18, fy + 6 + (i % 3) * 4, (180, 210, 235))
    # broken house roof + tree in the water
    polyfill([(x + int(w * 0.14), fy + 10), (x + int(w * 0.22), fy - 2),
              (x + int(w * 0.30), fy + 10)], (140, 60, 40))
    line(x + int(w * 0.72), fy + 12, x + int(w * 0.76), fy - 8, (60, 50, 40))
    circle(x + int(w * 0.76), fy - 10, 6, (40, 90, 50))


def scene_chess(x, y, w, h):
    sq = w // 8
    for r in range(8):
        for c in range(8):
            col = (240, 232, 214) if (r + c) % 2 == 0 else (60, 48, 40)
            fill(x + c * sq, y + r * (h // 8), sq, h // 8, col)

    def piece(cx, cy, col, crown):
        circle(cx, cy, max(5, sq // 3), col)
        circle(cx, cy - max(4, sq // 4), max(3, sq // 5), col)
        if crown:
            polyfill([(cx - 5, cy - max(4, sq // 4) - 4), (cx - 2, cy - max(4, sq // 4) - 10),
                      (cx, cy - max(4, sq // 4) - 4), (cx + 2, cy - max(4, sq // 4) - 10),
                      (cx + 5, cy - max(4, sq // 4) - 4)], col)

    piece(x + 3 * sq + sq // 2, y + 6 * (h // 8) + (h // 16), (250, 248, 240), True)
    piece(x + 4 * sq + sq // 2, y + 1 * (h // 8) + (h // 16), (20, 16, 14), True)
    piece(x + 5 * sq + sq // 2, y + 5 * (h // 8) + (h // 16), (250, 248, 240), False)
    piece(x + 2 * sq + sq // 2, y + 2 * (h // 8) + (h // 16), (20, 16, 14), False)


def scene_cheetah(x, y, w, h):
    _sky(x, y, w, h, (250, 200, 120), (240, 170, 100))
    circle(x + int(w * 0.78), y + int(h * 0.22), max(5, h // 12), (250, 140, 60))
    # savanna ground + acacia
    fill(x, y + int(h * 0.62), w, int(h * 0.38), (200, 170, 90))
    for gx in (0.10, 0.88):
        tx = x + int(w * gx)
        line(tx, y + int(h * 0.62), tx, y + int(h * 0.34), (90, 70, 40))
        polyfill([(tx - 22, y + int(h * 0.34)), (tx + 22, y + int(h * 0.34)),
                  (tx, y + int(h * 0.28))], (60, 110, 50))
    # grass tufts
    for i in range(10):
        gx = x + (i * 47) % w
        gy = y + int(h * (0.86 + (i % 3) * 0.04))
        line(gx, gy, gx - 3, gy - 8, (120, 110, 40))
        line(gx, gy, gx + 3, gy - 8, (120, 110, 40))
    # cheetah: body, head, tail, spots
    bx = x + int(w * 0.30)
    by = y + int(h * 0.66)
    polyfill([(bx - 34, by + 8), (bx - 30, by - 10), (bx + 26, by - 12),
              (bx + 34, by + 2), (bx + 28, by + 10)], (220, 160, 60))
    circle(bx + 38, by - 8, 9, (220, 160, 60))
    circle(bx + 34, by - 15, 3, (220, 160, 60))
    circle(bx + 42, by - 15, 3, (220, 160, 60))
    circle(bx + 41, by - 8, 2, INK)
    line(bx - 34, by + 2, bx - 52, by - 12, (220, 160, 60))
    line(bx - 52, by - 12, bx - 56, by - 20, (220, 160, 60))
    for i in range(4):
        line(bx - 26 + i * 8, by - 8, bx - 26 + i * 8, by + 8, (180, 120, 40))
    for (sx, sy) in ((0.30, 0.62), (0.36, 0.60), (0.42, 0.63), (0.33, 0.66), (0.40, 0.66)):
        circle(x + int(w * sx), y + int(h * sy), 2, (60, 40, 20))

# ---------------------------------------------------------------- world map

MAP_LAND = [
    [(0.03, 0.20), (0.08, 0.08), (0.16, 0.06), (0.24, 0.10), (0.27, 0.20),
     (0.21, 0.27), (0.17, 0.38), (0.12, 0.36), (0.06, 0.28)],
    [(0.20, 0.43), (0.27, 0.40), (0.30, 0.50), (0.26, 0.63), (0.22, 0.55)],
    [(0.45, 0.13), (0.51, 0.09), (0.56, 0.15), (0.53, 0.22), (0.47, 0.20)],
    [(0.46, 0.30), (0.54, 0.28), (0.58, 0.37), (0.55, 0.48), (0.50, 0.50),
     (0.47, 0.40)],
    [(0.56, 0.07), (0.72, 0.05), (0.86, 0.09), (0.93, 0.17), (0.87, 0.26),
     (0.77, 0.30), (0.66, 0.26), (0.58, 0.19)],
    [(0.80, 0.47), (0.88, 0.45), (0.92, 0.51), (0.87, 0.56), (0.80, 0.54)],
]


def draw_map(x, y, w, h, pins):
    fill(x, y, w, h, NAVY)
    for cont in MAP_LAND:
        pts = [(x + int(fx * w), y + int(fy * h)) for (fx, fy) in cont]
        polyfill(pts, LAND)
    for (fx, fy) in ((0.76, 0.36), (0.79, 0.39), (0.82, 0.34)):
        circle(x + int(fx * w), y + int(fy * h), 3, LAND)
    for i in range(1, 4):
        vline(x + int(w * i / 4), y, h, (52, 62, 86), 1)
    for i in range(1, 3):
        hline(x, y + int(h * i / 3), w, (52, 62, 86), 1)
    for (fx, fy, num) in pins:
        px = x + int(fx * w)
        py = y + int(fy * h)
        circle(px, py, 8, RED)
        circle(px, py, 8, (245, 245, 240), filled=False)
        txt(SANSB, 8, px, py + 3, str(num), (245, 245, 240), 'c')

# ================= STORY DATA =================
# Every number verified to a source (see SOURCES.md). Status:
# OFFICIAL = primary source (KRX, RBI, FIDE, NSA, UN, WMO, PIB)
# CONFIRMED = Reuters / AP / Yonhap / UN agency
# REPORTED = single wire / named outlet, not independently confirmed
# CLAIM = asserted by one party, explicitly unverified

HEROES = [
 dict(n=1, place="SEOUL", region="E. ASIA", field="MARKETS", badge="\u22125.01%",
      status="OFFICIAL", src="KRX \u00b7 Yonhap",
      title="KOSPI crashes 5% on AI fears",
      body="Index closes at 5,241.55 after a WSJ report said OpenAI revenue trails its Q4 target; Samsung \u22126.07%, SK hynix \u22126.28%.",
      why="WHY IT MATTERS: A six-session rally ends in one afternoon.",
      scene=scene_kospi),
 dict(n=2, place="NEW YORK", region="GLOBAL", field="MARKETS", badge="<$50K",
      status="REPORTED", src="WSJ \u00b7 CoinDesk",
      title="Bitcoin falls below $50,000",
      body="Bitcoin sinks to $49,752, lowest since Jan 2024, after an NSA warning on encryption; ETFs shed $715.6m in a day.",
      why="WHY IT MATTERS: Fear, not a hack \u2014 no attack has been shown.",
      scene=scene_bitcoin),
 dict(n=3, place="KYIV", region="RUSSIA-UKRAINE", field="WAR", badge="2 DEAD",
      status="CONFIRMED", src="Reuters",
      title="Missiles hit Kyiv again",
      body="Ballistic missiles strike Friday evening, killing 2 and wounding 11; the city mourned 14 killed in the 2\u20133 Dec strikes.",
      why="WHY IT MATTERS: Three days of daytime strikes on the capital.",
      scene=scene_kyiv),
 dict(n=4, place="SAROV", region="RUSSIA-UKRAINE", field="DISASTER", badge="5 DEAD",
      status="REPORTED", src="Reuters \u00b7 TASS",
      title="Blast kills 5 at arms centre",
      body="Gunpowder charge self-detonates at a munitions shop in the closed nuclear-weapons city; no radiation, officials say.",
      why="WHY IT MATTERS: The bomb heart, breached from inside.",
      scene=scene_sarov),
 dict(n=5, place="MUMBAI", region="S. ASIA", field="ECONOMY", badge="+50 BPS",
      status="OFFICIAL", src="RBI \u00b7 Reuters",
      title="RBI hikes to 6% in jumbo move",
      body="Repo rate up 50bp to 6.00% \u2014 biggest since Sept 2022 \u2014 as Oct inflation hit 6.09%; GDP forecast raised to 7.5%.",
      why="WHY IT MATTERS: Five of six voted for the bigger hike.",
      scene=scene_rbi),
 dict(n=6, place="GAZA", region="MIDDLE EAST", field="CLIMATE", badge="20,000 TENTS",
      status="REPORTED", src="Reuters \u00b7 WHO",
      title="Storm drowns Gaza\u2019s tents",
      body="Winter storm floods or damages 20,000 tents at 67 sites, hitting 4,902 families; a boy of five drowned.",
      why="WHY IT MATTERS: Rain on ruins \u2014 and El Ni\u00f1o is coming.",
      scene=scene_gaza),
 dict(n=7, place="FORT HOOD", region="N. AMERICA", field="JUSTICE", badge="1ST SINCE 1961",
      status="CONFIRMED", src="USA Today \u00b7 AP",
      title="Firing squad set for today",
      body="Supreme Court declines to stop the 1pm CT execution of Nidal Hasan, killer of 13 in 2009 \u2014 first military execution since 1961.",
      why="WHY IT MATTERS: 65 years without a military execution.",
      scene=scene_forthood),
 dict(n=8, place="GREENBELT", region="N. AMERICA", field="JUSTICE", badge="6 MONTHS",
      status="CONFIRMED", src="AP \u00b7 CNN",
      title="Bolton jailed for secrets",
      body="Ex-national security adviser, 78, gets six months plus a $2.25m fine for sharing 1,000+ pages of classified notes with family.",
      why="WHY IT MATTERS: Prosecutors sought five years.",
      scene=scene_bolton),
 dict(n=9, place="BEIJING", region="E. ASIA", field="DIPLOMACY", badge="1\u20133 DEC",
      status="REPORTED", src="AP \u00b7 KCNA",
      title="Kim home after China visit",
      body="Kim Jong Un returns to Pyongyang after his first state visit to China, a 21-gun salute in Beijing and two days of talks with Xi.",
      why="WHY IT MATTERS: Beijing\u2019s embrace, no nukes mentioned.",
      scene=scene_kim),
 dict(n=10, place="CARACAS", region="LATIN AMERICA", field="POLITICS", badge="27 MONTHS",
      status="CONFIRMED", src="Associated Press",
      title="Gonz\u00e1lez comes home",
      body="Opposition leader Edmundo Gonz\u00e1lez, 77, lands at Maiquet\u00eda after 27 months in Spanish exile, greeted by Machado and crowds.",
      why="WHY IT MATTERS: The 2024 winner returns home.",
      scene=scene_gonzalez),
 dict(n=11, place="KATHMANDU", region="S. ASIA", field="DISASTER", badge="3,915 DEAD",
      status="CONFIRMED", src="Reuters",
      title="Nepal counts its missing dead",
      body="3,915 missing from the 26 Aug glacial flood declared dead, 623 of them foreigners; 1,464 bodies recovered.",
      why="WHY IT MATTERS: Families can finally claim death certificates.",
      scene=scene_nepal),
 dict(n=12, place="GENEVA", region="CENTRAL ASIA", field="SPORT", badge="5\u00bd\u20133\u00bd",
      status="OFFICIAL", src="FIDE \u00b7 ChessBase",
      title="Game 9 drawn, Sindarov leads",
      body="Gukesh and Sindarov draw Game 9 in 41 moves in Geneva; the challenger leads the title match 5\u00bd\u20133\u00bd with five games left.",
      why="WHY IT MATTERS: Five games left, Gukesh needs wins.",
      scene=scene_chess),
 dict(n=13, place="KUNO", region="S. ASIA", field="NATURE", badge="66 TOTAL",
      status="OFFICIAL", src="PIB \u00b7 IANS",
      title="Four cubs lift cheetahs to 66",
      body="Four cubs born at Kuno on International Cheetah Day take India\u2019s cheetah count to 66, including 47 born in India.",
      why="WHY IT MATTERS: Extinct in 1952, breeding again.",
      scene=scene_cheetah),
]

# Small stories: (n, place, region, field, badge, headline, source, status)
SMALL = [
 (14, "TOKYO", "E. ASIA", "MARKETS", "\u22122.70%", "Nikkei falls below 60,000 as AI sell-off spreads", "Yonhap", "CONFIRMED"),
 (15, "HONG KONG", "E. ASIA", "MARKETS", "\u22121.17%", "Hang Seng slips 1.17% to 22,272.52", "Yonhap", "CONFIRMED"),
 (16, "SEOUL", "E. ASIA", "MARKETS", "\u22125.92%", "KOSDAQ sinks 5.92% in the Seoul rout", "KRX", "OFFICIAL"),
 (17, "SEOUL", "E. ASIA", "MARKETS", "\u22126.07%", "Samsung falls 6.07% to 188,800 won", "KRX", "OFFICIAL"),
 (18, "SEOUL", "E. ASIA", "MARKETS", "\u22126.28%", "SK hynix drops 6.28% to 1.25m won", "KRX", "OFFICIAL"),
 (19, "WASHINGTON", "N. AMERICA", "TECH", "2 DEC", "NSA warns AI findings hit encryption", "NSA", "OFFICIAL"),
 (20, "NEW YORK", "N. AMERICA", "MARKETS", "$715.6M", "Bitcoin ETFs shed $715.6m in one day", "SoSoValue", "REPORTED"),
 (21, "KYIV", "RUSSIA-UKRAINE", "WAR", "33", "UN counts 33 dead in three days of strikes", "UN", "CONFIRMED"),
 (22, "KYIV", "RUSSIA-UKRAINE", "WAR", "1 EMBASSY", "German embassy damaged in Kyiv strike", "AP", "CONFIRMED"),
 (23, "KHARKIV", "RUSSIA-UKRAINE", "WAR", "6 DEAD", "Missile kills 6 at Kharkiv bus station", "AP", "CONFIRMED"),
 (24, "BRUSSELS", "E. EUROPE", "WAR", "\u20ac1.79BN", "EU sends \u20ac1.79bn for Ukraine drones, air defence", "EU Commission", "OFFICIAL"),
 (25, "BRUSSELS", "E. EUROPE", "WAR", "20 STATES", "EU and 19 states pledge shadow-fleet fight", "Agence Europe", "REPORTED"),
 (26, "\u00c7ORUM", "E. EUROPE", "DISASTER", "M5.5", "M5.5 quake shakes central T\u00fcrkiye, felt in Ankara", "AFAD", "OFFICIAL"),
 (27, "BEIRUT", "MIDDLE EAST", "CONFLICT", "3 HURT", "Grenade wounds 3 soldiers on Beirut airport road", "Al Jazeera", "CONFIRMED"),
 (28, "WASHINGTON", "MIDDLE EAST", "DIPLOMACY", "NO TALKS", "Vance aligns Gulf allies on Iran outreach", "Axios", "REPORTED"),
 (29, "SYRIA", "MIDDLE EAST", "CONFLICT", "IDF", "Israel says it struck armed suspects in Syria", "Reuters", "REPORTED"),
 (30, "BALASORE", "S. ASIA", "CRIME", "25 DEAD", "Hooch toll confirmed at 25 in Odisha", "PTI", "CONFIRMED"),
 (31, "DHAKA", "S. ASIA", "EDUCATION", "$350M", "ADB approves $350m for Bangladesh schools", "ADB", "REPORTED"),
 (32, "KUALA LUMPUR", "SE ASIA", "TRAVEL", "SURCHARGE", "AirAsia to add carbon surcharge on intl flights", "AirAsia", "REPORTED"),
 (33, "SYDNEY", "OCEANIA", "CYBER", "BREACH", "Woolworths hit by massive cyber breach", "The West", "REPORTED"),
 (34, "CALIFORNIA", "N. AMERICA", "CRIME", "ARREST", "FBI arrests Indian gangster Major Singh", "FBI", "REPORTED"),
 (35, "VITORIA", "W. EUROPE", "SPORT", "2\u20132", "Alav\u00e9s 2\u20132 Espanyol; late penalty rescues point", "LaLiga", "OFFICIAL"),
 (36, "BARCELONA", "W. EUROPE", "SPORT", "2\u20131", "Barcelona beat Atl\u00e9tico 2\u20131 to stretch lead", "LaLiga", "OFFICIAL"),
 (37, "MANCHESTER", "W. EUROPE", "SPORT", "2\u20130", "Man City beat Leeds 2\u20130 at the Etihad", "Premier League", "OFFICIAL"),
 (38, "LONDON", "W. EUROPE", "SPORT", "1\u20131", "Tottenham held 1\u20131 by Fulham in derby", "Premier League", "OFFICIAL"),
 (39, "NEWCASTLE", "W. EUROPE", "SPORT", "2\u20131", "Newcastle beat Man Utd 2\u20131; United 19th", "Premier League", "OFFICIAL"),
 (40, "BRENTFORD", "W. EUROPE", "SPORT", "1\u20131", "Brentford hold Arsenal 1\u20131, late equaliser", "Premier League", "OFFICIAL"),
 (41, "NEW YORK", "SUB-SAHARAN", "AID", "$2.8BN", "UN seeks $2.8bn as famine signs flash red", "UN", "OFFICIAL"),
 (42, "GENEVA", "GLOBAL", "CLIMATE", "~100%", "El Ni\u00f1o near-100% to run past March 2027", "WMO", "OFFICIAL"),
 (43, "GENEVA", "GLOBAL", "CLIMATE", "49M", "El Ni\u00f1o may push 49m into hunger by 2027", "WMO", "OFFICIAL"),
 (44, "ROME", "GLOBAL", "CLIMATE", "5 DEC", "World Soil Day, International Volunteer Day", "UN", "OFFICIAL"),
 (45, "MUMBAI", "S. ASIA", "ECONOMY", "6.09%", "India Oct inflation 6.09%, above RBI band", "RBI", "OFFICIAL"),
 (46, "GUANARE", "LATIN AMERICA", "POLITICS", "TODAY", "Gonz\u00e1lez, Machado due at Coromoto pilgrimage", "AP", "REPORTED"),
]

# Stat strip: (big number, superscript story n, label)
STRIP = [
 ("\u22125.01%", "1", "KOSPI"),
 ("<$50K", "2", "BITCOIN"),
 ("3,915", "11", "NEPAL DEAD"),
 ("+50 BPS", "5", "RBI HIKE"),
 ("$2.8BN", "41", "HORN GAP"),
]
# UTC timeline: (time, text)
TIMELINE = [
 ("00:00", "Seoul opens; KOSPI rout begins"),
 ("04:30", "RBI hikes repo to 6.00%"),
 ("06:30", "KOSPI closes 5,241.55, \u22125.01%"),
 ("14:00", "Chess Game 9 begins, Geneva"),
 ("19:49", "Ballistic missiles hit Kyiv"),
]

# ================= LAYOUT =================
M = 14
WHITE = (255, 255, 255)
LTXT = (200, 205, 225)
SALMON = (255, 120, 90)

# Map pins as fractions of the stylised map in draw_map()
PINS = [(0.85, 0.16, 1), (0.14, 0.28, 2), (0.52, 0.14, 3), (0.58, 0.10, 4),
        (0.68, 0.28, 5), (0.60, 0.24, 6), (0.10, 0.32, 7), (0.24, 0.44, 10),
        (0.72, 0.22, 11), (0.48, 0.15, 12), (0.66, 0.26, 13), (0.90, 0.55, 33),
        (0.52, 0.48, 41)]


def _trunc(font, px, s, maxw):
    while tw(font, px, s) > maxw and len(s) > 4:
        s = s[:-1]
    return s


def hero_card(x, y, w, h, hd, big=False):
    x, y, w, h = int(x), int(y), int(w), int(h)
    fill(x, y, w, h, PAPER)
    rect(x, y, w, h, RULE, 1)
    sh = 44 if big else 38
    hd['scene'](x + 1, y + 1, w - 2, sh)
    kb = y + sh + 12
    kick = f"{hd['n']} \u00b7 {hd['place']} \u00b7 {hd['region']} \u00b7 {hd['field']}"
    txt(SANSB, 10, x + 6, kb, kick, RED)
    bw = tw(SANSB, 9, hd['badge']) + 10
    stw = tw(SANSB, 10, hd['status'])
    if tw(SANSB, 10, kick) + 6 + stw + bw + 16 <= w - 12:
        stcol = DARKRED if hd['status'] == 'CLAIM' else NAVY
        txt(SANSB, 10, x + 6 + tw(SANSB, 10, kick) + 6, kb, hd['status'], stcol)
    fill(x + w - bw - 5, kb - 10, bw, 12, RED)
    txt(SANSB, 9, x + w - bw - 5 + bw / 2, kb, hd['badge'], WHITE, 'c')
    tsz = 15 if big else 12
    title = _trunc(SERIFB, tsz, hd['title'], w - 12)
    if title != hd['title']:
        title = _trunc(SERIFB, tsz, hd['title'][:-1], w - 12) + "\u2026"
    hb = kb + tsz + 4
    txt(SERIFB, tsz, x + 6, hb, title, INK)
    bsz = 10
    by = hb + bsz + 3
    for ln in wrap(SANS, bsz, hd['body'], w - 12)[:2]:
        txt(SANS, bsz, x + 6, by, ln, INK)
        by += bsz + 2
    srcw = tw(SANS, 10, hd['src'])
    why = _trunc(SANS, 10, hd['why'], w - 12 - srcw - 10)
    if why != hd['why']:
        why = _trunc(SANS, 10, hd['why'][:-1], w - 12 - srcw - 10) + "\u2026"
    txt(SANS, 10, x + 6, by + 2, why, NAVY)
    txt(SANS, 10, x + w - 6, y + h - 6, hd['src'], SOFT, 'r')


def write_png(path):
    raw = bytearray()
    for yy in range(H):
        raw.append(0)
        raw += buf[yy * W * 3:(yy + 1) * W * 3]

    def chunk(tag, data):
        c = struct.pack('>I', len(data)) + tag + data
        return c + struct.pack('>I', zlib.crc32(tag + data) & 0xffffffff)

    ihdr = struct.pack('>IIBBBBB', W, H, 8, 2, 0, 0, 0)
    png = b'\x89PNG\r\n\x1a\n'
    png += chunk(b'IHDR', ihdr)
    png += chunk(b'IDAT', zlib.compress(bytes(raw), 6))
    png += chunk(b'IEND', b'')
    with open(path, 'wb') as f:
        f.write(png)


def main():
    fill(0, 0, W, H, CREAM)
    n_stories = len(HEROES) + len(SMALL)
    regions = sorted({h['region'] for h in HEROES} | {s[2] for s in SMALL})
    fields = sorted({h['field'] for h in HEROES} | {s[3] for s in SMALL})
    # ---- masthead ----
    txt(SANSB, 10, M, 26, "SATURDAY", INK)
    txt(SANSB, 10, W - M, 26, "PRICE $2", INK, 'r')
    txt(SERIFB, 58, W / 2, 66, "THE WORLD", INK, 'c')
    hline(M, 80, W - 2 * M, DARKRED, 2)
    spec = (f"{n_stories} STORIES \u00b7 {len(regions)} REGIONS \u00b7 {len(fields)} FIELDS "
            f"\u00b7 ALL DATED 5 DEC 2026")
    txt(SANSB, 11, W / 2, 94, spec, DARKRED, 'c')
    meta = ("SATURDAY, 5 DECEMBER 2026 \u00b7 EDITION No. 339 \u00b7 SEOUL \u00b7 WASHINGTON "
            "\u00b7 KYIV \u00b7 CARACAS")
    txt(SANS, 10, W / 2, 108, meta, SOFT, 'c')
    # ---- stat strip ----
    sy, sh2 = 118, 40
    fill(M, sy, W - 2 * M, sh2, NAVY)
    cw = (W - 2 * M) / len(STRIP)
    for i, (num, sup, lab) in enumerate(STRIP):
        cx = M + i * cw
        txt(SERIFB, 20, cx + 8, sy + 26, num, WHITE)
        txt(SANSB, 9, cx + 8 + tw(SERIFB, 20, num) + 1, sy + 18, sup, SALMON)
        txt(SANSB, 10, cx + 8, sy + 37, lab, LTXT)
        if i:
            vline(cx, sy + 5, sh2 - 10, (90, 100, 140), 1)
    # ---- UTC timeline ----
    ty = 172
    txt(SANSB, 10, M, ty, "UTC", RED)
    tx = M + 26
    for t, s in TIMELINE:
        txt(SANSB, 10, tx, ty, t, INK)
        tx += tw(SANSB, 10, t) + 4
        txt(SANS, 10, tx, ty, s, SOFT)
        tx += tw(SANS, 10, s) + 14
        if tx > W - M - 60:
            break
    # ---- heroes ----
    hy = 178
    hero_card(M, hy, 490, 118, HEROES[0], big=True)
    hero_card(M + 506, hy, 490, 118, HEROES[1], big=True)
    hy += 122
    hero_card(M, hy, 490, 118, HEROES[2], big=True)
    hero_card(M + 506, hy, 490, 118, HEROES[3], big=True)
    hy += 122
    colw = 320
    gap = (W - 2 * M - 3 * colw) / 2
    for row in range(3):
        for col in range(3):
            hd = HEROES[4 + row * 3 + col]
            hero_card(M + col * (colw + gap), hy, colw, 110, hd)
        hy += 114
    # ---- map + checks ----
    my = hy + 4
    draw_map(M, my, 620, 82, PINS)
    txt(SANSB, 9, M + 4, my + 78, "THE WORLD \u00b7 PINS MATCH STORY NUMBERS", LTXT)
    bx = M + 636
    bw = W - M - bx
    fill(bx, my, bw, 39, PAPER)
    rect(bx, my, bw, 39, RULE, 1)
    txt(SANSB, 10, bx + 6, my + 13, "DATE CHECK", DARKRED)
    para(SANS, 8, bx + 6, my + 24,
         "Stories reported 5 Dec; events dated 2\u20135 Dec. EXCLUDED: World Cup "
         "draw (5 Dec 2025).",
         bw - 12, INK, leading=10)
    fill(bx, my + 43, bw, 39, PAPER)
    rect(bx, my + 43, bw, 39, RULE, 1)
    txt(SANSB, 10, bx + 6, my + 56, "HOW SURE", DARKRED)
    para(SANS, 8, bx + 6, my + 67,
         "OFFICIAL: KRX \u00b7 RBI \u00b7 FIDE \u00b7 NSA \u00b7 UN \u00b7 WMO. CONFIRMED: "
         "Reuters \u00b7 AP \u00b7 Yonhap. REPORTED: wire. CLAIM: unverified.",
         bw - 12, INK, leading=10)
    # ---- ALSO ON list ----
    ay = my + 86
    txt(SANSB, 10, M, ay + 10, "ALSO ON THIS DAY \u2014 33 MORE STORIES", DARKRED)
    srcs = ("Sources: Reuters \u00b7 AP \u00b7 Yonhap \u00b7 KRX \u00b7 RBI \u00b7 FIDE "
            "\u00b7 NSA \u00b7 UN \u00b7 WMO \u00b7 PIB")
    txt(SANS, 9, W - M, ay + 11, srcs, SOFT, 'r')
    hline(M, ay + 14, W - 2 * M, DARKRED, 1)
    ly = ay + 22
    colw2 = 320
    gap2 = (W - 2 * M - 3 * colw2) / 2
    for i, s in enumerate(SMALL):
        col = i // 11
        row = i % 11
        x = int(M + col * (colw2 + gap2))
        y = ly + row * 13
        n, place, region, field, badge, head, src, status = s
        fill(x, y, 15, 12, RED)
        txt(SANSB, 9, x + 7.5, y + 10, str(n), WHITE, 'c')
        tx2 = x + 19
        bw2 = tw(SANSB, 10, badge)
        txt(SANSB, 10, tx2, y + 10, badge, DARKRED)
        avail = colw2 - 19 - bw2 - 4 - tw(SANS, 10, src) - 8
        hh = _trunc(SANS, 10, head, avail)
        if hh != head:
            hh = _trunc(SANS, 10, head[:-1], avail) + "\u2026"
        txt(SANS, 10, tx2 + bw2 + 4, y + 10, hh, INK)
        txt(SANS, 10, x + colw2, y + 10, src, SOFT, 'r')
    out = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(out, exist_ok=True)
    write_png(os.path.join(out, "entry.png"))
    print(f"wrote {os.path.join(out, 'entry.png')}  stories={n_stories} "
          f"regions={len(regions)} fields={len(fields)}")


if __name__ == "__main__":
    main()
