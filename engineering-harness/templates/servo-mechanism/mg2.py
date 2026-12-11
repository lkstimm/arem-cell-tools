"""OBX-G-100 v0.2 - form pass on v0.1 (Lukas 10 Dec 2026 22:45): load paths, transitions, industrial design, Tech Storyteller branding.
Kinematics, pins, links, gears, cap, bezel unchanged from mg.py (v0.1) - only body (OBX-G-101 Rev B) and jaws (OBX-G-120/121 Rev B).

Load path (Kraftfluss): pin loads at B1 / A2 / B2 and the servo reaction run through rounded truss members (shapely buffer,
round joins = built-in fillets) into one bulkhead (x -31..-25.5) that sits on a neck of r 19 (was r 14: ~3.4x bending stiffness)
and blends into the flange. Every outer edge chamfered/rounded; internal corners >= r 2 (no notch at a 90 deg step).
Branding: body + cap + links matte black, jaws + bezel lime (80/20); wordmark 'The Tech / Storyteller' debossed 0.6 mm on the
+y skin with a lime-fill groove under 'Tech'; part id on the bulkhead."""
import math
import os
from pathlib import Path
from matplotlib.font_manager import FontProperties, findfont
import numpy as np
import build123d as bd
from shapely.geometry import LineString, Point, Polygon as SPoly
from shapely.ops import unary_union
import mg
from mg import box, cylz, cyly, cylx, YC, A1, A2, B1, B2, MID, SV, FL, POD, LCD, ESP, BOSS_R, PIN_HOLE_FIX, BEZEL_SCREWS

FONT = os.environ.get("AREM_SERVO_FONT")
if FONT:
    FONT = str(Path(FONT).expanduser().resolve())
else:
    FONT = findfont(FontProperties(family="DejaVu Sans", weight="bold"))
NECK_R = 19.0
BULK = (-31.0, -25.5)
ZB, ZT = MID


def poly_to_face(p):
    p = p.simplify(0.05)
    outer = bd.Polyline(*list(p.exterior.coords)[:-1], close=True)
    f = bd.Face(bd.Wire(outer.edges()))
    for ring in p.interiors:
        h = bd.Face(bd.Wire(bd.Polyline(*list(ring.coords)[:-1], close=True).edges()))
        f = f - h
    return f


def extrude2d(shp, z0, z1):
    geoms = list(shp.geoms) if hasattr(shp, 'geoms') else [shp]
    out = None
    for g in geoms:
        s = bd.Pos(0, 0, z0) * bd.extrude(poly_to_face(g), amount=z1 - z0, dir=(0, 0, 1))
        out = s if out is None else out + s
    return out


def bar(p, q, w):
    return LineString([p, q]).buffer(w / 2, cap_style='round', join_style='round', quad_segs=12)


def smooth(shp, r):
    """close internal corners (fillet r) and round convex corners (r)"""
    return shp.buffer(r, join_style='round', quad_segs=12).buffer(-2 * r, join_style='round', quad_segs=12).buffer(r, join_style='round', quad_segs=12)


def truss_plan():
    ys = SV['y'] + SV['cl'] + 3.0          # outer face of the servo side walls 15.7
    m = []
    # +y side: bosses A2, B2, web A2-B2, A2 -> servo wall, skin B2 -> bulkhead, diagonal B2 -> bulkhead/servo-wall root
    m += [Point(A2).buffer(BOSS_R + 1.0, quad_segs=16), Point(B2).buffer(BOSS_R + 0.5, quad_segs=16)]
    m += [bar(A2, B2, 9.0), bar(A2, (A2[0], ys - 1.5), 10.0), bar((A2[0] - 2, ys - 1.5), (BULK[0] + 3, ys - 1.5), 3.0)]
    m += [bar((B2[0], B2[1] + 2.5), (BULK[0] + 3, B2[1] + 2.5), 6.5)]                         # skin parallel to y: flat brand face y = 48.25
    m += [bar(B2, (BULK[0] + 5, ys + 2.0), 6.0)]                                        # diagonal into the bulkhead root
    m += [bar(A2, (BULK[0] + 5, B2[1] - 2.0), 5.0)]                                     # second diagonal -> two triangles
    # -y side: boss B1, B1 -> servo wall, B1 -> bulkhead skin + diagonal (pod sits outside on this skin)
    m += [Point(B1).buffer(BOSS_R + 1.0, quad_segs=16), bar(B1, (B1[0], -ys + 1.5), 10.0)]
    m += [bar(B1, (BULK[0] + 3, -ys - 7.0), 7.0), bar(B1, (BULK[0] + 5, -ys + 1.0), 5.5)]
    m += [bar((B1[0] - 2, -ys + 1.5), (BULK[0] + 3, -ys + 1.5), 3.0)]
    # bulkhead
    m += [bar((BULK[0] + 2.75, -ys - 9.0), (BULK[0] + 2.75, B2[1] + 3.0), 5.5)]
    plan = smooth(unary_union(m), 2.0)
    return plan


def body():
    plan = truss_plan()
    b = extrude2d(plan, ZB, ZT)
    ys = SV['y'] + SV['cl']
    # flange + neck (r 19) + 45 deg chamfered flange edge, blended into the bulkhead
    fl = cylx(YC, 0, FL['r'], FL['x0'], FL['x1'])
    try:
        fl = bd.chamfer(fl.edges().group_by(bd.Axis.X)[-1], 1.2)
    except Exception:
        pass
    b += fl + cylx(YC, 0, NECK_R, FL['x1'] - 0.5, BULK[0] + 0.5)
    # cradle (full-height walls + floor + bulkhead behind the servo), chamfered outer edges
    cr = box(BULK[0], SV['x0'] - SV['cl'], -ys - 3, ys + 3, -21.7, 17.3)
    cr += box(BULK[0], -6.0, -ys - 3, ys + 3, -21.7, -15.9 - SV['cl'])
    cr += box(BULK[0], 0.0, -ys - 3, -ys, -21.7, 17.3) + box(BULK[0], 0.0, ys, ys + 3, -21.7, 17.3)
    b += cr
    # pod (round, chamfered) + web to the -y skin
    pod = cyly(POD['xc'], POD['zc'], POD['r'], POD['y_face'], POD['y_back'])
    try:
        pod = bd.chamfer(pod.edges().group_by(bd.Axis.Y)[0], 1.5)
    except Exception:
        pass
    pod += box(POD['xc'] - LCD['tab_r'] - 2.5, POD['xc'], POD['y_face'] + 1.5, POD['y_back'], -LCD['tab_w'] / 2 - 3, LCD['tab_w'] / 2 + 3)
    pod += box(POD['xc'] - 12, 2.0, POD['y_back'] - 0.5, -ys - 2, -POD['r'] + 5, POD['r'] - 5)
    b += pod
    # --- cuts (same interfaces as v0.1) ---
    b -= box(BULK[0] - 0.5, -3.7, -ys - 3.3, ys + 3.3, 17.3, 40)                      # cap seat stays free (cap OBX-G-102 Rev A unchanged)
    b -= box(SV['x0'] - SV['cl'], SV['x1'] + 5, -ys, ys, -15.9 - SV['cl'], 30)
    b -= box(-6.0, SV['x1'] + 5, -ys, ys, -30, 30)
    b -= box(-17.4 - SV['cl'], -5.6, -9.2 - SV['cl'], 9.2 + SV['cl'], -18.0, -15.0)
    for p in (A2, B1, B2):
        b -= cylz(*p, PIN_HOLE_FIX / 2, ZB - 1, ZT + 1)
        b -= cylz(*p, PIN_HOLE_FIX / 2 + 0.6, ZT - 0.6, ZT + 1) + cylz(*p, PIN_HOLE_FIX / 2 + 0.6, ZB - 1, ZB + 0.6)   # entry chamfers
    for k in range(6):
        a = math.radians(30 + 60 * k)
        b -= cylx(YC + FL['pcd'] / 2 * math.cos(a), FL['pcd'] / 2 * math.sin(a), FL['d_hole'] / 2, FL['x0'] - 1, FL['x1'] + 1)
    b -= cylx(YC, 0, 6.0, FL['x0'] - 1, FL['x0'] + 4)                                 # centre relief (arm flange spigot, if any)
    y_lcd_back = POD['y_face'] + 1.6 + LCD['t']
    b -= cyly(POD['xc'], POD['zc'], LCD['d'] / 2 + 0.35, POD['y_face'] - 1, y_lcd_back + 0.2)
    b -= box(POD['xc'] - LCD['tab_r'] - 0.8, POD['xc'], POD['y_face'] - 1, y_lcd_back + 0.2, -LCD['tab_w'] / 2 - 0.35, LCD['tab_w'] / 2 + 0.35)
    b -= cyly(POD['xc'], POD['zc'], LCD['d'] / 2 - 1.5, y_lcd_back, y_lcd_back + 5.5)
    ye = (y_lcd_back + 2.0, y_lcd_back + 2.0 + ESP['t'] + 0.4)
    b -= box(POD['xc'] - ESP['w'] / 2 - 0.25, POD['xc'] + ESP['w'] / 2 + 0.25, ye[0], ye[1], -ESP['h'] / 2 - 0.25, ESP['h'] / 2 + 0.25)
    b -= box(POD['xc'] - 6.5, POD['xc'] + 6.5, ye[0] - 2, ye[1] + 1.5, -POD['r'] - 1, -ESP['h'] / 2 + 1)
    for (bx, bz) in BEZEL_SCREWS:
        b -= cyly(bx, bz, 0.85, POD['y_face'] - 1, POD['y_face'] + 9)
    for y in (-8.0, 8.0):
        b -= cylz(-27.0, y, 2.0, 10.0, 17.4)
    # --- branding: wordmark on the +y skin (outer face y = SKIN_Y), lime groove under 'Tech' ---
    b = brand(b)
    b.label = "body"
    return b


SKIN_Y = B2[1] + 2.5 + 3.25          # outer face of the +y skin bar


def _on_plane(sk, origin, x_dir, z_dir, h):
    return bd.Plane(origin=origin, x_dir=x_dir, z_dir=z_dir).location * bd.extrude(sk, amount=h)


def brand(b):
    depth = 0.6
    xc, zc, fs = -9.0, 0.5, 6.2
    pl = dict(x_dir=(-1, 0, 0), z_dir=(0, 1, 0))          # readable from +y, text up = +z
    o = (xc, SKIN_Y - depth, zc)
    t1 = bd.Pos(0, 3.9) * bd.Text("The Tech", font_size=fs, font_path=FONT, align=(bd.Align.CENTER, bd.Align.CENTER))
    t2 = bd.Pos(0, -3.9) * bd.Text("Storyteller", font_size=fs, font_path=FONT, align=(bd.Align.CENTER, bd.Align.CENTER))
    w1 = t1.bounding_box().size.X
    tw = bd.Text("Tech", font_size=fs, font_path=FONT).bounding_box().size.X
    ul = bd.Pos(w1 / 2 - tw / 2, 3.9 - 3.75) * bd.Rectangle(tw, 1.1)
    b -= _on_plane(t1 + t2, o, h=depth + 0.5, **pl)
    b -= _on_plane(ul, o, h=depth + 0.5, **pl)
    tid = bd.Text("OBX-G-100 v0.2", font_size=2.8, font_path=FONT, align=(bd.Align.CENTER, bd.Align.CENTER))
    b -= _on_plane(tid, (BULK[0] + 2.75, 30.0, ZT - 0.5), x_dir=(0, 1, 0), z_dir=(0, 0, 1), h=1.0)
    return b


def jaw1():
    """jaw with a rounded load path pin-pair -> finger (no 90 deg step at the finger root)"""
    C1, D1 = mg.C1, mg.D1
    F = mg.FINGER
    blk = smooth(unary_union([bar(C1, D1, 13.0), bar(C1, (F['x0'] + 2, YC - 4.0), 11.0),
                              bar(D1, (F['x0'] + 6, YC - 6.0), 8.0)]), 2.0)
    blk = blk.intersection(SPoly([(0, -100), (200, -100), (200, YC - 1.5), (0, YC - 1.5)]))   # jaws meet only at the finger faces
    j = extrude2d(blk, ZB, ZT)
    fin = SPoly([(F['x0'] - 6, YC - F['t']), (F['x1'] - 8, YC - F['t']), (F['x1'], YC - 3.5), (F['x1'], YC), (F['x0'] - 6, YC)])
    fin = smooth(fin.union(bar((F['x0'] - 4, YC - 4.0), (F['x0'] + 6, YC - 4.0), 7.0)), 1.5)
    fin = fin.intersection(SPoly([(0, -100), (200, -100), (200, YC), (0, YC)]))      # contact face stays flat at y = YC
    j += extrude2d(fin, F['z0'], F['z1'])
    # finger -> block: 45 deg gusset in x-z over the finger width (no step at the finger root)
    wedge = bd.Polygon((F['x0'] - 6, F['z1']), (F['x0'] + 7, F['z1']), (F['x0'] - 6, F['z1'] + 13), align=None)
    j += bd.Plane(origin=(0, YC - 1.0, 0), x_dir=(1, 0, 0), z_dir=(0, -1, 0)).location * bd.extrude(wedge, amount=F['t'] - 2.0)
    for k in range(6):
        x = F['x0'] + 4 + k * 4.5
        j -= box(x, x + 1.2, YC - 0.6, YC + 1, F['z0'] - 1, F['z1'] + 1)
    j -= cylz(*C1, PIN_HOLE_FIX / 2, ZB - 1, ZT + 1) + cylz(*D1, PIN_HOLE_FIX / 2, ZB - 1, ZT + 1)
    for p in (C1, D1):
        j -= cylz(*p, PIN_HOLE_FIX / 2 + 0.6, ZT - 0.6, ZT + 1) + cylz(*p, PIN_HOLE_FIX / 2 + 0.6, ZB - 1, ZB + 0.6)
    # TTS mark on the outer jaw face: lime part, debossed bar
    j.label = "jaw1"
    return j


def assembly(t1=0.0):
    parts = mg.assembly(t1)
    dx, dy = mg.L * (math.cos(math.radians(t1)) - 1), mg.L * math.sin(math.radians(t1))
    parts['jaw1'] = bd.Pos(dx, dy, 0) * jaw1()
    parts['jaw2'] = mg.mirror_y(bd.Pos(dx, dy, 0) * jaw1())
    return parts
