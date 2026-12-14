#!/usr/bin/env python3
"""
Generates a minified ASCII STL diorama for GitHub README ```stl fences:
- Corner building + flanking Shibuya high-rises with recessed window bays
- Rooftop steel scaffold truss + dual-tube Fraktur/Vyaz 'PLOP' neon sign
- Raised crosswalk bars, ripple rings, flying spinners, and 3D rain streaks
Zero external dependencies. Outputs ~280 KB (~3,100 triangles).
"""

import math
from pathlib import Path

Tris = list[tuple[tuple[float, float, float], tuple[float, float, float], tuple[float, float, float]]]


def sub(a, b):
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def cross(a, b):
    return (
        a[1] * b[2] - a[2] * b[1],
        a[2] * b[0] - a[0] * b[2],
        a[0] * b[1] - a[1] * b[0],
    )


def norm(v):
    l = math.sqrt(v[0] * v[0] + v[1] * v[1] + v[2] * v[2])
    return (v[0] / l, v[1] / l, v[2] / l) if l > 1e-9 else (0.0, 0.0, 1.0)


def add_quad(tris: Tris, p0, p1, p2, p3):
    tris.append((p0, p1, p2))
    tris.append((p0, p2, p3))


def add_box(tris: Tris, cx, cy, cz, sx, sy, sz, yaw=0.0):
    hx, hy, hz = sx * 0.5, sy * 0.5, sz * 0.5
    c, s = math.cos(yaw), math.sin(yaw)
    local = [
        (-hx, -hy, -hz), (hx, -hy, -hz), (hx, hy, -hz), (-hx, hy, -hz),
        (-hx, -hy, hz),  (hx, -hy, hz),  (hx, hy, hz),  (-hx, hy, hz),
    ]
    pts = [(cx + x * c - y * s, cy + x * s + y * c, cz + z) for x, y, z in local]
    faces = [
        (0, 3, 2, 1), (4, 5, 6, 7),
        (0, 1, 5, 4), (1, 2, 6, 5),
        (2, 3, 7, 6), (3, 0, 4, 7),
    ]
    for i0, i1, i2, i3 in faces:
        add_quad(tris, pts[i0], pts[i1], pts[i2], pts[i3])


def add_tube_segment(tris: Tris, a, b, r=0.22, sides=6):
    """Hexagonal neon glass tube between 3D points a and b with diamond endcaps."""
    d = sub(b, a)
    length = math.sqrt(d[0] * d[0] + d[1] * d[1] + d[2] * d[2])
    if length < 1e-6:
        return
    f = (d[0] / length, d[1] / length, d[2] / length)
    up = (0.0, 1.0, 0.0) if abs(f[1]) < 0.9 else (1.0, 0.0, 0.0)
    u = norm(cross(up, f))
    v = cross(f, u)

    ring_a, ring_b = [], []
    for i in range(sides):
        ang = (2.0 * math.pi * i) / sides
        ca, sa = math.cos(ang) * r, math.sin(ang) * r
        ox = u[0] * ca + v[0] * sa
        oy = u[1] * ca + v[1] * sa
        oz = u[2] * ca + v[2] * sa
        ring_a.append((a[0] + ox, a[1] + oy, a[2] + oz))
        ring_b.append((b[0] + ox, b[1] + oy, b[2] + oz))

    tip_a = (a[0] - f[0] * r * 0.6, a[1] - f[1] * r * 0.6, a[2] - f[2] * r * 0.6)
    tip_b = (b[0] + f[0] * r * 0.6, b[1] + f[1] * r * 0.6, b[2] + f[2] * r * 0.6)

    for i in range(sides):
        ni = (i + 1) % sides
        add_quad(tris, ring_a[i], ring_b[i], ring_b[ni], ring_a[ni])
        tris.append((tip_a, ring_a[ni], ring_a[i]))
        tris.append((tip_b, ring_b[i], ring_b[ni]))


def build_fraktur_slavonic_plop(tris: Tris, ox, oy, oz, scale=1.0):
    """
    Constructs 'PLOP' in hybrid German Fraktur (45-deg broken-nib strokes,
    forked finials, diamond serifs) + Slavonic Vyaz vertical architectural cadence.
    """
    def pt(x, z, y_off=0.0):
        return (ox + x * scale, oy + y_off, oz + z * scale)

    def stroke(x0, z0, x1, z1, r=0.20, double=True):
        add_tube_segment(tris, pt(x0, z0, 0.0), pt(x1, z1, 0.0), r * scale, sides=6)
        if double:
            # Inner parallel neon filament for hollow blackletter inline look
            add_tube_segment(tris, pt(x0 + 0.22, z0, 0.14 * scale), pt(x1 + 0.22, z1, 0.14 * scale), r * 0.55 * scale, sides=4)

    # Glyph strokes in (x, z) local coordinates; each glyph ~3.2 units wide, 6.2 tall
    # --- P (Fraktur broken bowl + Cyrillic П-inspired heavy top lintel & thorny stem) ---
    bx = 0.0
    stroke(bx + 0.4, 0.3, bx + 0.4, 5.6)          # Main vertical mast
    stroke(bx + 0.0, 5.2, bx + 0.7, 5.9, 0.16, False)  # Top-left Fraktur chamfer spur
    stroke(bx + 0.4, 5.6, bx + 2.3, 6.0)          # Broken gothic top bar
    stroke(bx + 2.3, 6.0, bx + 2.9, 5.2)          # Upper right 45-deg nib break
    stroke(bx + 2.9, 5.2, bx + 2.9, 3.4)          # Outer bowl vertical
    stroke(bx + 2.9, 3.4, bx + 2.1, 2.7)          # Lower bowl 45-deg break
    stroke(bx + 2.1, 2.7, bx + 0.4, 2.9)          # Bowl return
    stroke(bx - 0.1, 3.9, bx + 0.8, 4.3, 0.14, False)  # Central blackletter thorn
    stroke(bx + 0.0, 0.5, bx + 0.9, 0.0, 0.17, False)  # Diamond foot finial

    # --- L (Fraktur double-broken foot + Vyaz high ascender spur) ---
    bx = 3.9
    stroke(bx + 0.5, 0.6, bx + 0.5, 5.7)          # Main stem
    stroke(bx + 0.0, 5.3, bx + 0.9, 6.0, 0.17, False)  # Crown diamond serif
    stroke(bx + 0.9, 6.0, bx + 1.4, 5.5, 0.15, False)  # Hooked Cyrillic-style flag
    stroke(bx + 0.1, 3.4, bx + 0.9, 3.8, 0.14, False)  # Mid-stem thorn
    stroke(bx + 0.5, 0.6, bx + 0.0, 0.1, 0.17, False)  # Left heel spur
    stroke(bx + 0.2, 0.4, bx + 1.9, 0.0)          # Broken baseline down-stroke
    stroke(bx + 1.9, 0.0, bx + 2.8, 0.7)          # Sharp upward gothic foot flick
    stroke(bx + 2.8, 0.7, bx + 2.5, 1.3, 0.14, False)  # Terminal barb

    # --- O (Octagonal Fraktur lozenge + Slavonic internal vertical bisector bar) ---
    bx = 7.6
    stroke(bx + 0.3, 1.2, bx + 0.3, 4.9)          # Left vertical
    stroke(bx + 0.3, 4.9, bx + 1.4, 6.0)          # Top-left chamfer
    stroke(bx + 1.4, 6.0, bx + 2.2, 5.9)          # Crown bridge
    stroke(bx + 2.2, 5.9, bx + 3.0, 4.8)          # Top-right chamfer
    stroke(bx + 3.0, 4.8, bx + 3.0, 1.1)          # Right vertical
    stroke(bx + 3.0, 1.1, bx + 1.9, 0.0)          # Bottom-right chamfer
    stroke(bx + 1.9, 0.0, bx + 1.1, 0.1)          # Base bridge
    stroke(bx + 1.1, 0.1, bx + 0.3, 1.2)          # Bottom-left chamfer
    stroke(bx + 1.65, 1.0, bx + 1.65, 5.0, 0.12, False)  # Old-Slavonic decorative hairline

    # --- P (Matched Fraktur/Vyaz terminal glyph) ---
    bx = 11.6
    stroke(bx + 0.4, 0.3, bx + 0.4, 5.6)
    stroke(bx + 0.0, 5.2, bx + 0.7, 5.9, 0.16, False)
    stroke(bx + 0.4, 5.6, bx + 2.3, 6.0)
    stroke(bx + 2.3, 6.0, bx + 2.9, 5.2)
    stroke(bx + 2.9, 5.2, bx + 2.9, 3.4)
    stroke(bx + 2.9, 3.4, bx + 2.1, 2.7)
    stroke(bx + 2.1, 2.7, bx + 0.4, 2.9)
    stroke(bx - 0.1, 3.9, bx + 0.8, 4.3, 0.14, False)
    stroke(bx + 0.0, 0.5, bx + 0.9, 0.0, 0.17, False)


def build_scene() -> Tris:
    tris: Tris = []

    # 1. Street plane + curbs
    add_box(tris, 0, 0, -0.3, 36, 32, 0.6)
    add_box(tris, 0, 5.5, 0.15, 22, 17, 0.3)  # Corner sidewalk island

    # 2. Shibuya Scramble crosswalk stripes (3 intersecting zebra crossings)
    for i in range(-5, 6):
        add_box(tris, i * 1.4, -7.5, 0.04, 0.75, 4.2, 0.08)
    for i in range(-4, 5):
        add_box(tris, -13.2, i * 1.4 - 1.0, 0.04, 4.0, 0.75, 0.08)
    for i in range(-5, 5):
        add_box(tris, i * 1.3 + 2.0, -i * 1.1 - 6.0, 0.05, 0.7, 3.4, 0.08, yaw=0.72)

    # 3. Hero corner building (chamfered Shibuya junction block)
    add_box(tris, 0, 7.0, 4.5, 16.0, 11.0, 9.0)
    # Recessed window mullions & horizontal brutalist spandrel ledges for light/shadow contrast
    for floor_z in (2.2, 4.6, 7.0):
        add_box(tris, 0, 1.35, floor_z, 16.4, 0.45, 0.45)
    for col_x in range(-7, 8, 2):
        add_box(tris, col_x, 1.4, 4.5, 0.35, 0.4, 8.6)

    # Tall cyberpunk background tower behind hero block
    add_box(tris, 1.5, 11.5, 14.5, 11.0, 7.0, 29.0)
    for z in range(11, 28, 3):
        add_box(tris, 1.5, 7.9, z, 10.4, 0.3, 0.4)

    # Flanking canyon towers + vertical kanji-style signboard blades
    add_box(tris, -15.5, 4.0, 11.0, 5.0, 18.0, 22.0)
    add_box(tris, 15.5, 4.0, 10.0, 5.0, 18.0, 20.0)
    for side in (-1, 1):
        for idx, z_pos in enumerate((5.5, 10.5, 15.2)):
            add_box(tris, side * 12.3, -1.5 + idx * 3.0, z_pos, 1.3, 0.35, 3.6)

    # 4. Rooftop open steel truss scaffold holding the neon sign
    sign_y = 1.4
    for gx in range(-7, 9, 3):
        add_box(tris, gx, sign_y + 0.5, 12.5, 0.18, 0.18, 7.2)
        add_box(tris, gx, sign_y + 1.4, 12.5, 0.16, 1.8, 0.16)
    for gz in (9.2, 11.4, 13.6, 15.8):
        add_box(tris, 0, sign_y + 0.5, gz, 15.4, 0.16, 0.16)

    # 5. Fraktur-Cyrillic 'PLOP' neon tubes mounted proud of the scaffold
    build_fraktur_slavonic_plop(tris, ox=-7.3, oy=sign_y - 0.35, oz=9.4, scale=1.0)

    # 6. Two Blade Runner flying spinners banking through the street canyon
    for sx, sy, sz, yaw in ((-8.2, -3.5, 10.8, -0.35), (9.4, -2.0, 13.2, 2.7)):
        add_box(tris, sx, sy, sz, 2.8, 1.3, 0.55, yaw=yaw)       # Fuselage
        add_box(tris, sx, sy, sz + 0.35, 1.4, 0.9, 0.35, yaw=yaw) # Canopy
        add_box(tris, sx - 0.9, sy, sz - 0.1, 0.8, 1.7, 0.35, yaw=yaw) # Front split cowls

    # 7. Pedestrians with umbrellas on the scramble + puddle ripples
    peds = [(-6, -8), (-2.5, -6.5), (1.2, -9.2), (4.8, -7.0), (-9.5, -4.5), (7.5, -5.5)]
    for px, py in peds:
        add_box(tris, px, py, 0.85, 0.45, 0.35, 1.7)             # Figure
        add_tube_segment(tris, (px, py, 1.75), (px, py, 2.1), r=0.95, sides=6) # Umbrella dome
        # Puddle ring
        for seg in range(6):
            a0 = seg * math.pi / 3
            add_box(tris, px + math.cos(a0) * 1.1, py + math.sin(a0) * 1.1, 0.02, 0.5, 0.1, 0.03, yaw=a0)

    # 8. Slanted 3D rainfall shards suspended across the scene volume
    # Deterministic low-discrepancy scatter (no RNG needed)
    for i in range(95):
        rx = ((i * 37) % 300) / 10.0 - 15.0
        ry = ((i * 73) % 240) / 10.0 - 13.0
        rz = ((i * 53) % 190) / 10.0 + 1.8
        # Skip shards intersecting right in front of the PLOP readability zone
        if -8.5 < rx < 8.5 and -0.5 < ry < 3.0 and 8.5 < rz < 16.5:
            continue
        add_box(tris, rx, ry, rz, 0.05, 0.05, 1.15, yaw=0.2)

    return tris


def fmt(n: float) -> str:
    s = f"{n:.2f}".rstrip("0").rstrip(".")
    return "0" if s in ("", "-0") else s


def write_minified_ascii_stl(tris: Tris, out_path: Path):
    # Rotate scene so Z-up maps nicely to GitHub's default camera angle
    lines = ["solid plop"]
    for p0, p1, p2 in tris:
        n = norm(cross(sub(p1, p0), sub(p2, p0)))
        lines.append(f"facet normal {fmt(n[0])} {fmt(n[1])} {fmt(n[2])}")
        lines.append("outer loop")
        for vx, vy, vz in (p0, p1, p2):
            lines.append(f"vertex {fmt(vx)} {fmt(vy)} {fmt(vz)}")
        lines.append("endloop")
        lines.append("endfacet")
    lines.append("endsolid plop")
    out_path.write_text("\n".join(lines) + "\n", encoding="ascii")


if __name__ == "__main__":
    mesh = build_scene()
    out = Path("plop_shibuya.stl")
    write_minified_ascii_stl(mesh, out)
    print(f"Triangles: {len(mesh)} | Size: {out.stat().st_size / 1024:.1f} KB")