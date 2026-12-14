#!/usr/bin/env python3
"""
Zero-dependency procedural generator for the "PLOP" rainy neon street-corner
diorama (see Gemini_Generated_Image_*.jpeg), written as a byte-minified ASCII
STL that fits inside a GitHub README ```stl fence.

Layout follows the reference image, viewed from the street (camera at -Y,
looking +Y, Z up):
  * centre: corner block with storefront + window grid, a set-back louvered
    upper section, an open steel scaffold, and the outlined blackletter
    "PLOP" neon sign (outer tube + proud inner inline tube, rising baseline)
  * behind: two tall dark towers with spandrel bands
  * left: tall building with projecting vertical blade signs
  * right: rounded (octagonal) tower with ledges and blade signs
  * street: scramble crosswalks, cars, pedestrians with umbrellas, puddle
    ripple rings, traffic-light and street-lamp poles, sagging overhead wires
  * air: three flying cars and slanted rain streaks

Byte minification: coordinates are quantised to 1/20 unit and written as
integers ("vertex -243 88 410"), normals to 2 decimals with zeros stripped,
no indentation. Triangles that collapse under quantisation are dropped.

Usage:
  python3 gen_plop_stl.py [--out plop_shibuya.stl] [--max-kb 450] [--up z|y]
"""

import argparse
import math
import sys
from pathlib import Path

# Output scale and precision. GitHub's viewer uses a fixed near plane of 0.01
# file units, so depth-buffer precision near the model is roughly
# (4.3 * radius)^2 / (0.01 * 2^24) file units: it gets worse as the model gets
# bigger in file units. At SCALE = 2 (radius ~55 units) that is ~0.16 scene
# units, fine enough to keep the inner neon tube (0.3 in front of the outer
# tube) and the dark backdrop from z-fighting. One decimal = 0.05 precision.
# (A large scale would also shrink the viewer's fixed 10-unit floor grid, but
# it breaks depth sorting, so the grid stays: sparse lines ~5 units apart.)
SCALE = 2
COORD_DECIMALS = 1


# --------------------------------------------------------------------------
# vector helpers
# --------------------------------------------------------------------------
def sub(a, b):
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def add(a, b):
    return (a[0] + b[0], a[1] + b[1], a[2] + b[2])


def mul(a, s):
    return (a[0] * s, a[1] * s, a[2] * s)


def cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def length(v):
    return math.sqrt(v[0] * v[0] + v[1] * v[1] + v[2] * v[2])


def norm(v):
    l = length(v)
    return (v[0] / l, v[1] / l, v[2] / l) if l > 1e-12 else (0.0, 0.0, 0.0)


class Mesh:
    def __init__(self):
        self.tris = []

    def tri(self, a, b, c):
        self.tris.append((a, b, c))

    def quad(self, a, b, c, d):
        # counter-clockwise seen from the outside
        self.tris.append((a, b, c))
        self.tris.append((a, c, d))

    # ----------------------------------------------------------------------
    def box(self, cx, cy, cz, sx, sy, sz, yaw=0.0, pitch=0.0, skip=()):
        """Oriented box. pitch rotates about local X, then yaw about Z.
        skip: faces to omit, any of '-x','+x','-y','+y','-z','+z'
        (used for faces buried in walls/ground to save triangles)."""
        hx, hy, hz = sx * 0.5, sy * 0.5, sz * 0.5
        cyw, syw = math.cos(yaw), math.sin(yaw)
        cp, sp = math.cos(pitch), math.sin(pitch)

        def P(x, y, z):
            y, z = y * cp - z * sp, y * sp + z * cp
            return (cx + x * cyw - y * syw, cy + x * syw + y * cyw, cz + z)

        v = [P(-hx, -hy, -hz), P(hx, -hy, -hz), P(hx, hy, -hz), P(-hx, hy, -hz),
             P(-hx, -hy, hz), P(hx, -hy, hz), P(hx, hy, hz), P(-hx, hy, hz)]
        faces = {
            "-z": (0, 3, 2, 1), "+z": (4, 5, 6, 7),
            "-y": (0, 1, 5, 4), "+x": (1, 2, 6, 5),
            "+y": (2, 3, 7, 6), "-x": (3, 0, 4, 7),
        }
        for k, (a, b, c, d) in faces.items():
            if k not in skip:
                self.quad(v[a], v[b], v[c], v[d])

    def prism(self, base, top, r, sides, cap_bottom=True, cap_top=True, r_top=None):
        """Vertical-ish n-gon prism / frustum from point base to point top."""
        r_top = r if r_top is None else r_top
        axis = norm(sub(top, base))
        ref = (1.0, 0.0, 0.0) if abs(axis[0]) < 0.9 else (0.0, 1.0, 0.0)
        u = norm(cross(axis, ref))
        w = cross(axis, u)
        ra, rb = [], []
        for i in range(sides):
            t = 2 * math.pi * i / sides
            o = add(mul(u, math.cos(t)), mul(w, math.sin(t)))
            ra.append(add(base, mul(o, r)))
            rb.append(add(top, mul(o, r_top)))
        for i in range(sides):
            j = (i + 1) % sides
            if r_top > 1e-6:
                self.quad(ra[i], ra[j], rb[j], rb[i])
            else:
                self.tri(ra[i], ra[j], top)
        if cap_bottom:
            for i in range(1, sides - 1):
                self.tri(ra[0], ra[i + 1], ra[i])
        if cap_top and r_top > 1e-6:
            for i in range(1, sides - 1):
                self.tri(rb[0], rb[i], rb[i + 1])

    def tube_xz(self, pts2d, y, r, sides, closed=True, z0=0.0, x0=0.0):
        """Mitered n-gon tube following a polyline that lies in the XZ plane
        at depth y (the sign plane). Shared rings at joints: 2*sides tris per
        segment, no internal caps. Open ends get diamond (pyramid) finials."""
        pts = [(x0 + p[0], z0 + p[1]) for p in pts2d]
        n = len(pts)
        rings = []
        for i in range(n):
            if closed:
                pa, pb = pts[i - 1], pts[(i + 1) % n]
            else:
                pa = pts[max(i - 1, 0)]
                pb = pts[min(i + 1, n - 1)]
            p = pts[i]
            d1 = (p[0] - pa[0], p[1] - pa[1]) if (closed or i > 0) else (pb[0] - p[0], pb[1] - p[1])
            d2 = (pb[0] - p[0], pb[1] - p[1]) if (closed or i < n - 1) else d1
            l1 = math.hypot(*d1) or 1.0
            l2 = math.hypot(*d2) or 1.0
            n1 = (-d1[1] / l1, d1[0] / l1)
            n2 = (-d2[1] / l2, d2[0] / l2)
            m = (n1[0] + n2[0], n1[1] + n2[1])
            lm = math.hypot(*m)
            if lm < 1e-6:
                m, s = n1, 1.0
            else:
                m = (m[0] / lm, m[1] / lm)
                s = 1.0 / max(0.45, m[0] * n1[0] + m[1] * n1[1])  # miter, clamped
            ring = []
            for k in range(sides):
                t = 2 * math.pi * (k + 0.5) / sides
                a = math.cos(t) * r * s
                b = math.sin(t) * r
                ring.append((p[0] + m[0] * a, y + b, p[1] + m[1] * a))
            rings.append(ring)
        segs = n if closed else n - 1
        for i in range(segs):
            A, B = rings[i], rings[(i + 1) % n]
            for k in range(sides):
                kk = (k + 1) % sides
                self.quad(A[k], B[k], B[kk], A[kk])
        if not closed:
            for idx, nxt, sign in ((0, 1, -1), (n - 1, n - 2, -1)):
                p, q = pts[idx], pts[nxt]
                d = (p[0] - q[0], p[1] - q[1])
                ld = math.hypot(*d) or 1.0
                tip = (p[0] + d[0] / ld * r * 1.6, y, p[1] + d[1] / ld * r * 1.6)
                ring = rings[idx]
                for k in range(sides):
                    kk = (k + 1) % sides
                    if idx == 0:
                        self.tri(tip, ring[kk], ring[k])
                    else:
                        self.tri(tip, ring[k], ring[kk])

    def tube3d(self, pts, r, sides=3):
        """Simple open polyline tube in 3D (wires). Rings use a fixed frame."""
        rings = []
        for i, p in enumerate(pts):
            a = pts[max(i - 1, 0)]
            b = pts[min(i + 1, len(pts) - 1)]
            t = norm(sub(b, a))
            ref = (0.0, 0.0, 1.0) if abs(t[2]) < 0.9 else (1.0, 0.0, 0.0)
            u = norm(cross(t, ref))
            w = cross(t, u)
            rings.append([add(p, add(mul(u, math.cos(2 * math.pi * k / sides) * r),
                                     mul(w, math.sin(2 * math.pi * k / sides) * r)))
                          for k in range(sides)])
        for i in range(len(pts) - 1):
            A, B = rings[i], rings[i + 1]
            for k in range(sides):
                kk = (k + 1) % sides
                self.quad(A[k], A[kk], B[kk], B[k])  # outward: viewer culls back faces

    def ridge(self, cx, cy, z, length, width, h, yaw=0.0):
        """Shallow gable strip lying on the ground (crosswalk stripe). A flat
        top would share the ground's normal and vanish under the viewer's
        single material; the two tilted faces shade differently."""
        c, s = math.cos(yaw), math.sin(yaw)

        def P(u, v, zz):  # u across, v along
            return (cx + u * c - v * s, cy + u * s + v * c, zz)
        w, L = width * 0.5, length * 0.5
        a0, a1 = P(-w, -L, z), P(-w, L, z)
        m0, m1 = P(0, -L, z + h), P(0, L, z + h)
        b0, b1 = P(w, -L, z), P(w, L, z)
        self.quad(a0, m0, m1, a1)
        self.quad(m0, b0, b1, m1)

    def ripple(self, cx, cy, z, r, w, h, segs):
        """Puddle ripple: ring with a raised crest (inner + outer slopes)."""
        for i in range(segs):
            a0 = 2 * math.pi * i / segs
            a1 = 2 * math.pi * (i + 1) / segs
            pts = []
            for rr, zz in ((r - w, z), (r, z + h), (r + w, z)):
                pts.append(((cx + math.cos(a0) * rr, cy + math.sin(a0) * rr, zz),
                            (cx + math.cos(a1) * rr, cy + math.sin(a1) * rr, zz)))
            for (p0, p1), (q0, q1) in ((pts[0], pts[1]), (pts[1], pts[2])):
                self.quad(p0, q0, q1, p1)


# --------------------------------------------------------------------------
# blackletter glyph outlines (x right, z up; local units, cap height ~8)
# Fraktur cues: 45-degree broken bows, forked/diamond ascenders, heel spurs.
# Each glyph = list of closed polygons (outer outline, then counters).
# --------------------------------------------------------------------------
GLYPH_P = [
    [(0.7, -0.8), (1.5, 0.1), (1.5, 2.9), (3.2, 2.9), (4.3, 3.9), (4.5, 6.4),
     (3.5, 7.7), (1.8, 7.9), (1.0, 8.9), (0.3, 7.8), (-0.5, 7.2), (0.3, 6.8),
     (0.3, 4.6), (-0.3, 4.2), (0.3, 3.8), (0.3, 0.9), (-0.4, 0.3)],
    [(2.0, 3.8), (3.0, 3.8), (3.6, 4.4), (3.7, 6.1), (3.1, 6.9), (2.0, 6.9)],
]
GLYPH_L = [
    [(0.3, 1.0), (0.3, 6.9), (-0.4, 7.5), (0.7, 8.8), (1.6, 7.9), (2.6, 8.4),
     (2.2, 7.3), (1.5, 6.9), (1.5, 1.4), (3.3, 1.3), (4.2, 2.3), (4.1, 0.6),
     (3.3, -0.1), (0.9, 0.1), (0.2, -0.6), (-0.3, 0.4)],
]
GLYPH_O = [
    [(1.2, -0.1), (3.3, 0.0), (4.5, 1.2), (4.6, 6.1), (3.6, 7.8), (1.6, 8.0),
     (0.7, 8.8), (0.4, 7.4), (0.0, 6.6), (0.0, 1.5)],
    [(1.4, 1.0), (2.9, 1.0), (3.5, 1.8), (3.5, 5.8), (2.9, 6.9), (1.7, 7.0),
     (1.1, 6.2), (1.1, 1.6)],
]


def signed_area(poly):
    a = 0.0
    for i in range(len(poly)):
        x0, z0 = poly[i - 1]
        x1, z1 = poly[i]
        a += x0 * z1 - x1 * z0
    return a * 0.5


def offset_poly(poly, d):
    """Miter-offset a closed polygon by d toward its interior side if d>0
    (interior determined from winding). Miter length is clamped."""
    ccw = signed_area(poly) > 0
    out = []
    n = len(poly)
    for i in range(n):
        p, a, b = poly[i], poly[i - 1], poly[(i + 1) % n]
        e1 = (p[0] - a[0], p[1] - a[1])
        e2 = (b[0] - p[0], b[1] - p[1])
        l1, l2 = math.hypot(*e1) or 1, math.hypot(*e2) or 1
        # left normals point inside for CCW polygons
        n1 = (-e1[1] / l1, e1[0] / l1)
        n2 = (-e2[1] / l2, e2[0] / l2)
        if not ccw:
            n1, n2 = (-n1[0], -n1[1]), (-n2[0], -n2[1])
        m = (n1[0] + n2[0], n1[1] + n2[1])
        lm = math.hypot(*m) or 1
        m = (m[0] / lm, m[1] / lm)
        s = min(2.0, 1.0 / max(0.3, m[0] * n1[0] + m[1] * n1[1]))
        out.append((p[0] + m[0] * d * s, p[1] + m[1] * d * s))
    return out


def build_sign(mesh, y_plane, scale=1.62):
    """Outlined double-tube neon PLOP: outer glass tube on every outline and
    a thinner inline tube inset into the stroke body, standing proud toward
    the viewer. Baseline rises left->right like the reference."""
    glyphs = [(GLYPH_P, -17.6, 18.4, 1.00), (GLYPH_L, -8.6, 19.3, 1.00),
              (GLYPH_O, 0.4, 20.2, 1.02), (GLYPH_P, 9.4, 20.9, 1.10)]
    for polys, gx, gz, gs in glyphs:
        s = scale * gs
        for pi, poly in enumerate(polys):
            P = [(x * s, z * s) for x, z in poly]
            mesh.tube_xz(P, y_plane, 0.34, 6, closed=True, x0=gx, z0=gz)
            # outer outline: inset inward; counters: inset outward into body
            if pi > 0:
                continue  # counters: outer tube only (budget)
            inline = offset_poly(P, 0.6)
            mesh.tube_xz(inline, y_plane - 0.3, 0.18, 3, closed=True, x0=gx, z0=gz)


# --------------------------------------------------------------------------
# scene
# --------------------------------------------------------------------------
def lcg(seed):
    """Deterministic pseudo-random stream (layout jitter only)."""
    state = seed & 0xFFFFFFFF
    while True:
        state = (1664525 * state + 1013904223) & 0xFFFFFFFF
        yield state / 4294967296.0


def facade_grid(m, x0, x1, z0, z1, y_face, col_step, floor_step, depth=0.35, facing=-1):
    """Proud mullions + spandrels on a wall facing -Y (facing=-1) so window bays
    read as recessed. Back faces are buried in the wall and skipped."""
    back = "+y" if facing < 0 else "-y"
    yc = y_face + facing * depth * 0.5
    z = z0 + floor_step
    while z < z1 - 0.1:
        m.box((x0 + x1) / 2, yc, z, x1 - x0, depth, 0.45, skip=(back,))
        z += floor_step
    x = x0 + col_step
    while x < x1 - 0.1:
        m.box(x, yc, (z0 + z1) / 2, 0.28, depth * 0.8, z1 - z0, skip=(back, "-z", "+z"))
        x += col_step


def facade_grid_x(m, y0, y1, z0, z1, x_face, col_step, floor_step, facing, depth=0.35):
    """Same as facade_grid for walls facing -X / +X."""
    back = "+x" if facing < 0 else "-x"
    xc = x_face + facing * depth * 0.5
    z = z0 + floor_step
    while z < z1 - 0.1:
        m.box(xc, (y0 + y1) / 2, z, depth, y1 - y0, 0.45, skip=(back,))
        z += floor_step
    y = y0 + col_step
    while y < y1 - 0.1:
        m.box(xc, y, (z0 + z1) / 2, depth * 0.8, 0.28, z1 - z0, skip=(back, "-z", "+z"))
        y += col_step


def pedestrian(m, x, y, rnd, umbrella=True):
    """Coat/legs as one tapered block, head only when no umbrella hides it,
    umbrella as a 6-gon cone with its underside closed."""
    h = 1.55 + next(rnd) * 0.3
    m.box(x, y, h * 0.45, 0.5, 0.3, h * 0.9, skip=("-z",))
    if umbrella:
        top = h + 0.65
        m.prism((x, y, top - 0.45), (x, y, top), 0.95, 6, cap_bottom=True, r_top=0.0)
    else:
        m.box(x, y, h * 0.97, 0.24, 0.24, 0.24, skip=("-z",))


def car(m, x, y, yaw):
    c, s = math.cos(yaw), math.sin(yaw)
    m.box(x, y, 0.55, 3.9, 1.7, 0.7, yaw=yaw, skip=("-z",))
    m.box(x - 0.2 * c, y - 0.2 * s, 1.15, 2.1, 1.5, 0.55, yaw=yaw, skip=("-z",))
    # headlights / bumper lip catching light
    m.box(x + 1.98 * c, y + 1.98 * s, 0.6, 0.12, 1.4, 0.18, yaw=yaw, skip=("-z",))


def spinner(m, x, y, z, yaw, s=1.0):
    """Flying car: wedge fuselage, canopy, two thruster pods underneath."""
    c, sn = math.cos(yaw), math.sin(yaw)
    m.box(x, y, z, 4.2 * s, 1.9 * s, 0.6 * s, yaw=yaw)
    m.box(x - 0.3 * s * c, y - 0.3 * s * sn, z + 0.48 * s, 2.0 * s, 1.5 * s, 0.45 * s, yaw=yaw, skip=("-z",))
    m.box(x + 2.3 * s * c, y + 2.3 * s * sn, z - 0.05 * s, 0.6 * s, 1.6 * s, 0.35 * s, yaw=yaw)  # nose
    for side in (-1, 1):
        px = x + side * 0.0 - 1.1 * s * sn * side
        py = y + 1.1 * s * c * side
        m.prism((px, py, z - 0.65 * s), (px, py, z - 0.25 * s), 0.38 * s, 5, cap_top=False)


# Everything lives inside one sphere: GitHub's viewer puts its camera at
# 5 x the model's bounding-sphere radius (measured to the farthest vertex),
# so a round "snow-globe" composition fills the frame ~1.4x more than a
# rectangular block of the same content.
GLOBE_C = (0.0, 7.0, 20.0)
GLOBE_R = 26.0


def ground_r(z=0.0):
    """Radius of the globe's horizontal cross-section at height z."""
    return math.sqrt(max(GLOBE_R ** 2 - (z - GLOBE_C[2]) ** 2, 0.0))


def build_scene():
    m = Mesh()
    rnd = lcg(1337)
    cx, cy, _ = GLOBE_C
    gr = ground_r(-0.8) - 0.1

    # ---- round street plinth ---------------------------------------------
    m.prism((cx, cy, -0.8), (cx, cy, 0.0), gr, 20)
    m.prism((cx, cy + 4.0, 0.0), (cx, cy + 4.0, 0.3), 11.0, 12, cap_bottom=False)  # corner sidewalk

    # ---- scramble crosswalks (low gable ridges) --------------------------
    for i in range(-7, 8):                               # main crossing
        m.ridge(i * 1.35, 0.6, 0.0, 3.4, 0.7, 0.07)
    for i in range(-3, 4):                               # side crossings
        for sx in (-12.0, 12.0):
            m.ridge(sx, i * 1.3 + 7.0, 0.0, 3.0, 0.7, 0.07, yaw=math.pi / 2)
    for i in range(-3, 4):                               # foreground diagonals
        m.ridge(-7 + i * 0.95, -4.6 - i * 0.5, 0.0, 3.0, 0.6, 0.07, yaw=-0.92)
        m.ridge(7 + i * 0.95, -4.6 + i * 0.5, 0.0, 3.0, 0.6, 0.07, yaw=0.92)

    # ---- hero corner block --------------------------------------------------
    m.box(0, 11, 8.5, 22, 12, 17, skip=("-z",))
    m.box(0, 4.85, 1.9, 21.6, 0.3, 3.4, skip=("+y", "-z"))   # storefront glass, recessed
    m.box(0, 4.6, 3.9, 22.4, 0.8, 0.5)                       # awning ledge
    facade_grid(m, -11, 11, 4.2, 17, 5.0, 2.0, 2.6)

    # upper set-back section. GitHub's viewer lights the model from the
    # camera, so faces pointing at the viewer glare white. Behind the sign
    # there is no such face: a horizontal zig-zag skin whose panels sit ~70
    # deg off the view axis renders dark, and the tube crests (which face the
    # camera) read as the brightest thing on screen.
    m.box(0, 14.5, 27.0, 22, 5, 20, skip=("-z", "-y"))
    zig_h = 0.55
    zig_d = zig_h / math.tan(math.radians(20))
    z = 17.2
    k = 0
    while z < 37.0:
        y0 = 9.0 + (zig_d if k % 2 else 0.0)
        y1 = 9.0 + (0.0 if k % 2 else zig_d)
        a0, a1 = (-17.6, y0, z), (17.6, y0, z)
        b0, b1 = (-17.6, y1, z + zig_h), (17.6, y1, z + zig_h)
        m.quad(a0, a1, b1, b0)  # normal always toward -Y (the camera)
        z += zig_h
        k += 1

    # ---- open steel scaffold carrying the sign ------------------------------
    ys = 6.2
    for x in range(-17, 19, 2):
        m.box(x, ys, 27.2, 0.24, 0.24, 19.6, skip=("-z", "+y"))
        if x % 4 == 1 and -11 <= x <= 11:
            m.box(x, (ys + 10.0) / 2, 35.0, 0.16, 10.0 - ys, 0.16, skip=("-x", "+x"))  # tie-back
    for z in (17.4, 21.4, 25.4, 29.4, 33.4, 37.0):
        m.box(0.0, ys, z, 34.4, 0.2, 0.2, skip=("-x", "+x"))
    for x in range(-17, 17, 4):                           # X-bracing
        m.tube3d([(x, ys + 0.1, 17.4), (x + 4, ys + 0.1, 25.4)], 0.09, 3)
        m.tube3d([(x + 4, ys + 0.1, 17.4), (x, ys + 0.1, 25.4)], 0.09, 3)

    # ---- PLOP neon sign ------------------------------------------------------
    build_sign(m, y_plane=ys - 0.7)
    for x in (-15.6, -6.0, 3.6, 13.6):                     # stand-off brackets
        m.box(x, ys - 0.35, 27.0, 0.12, 0.7, 0.12, skip=("+y",))

    # ---- background towers (tops kept inside the globe) ---------------------
    m.box(5.75, 16.0, 19.5, 11.5, 6, 39, skip=("-z",))             # centre-right tall tower
    facade_grid(m, 0, 11.5, 36, 39, 13.0, 2.0, 1.5, depth=0.3)
    m.box(-8, 16.25, 18, 8, 4.5, 36, skip=("-z",))                 # centre-left tower
    facade_grid(m, -12, -4, 9, 36, 14.0, 1.8, 3.0, depth=0.3)

    # ---- left canyon building with blade signs ------------------------------
    m.box(-13.0, 12.75, 18, 3.0, 3.5, 36, skip=("-z",))
    facade_grid_x(m, 11, 14.5, 2, 36, -11.5, 1.75, 3.6, 1, depth=0.3)
    for y, z0, h in ((11.8, 5, 7),):
        m.box(-10.9, y, z0 + h / 2, 1.1, 0.3, h)

    # ---- right rounded tower with ledges + blade signs ----------------------
    m.prism((12.8, 13.5, 0), (12.8, 13.5, 38), 2.6, 8, cap_bottom=False)
    for z in range(6, 38, 6):
        m.prism((12.8, 13.5, z), (12.8, 13.5, z + 0.5), 2.95, 8, cap_top=False)
    for y, z0, h in ((10.0, 5, 7),):
        m.box(11.8, y, z0 + h / 2, 1.1, 0.3, h)

    # ---- traffic lights, lamps -------------------------------------------
    for (x, y, arm) in ((-10.5, -2.5, 1), (10.5, -2.5, -1)):
        m.prism((x, y, 0), (x, y, 8.0), 0.16, 6, cap_bottom=False)
        m.box(x + arm * 1.8, y, 7.6, 3.6, 0.14, 0.14)
        m.box(x + arm * 3.2, y - 0.2, 7.3, 1.6, 0.45, 0.55)      # signal head
    for (x, y) in ((-12.5, -1.5), (12.5, -1.5), (-6.0, -7.5), (6.0, -7.5)):
        m.prism((x, y, 0), (x, y, 6.0), 0.11, 5, cap_bottom=False)
        m.prism((x, y, 6.0), (x, y, 6.5), 0.4, 4)               # lamp head

    # ---- overhead wires ----------------------------------------------------
    wires = [((-11.5, 12, 38.2), (10.2, 13.5, 38.2)), ((-11.5, 13.5, 36), (2, 13, 38.5)),
             ((-10.5, -2.5, 8), (-11.5, 12, 14)), ((10.5, -2.5, 8), (10.2, 12, 16))]
    for a, b in wires:
        pts = []
        for k in range(6):
            t = k / 5
            p = add(mul(a, 1 - t), mul(b, t))
            pts.append((p[0], p[1], p[2] - 1.6 * 4 * t * (1 - t)))
        m.tube3d(pts, 0.05, 3)

    # ---- traffic ------------------------------------------------------------
    for x, y, yaw in ((-5.5, 2.8, 0.0), (5.5, 2.2, math.pi), (-11.0, 7.5, math.pi / 2)):
        car(m, x, y, yaw)

    # ---- flying cars ------------------------------------------------------
    spinner(m, -13.0, -3.0, 13.5, -0.25, 0.9)
    spinner(m, 13.0, -2.0, 14.5, 2.9, 0.85)
    spinner(m, 10.0, 12.0, 39.0, 3.0, 0.55)

    # ---- pedestrians with umbrellas + puddle ripples -----------------------
    crowd = []
    while len(crowd) < 20:
        x = -12 + next(rnd) * 24
        y = -7.5 + next(rnd) * 9.5
        if math.hypot(x - cx, y - cy) < gr - 1.2:
            crowd.append((x, y))
    for i, (x, y) in enumerate(crowd):
        pedestrian(m, x, y, rnd, umbrella=(i % 4 != 0))
    for (x, y, r) in ((-1.5, -4.5, 2.0), (5.0, -2.5, 1.4), (-6.5, -1.5, 1.3)):
        for k in range(2):
            m.ripple(x, y, 0.0, r * (0.55 + 0.45 * k), 0.12, 0.04, 6)

    # ---- rain streaks inside the globe, clear of the letters ---------------
    rain = lcg(4242)
    placed = 0
    while placed < 22:
        x = -22 + next(rain) * 44
        y = -9 + next(rain) * 18
        z = 2 + next(rain) * 38
        if math.dist((x, y, z), GLOBE_C) > GLOBE_R - 2.0:
            continue
        if -19 < x < 19 and -9 < y < 7 and 17 < z < 38.5:
            continue
        m.prism((x, y, z), (x - 0.25, y, z + 1.6), 0.05, 3, cap_bottom=False, cap_top=False)
        placed += 1
    return m


# --------------------------------------------------------------------------
# minified ASCII STL writer
# --------------------------------------------------------------------------
def fmt_n(v):
    s = f"{v:.2f}".rstrip("0").rstrip(".")
    if s.startswith("0."):
        s = s[1:]
    elif s.startswith("-0."):
        s = "-" + s[2:]
    return "0" if s in ("", "-0", "-") else s


def fmt_c(v):
    """Shortest text for a rounded coordinate: 12.0 -> 12, 0.5 -> .5, -0.5 -> -.5"""
    s = f"{v:.{COORD_DECIMALS}f}"
    if "." in s:
        s = s.rstrip("0").rstrip(".")
    if s.startswith("0."):
        s = s[1:]
    elif s.startswith("-0."):
        s = "-" + s[2:]
    return "0" if s in ("", "-0", "-") else s


def tilt_points(tris, tilt_deg):
    """Lean the scene back about X so its street-facing front (-Y) points at
    a camera that looks down from tilt_deg above the horizon."""
    if not tilt_deg:
        return tris
    ct, st = math.cos(math.radians(tilt_deg)), math.sin(math.radians(tilt_deg))
    return [tuple((x, y * ct + z * st, -y * st + z * ct) for (x, y, z) in t) for t in tris]


def github_camera(tris):
    """Opening camera of GitHub's viewscreen STL viewer (3dMarkdown bundle):
    geometry re-seated with x/y centred and min z = 0; bounding sphere about
    the box centre (radius to the farthest vertex); camera at
    (0, -1/2, 1).normalised * 5 * radius in those coordinates, looking at the
    box centre, fov 50 deg. Returns (radius, elevation_deg, distance)."""
    pts = [v for t in tris for v in t]
    lo = [min(p[i] for p in pts) for i in range(3)]
    hi = [max(p[i] for p in pts) for i in range(3)]
    c = [(lo[i] + hi[i]) / 2 for i in range(3)]
    r = max(math.dist(p, c) for p in pts)
    d = 5 * r / math.sqrt(1.25)
    cam = (0.0, -0.5 * d, 1.0 * d)                 # viewer coordinates
    tgt = (0.0, 0.0, (hi[2] - lo[2]) / 2)
    dy, dz = tgt[1] - cam[1], cam[2] - tgt[2]
    return r, math.degrees(math.atan2(dz, dy)), math.hypot(dy, dz)


def auto_tilt(tris, iters=6):
    """Find the lean at which the scene's front faces GitHub's opening camera
    head-on (the camera's elevation depends on the leaned geometry itself)."""
    tilt = 63.43
    for _ in range(iters):
        _, elev, _ = github_camera(tilt_points(tris, tilt))
        tilt = elev
    return tilt


def to_stl(tris, up="z", name="plop"):
    lines = [f"solid {name}"]
    kept = 0
    # The viewer re-centres x/y and re-seats z itself, so shift the model to
    # its own bounding-box centre first: smaller numbers, fewer bytes.
    pts = [v for t in tris for v in t]
    off = [(min(p[i] for p in pts) + max(p[i] for p in pts)) / 2 for i in range(3)]
    tris = [tuple((x - off[0], y - off[1], z - off[2]) for (x, y, z) in t) for t in tris]
    for tri in tris:
        q = []
        for (x, y, z) in tri:
            if up == "y":          # rotate -90 deg about X: (x,y,z)->(x,z,-y)
                x, y, z = x, z, -y
            q.append(tuple(round(c * SCALE, COORD_DECIMALS) for c in (x, y, z)))
        n = norm(cross(sub(q[1], q[0]), sub(q[2], q[0])))
        if n == (0.0, 0.0, 0.0):
            continue  # collapsed under quantisation
        lines.append(f"facet normal {fmt_n(n[0])} {fmt_n(n[1])} {fmt_n(n[2])}")
        lines.append("outer loop")
        for v in q:
            lines.append(f"vertex {fmt_c(v[0])} {fmt_c(v[1])} {fmt_c(v[2])}")
        lines.append("endloop")
        lines.append("endfacet")
        kept += 1
    lines.append(f"endsolid {name}")
    return "\n".join(lines) + "\n", kept


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--out", default="plop_shibuya.stl")
    ap.add_argument("--max-kb", type=float, default=470.0,
                    help="fail if the STL exceeds this many KiB (README cap ~512 KB)")
    ap.add_argument("--up", choices=("z", "y"), default="z",
                    help="up axis written to the file (GitHub's viewer treats z as up)")
    ap.add_argument("--tilt", default="auto",
                    help="degrees to lean the scene back toward GitHub's elevated opening camera; "
                         "'auto' (default) solves for a head-on view of the sign, 0 = level ground")
    a = ap.parse_args(argv)

    mesh = build_scene()
    out_r = max(math.dist(v, GLOBE_C) for t in mesh.tris for v in t)
    if out_r > GLOBE_R + 0.6:
        print(f"WARNING: geometry reaches {out_r:.1f} from the globe centre (R={GLOBE_R})",
              file=sys.stderr)
    tilt = auto_tilt(mesh.tris) if a.tilt == "auto" else float(a.tilt)
    tris = tilt_points(mesh.tris, tilt)
    r, elev, dist = github_camera(tris)
    print(f"Tilt {tilt:.2f} deg | GitHub camera: radius {r:.1f}, distance {dist:.1f} "
          f"({dist / r:.2f} R), elevation {elev:.2f} deg")
    text, kept = to_stl(tris, up=a.up)
    data = text.encode("ascii")
    kb = len(data) / 1024
    Path(a.out).write_bytes(data)
    print(f"Triangles: {kept} (dropped {len(mesh.tris) - kept} degenerate) | "
          f"Size: {kb:.1f} KiB | {len(data) / max(kept, 1):.1f} B/tri -> {a.out}")
    if kb > a.max_kb:
        print(f"ERROR: {kb:.1f} KiB exceeds --max-kb {a.max_kb}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
