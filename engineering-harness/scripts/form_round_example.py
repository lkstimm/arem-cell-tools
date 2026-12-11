"""OBX-G-101 Rev C (v0.3): form pass on the bundled historical gripper body.
Method (generic, now harness script form_round.py): build the OUTER FORM from primitives (no functional cuts), round it in 3D
with a signed-distance closing (r_in: every internal corner becomes a fillet = load-path transition) followed by an opening
(r_out: every outer edge rounded), mesh it, then re-apply all FUNCTIONAL features exactly with manifold booleans
(servo pocket, pin bores, flange face + holes, LCD/ESP pockets, cap seat, inserts, wordmark). Interfaces stay exact,
everything else is soft. Collision check re-run on the result."""
import math
from pathlib import Path
import sys

import numpy as np
import trimesh
import manifold3d as mf
import build123d as bd
from scipy import ndimage
from skimage import measure

servo_example = Path(__file__).resolve().parents[1] / 'templates' / 'servo-mechanism'
sys.path.insert(0, str(servo_example))

import mg, mg2
from mg import box, cylz, cyly, cylx, YC, A2, B1, B2, SV, FL, POD, LCD, ESP, BOSS_R, PIN_HOLE_FIX, BEZEL_SCREWS
from mg2 import truss_plan, extrude2d, BULK, ZB, ZT, NECK_R, SKIN_Y, FONT, _on_plane

R_IN, R_OUT, PITCH = 3.0, 1.5, 0.3


def tm(s, tol=0.02):
    v, f = s.tessellate(tol, 0.15)
    return trimesh.Trimesh(np.array([[p.X, p.Y, p.Z] for p in v]), np.array(f), process=True)


def mfm(t):
    return mf.Manifold(mf.Mesh(t.vertices.astype(np.float32), t.faces.astype(np.uint32)))


def tmm(m):
    me = m.to_mesh(); return trimesh.Trimesh(np.array(me.vert_properties)[:, :3], np.array(me.tri_verts), process=True)


def outer_form():
    ys = SV['y'] + SV['cl']
    b = extrude2d(truss_plan(), ZB, ZT)
    b += cylx(YC, 0, NECK_R, FL['x1'] - 0.5, BULK[0] + 0.5)
    b += cylx(YC, 0, FL['r'], FL['x0'], FL['x1'])                                       # flange is rounded with the rest; face re-cut exact
    b += box(BULK[0], SV['x0'] - SV['cl'], -ys - 3, ys + 3, -21.7, 17.3)                 # bulkhead behind the servo
    b += box(BULK[0], -6.0, -ys - 3, ys + 3, -21.7, -15.9 - SV['cl'])                     # floor
    b += box(BULK[0], 0.0, -ys - 3, -ys, -21.7, 17.3) + box(BULK[0], 0.0, ys, ys + 3, -21.7, 17.3)
    b += cyly(POD['xc'], POD['zc'], POD['r'], POD['y_face'], POD['y_back'])
    b += box(POD['xc'] - LCD['tab_r'] - 2.5, POD['xc'], POD['y_face'], POD['y_back'], -LCD['tab_w'] / 2 - 3, LCD['tab_w'] / 2 + 3)
    b += box(POD['xc'] - 12, 2.0, POD['y_back'] - 0.5, -ys - 2, -POD['r'] + 5, POD['r'] - 5)
    return b


def _occupancy(mesh, lo, shape, pitch):
    from matplotlib.path import Path
    occ = np.zeros(shape, bool)
    xs = lo[0] + (np.arange(shape[0]) + 0.0) * pitch; ys = lo[1] + np.arange(shape[1]) * pitch
    XX, YY = np.meshgrid(xs, ys, indexing='ij'); P = np.c_[XX.ravel(), YY.ravel()]
    for k in range(shape[2]):
        z = lo[2] + k * pitch
        if z <= mesh.bounds[0][2] or z >= mesh.bounds[1][2]: continue
        sec = mesh.section(plane_origin=[0, 0, z], plane_normal=[0, 0, 1])
        if sec is None: continue
        inside = np.zeros(len(P), np.int8)
        for poly in sec.discrete:
            inside ^= Path(poly[:, :2]).contains_points(P).astype(np.int8)
        occ[:, :, k] = inside.reshape(shape[0], shape[1]).astype(bool)
    return occ


def _edt(m, pitch):
    return (ndimage.distance_transform_edt(m) * pitch).astype(np.float32)


def sdf_round(mesh, r_in, r_out, pitch, pad=6.0):
    lo = mesh.bounds[0] - pad; hi = mesh.bounds[1] + pad
    shape = tuple(np.ceil((hi - lo) / pitch).astype(int))
    occ = _occupancy(mesh, lo, shape, pitch)
    dil = _edt(~occ, pitch) <= r_in
    closed = (_edt(dil, pitch) > r_in) | occ; del dil
    ero = _edt(closed, pitch) > r_out; del closed
    opened = _edt(~ero, pitch) <= r_out; del ero
    sdf = _edt(~opened, pitch) - _edt(opened, pitch); del opened
    sdf = ndimage.gaussian_filter(sdf, 0.6)
    v, f, _, _ = measure.marching_cubes(sdf, 0.0, spacing=(pitch,) * 3)
    out = trimesh.Trimesh(v + lo, f[:, ::-1], process=True)
    if out.volume < 0: out.invert()
    return out


def keep_exact():
    """exact solids re-added after rounding: flange (arm interface), boss end faces for the 0.4 link gaps."""
    fl = cylx(YC, 0, FL['r'], FL['x0'], FL['x1'])
    try:
        fl = bd.chamfer(fl.edges().group_by(bd.Axis.X)[-1], 1.2)
        fl = bd.chamfer(fl.edges().group_by(bd.Axis.X)[0], 0.6)
    except Exception:
        pass
    fl += bd.Pos(FL['x1'], YC, 0) * bd.Rot(0, 90, 0) * bd.Cone(FL['r'] - 1.2, NECK_R + 3.0, 2.0, align=(bd.Align.CENTER, bd.Align.CENTER, bd.Align.MIN))   # flange -> neck transition
    return fl


def tools():
    """all functional cuts (exact)."""
    ys = SV['y'] + SV['cl']
    t = box(SV['x0'] - SV['cl'], SV['x1'] + 5, -ys, ys, -15.9 - SV['cl'], 30)
    t += box(-6.0, SV['x1'] + 5, -ys, ys, -30, 30)
    t += box(-17.4 - SV['cl'], -5.6, -9.2 - SV['cl'], 9.2 + SV['cl'], -18.0, -15.0)
    t += box(BULK[0] - 0.5, -3.7, -ys - 3.3, ys + 3.3, 17.3, 40)                       # cap seat
    for p in (A2, B1, B2):
        t += cylz(*p, PIN_HOLE_FIX / 2, ZB - 6, ZT + 6)
        t += cylz(*p, PIN_HOLE_FIX / 2 + 0.6, ZT - 0.6, ZT + 6) + cylz(*p, PIN_HOLE_FIX / 2 + 0.6, ZB - 6, ZB + 0.6)
        t += cylz(*p, BOSS_R + 2.0, ZT, ZT + 10) + cylz(*p, BOSS_R + 2.0, ZB - 10, ZB)   # exact boss end faces (link gap 0.4)
    for k in range(6):
        a = math.radians(30 + 60 * k)
        t += cylx(YC + FL['pcd'] / 2 * math.cos(a), FL['pcd'] / 2 * math.sin(a), FL['d_hole'] / 2, FL['x0'] - 1, FL['x1'] + 1)
        t += cylx(YC + FL['pcd'] / 2 * math.cos(a), FL['pcd'] / 2 * math.sin(a), 4.25, FL['x1'], BULK[0] - 0.5)   # DIN 912 M4 head + key space (exact)
    t += cylx(YC, 0, 6.0, FL['x0'] - 1, FL['x0'] + 4)
    t += box(FL['x0'] - 10, FL['x0'], -60, 70, -60, 60)                                  # flange face stays the exact plane
    y_lcd_back = POD['y_face'] + 1.6 + LCD['t']
    t += cyly(POD['xc'], POD['zc'], LCD['d'] / 2 + 0.35, POD['y_face'] - 3, y_lcd_back + 0.2)
    t += box(POD['xc'] - LCD['tab_r'] - 0.8, POD['xc'], POD['y_face'] - 3, y_lcd_back + 0.2, -LCD['tab_w'] / 2 - 0.35, LCD['tab_w'] / 2 + 0.35)
    t += cyly(POD['xc'], POD['zc'], LCD['d'] / 2 - 1.5, y_lcd_back, y_lcd_back + 5.5)
    ye = (y_lcd_back + 2.0, y_lcd_back + 2.0 + ESP['t'] + 0.4)
    t += box(POD['xc'] - ESP['w'] / 2 - 0.25, POD['xc'] + ESP['w'] / 2 + 0.25, ye[0], ye[1], -ESP['h'] / 2 - 0.25, ESP['h'] / 2 + 0.25)
    t += box(POD['xc'] - 6.5, POD['xc'] + 6.5, ye[0] - 2, ye[1] + 1.5, -POD['r'] - 6, -ESP['h'] / 2 + 1)
    t += box(POD['xc'] - 40, POD['xc'] + 40, POD['y_face'] - 10, POD['y_face'], -40, 40)  # LCD face stays the exact plane
    for (bx, bz) in BEZEL_SCREWS:
        t += cyly(bx, bz, 0.85, POD['y_face'] - 1, POD['y_face'] + 9)
    for y in (-8.0, 8.0):
        t += cylz(-27.0, y, 2.0, 10.0, 17.4)
    # wordmark + underline + part id
    depth, xc, zc, fs = 0.6, -9.0, 0.5, 6.2
    pl = dict(x_dir=(-1, 0, 0), z_dir=(0, 1, 0)); o = (xc, SKIN_Y - depth, zc)
    t1 = bd.Pos(0, 3.9) * bd.Text("The Tech", font_size=fs, font_path=FONT, align=(bd.Align.CENTER, bd.Align.CENTER))
    t2 = bd.Pos(0, -3.9) * bd.Text("Storyteller", font_size=fs, font_path=FONT, align=(bd.Align.CENTER, bd.Align.CENTER))
    w1 = t1.bounding_box().size.X; tw = bd.Text("Tech", font_size=fs, font_path=FONT).bounding_box().size.X
    t += _on_plane(t1 + t2, o, h=depth + 3, **pl)
    t += _on_plane(bd.Pos(w1 / 2 - tw / 2, 3.9 - 3.75) * bd.Rectangle(tw, 1.1), o, h=depth + 3, **pl)
    t += box(-28, 13, SKIN_Y, SKIN_Y + 8, -17, 17)                                       # brand face stays the exact plane
    tid = bd.Text("OBX-G-101 C", font_size=2.8, font_path=FONT, align=(bd.Align.CENTER, bd.Align.CENTER))
    t += _on_plane(tid, (BULK[0] + 2.75, 30.0, 17.3 - 0.5), x_dir=(0, 1, 0), z_dir=(0, 0, 1), h=3.0)
    return t


def body_mesh():
    form = tm(outer_form(), 0.05)
    soft = sdf_round(form, R_IN, R_OUT, PITCH)
    m = mfm(soft)
    m = m - mfm(tm(tools(), 0.02))
    # trim exact boss faces: nothing of the body above ZT / below ZB near the pivots (link layers)
    out = tmm(m)
    return out, soft


def jaw_mesh():
    """jaw (OBX-G-120 Rev C): mg2 jaw form rounded in 3D, then pin bores, layer faces, contact face, grooves re-cut exact."""
    import mg2 as _m2
    F = mg.FINGER; C1, D1 = mg.C1, mg.D1
    # form without functional cuts
    from shapely.ops import unary_union
    from shapely.geometry import Polygon as SPoly
    blk = _m2.smooth(unary_union([_m2.bar(C1, D1, 13.0), _m2.bar(C1, (F['x0'] + 2, YC - 4.0), 11.0), _m2.bar(D1, (F['x0'] + 6, YC - 6.0), 8.0)]), 2.0)
    blk = blk.intersection(SPoly([(0, -100), (200, -100), (200, YC - 1.5), (0, YC - 1.5)]))
    j = extrude2d(blk, ZB, ZT)
    fin = SPoly([(F['x0'] - 6, YC - F['t']), (F['x1'] - 8, YC - F['t']), (F['x1'], YC - 3.5), (F['x1'], YC + 2), (F['x0'] - 6, YC + 2)])
    j += extrude2d(fin, F['z0'], F['z1'])
    wedge = bd.Polygon((F['x0'] - 6, F['z1']), (F['x0'] + 7, F['z1']), (F['x0'] - 6, F['z1'] + 13), align=None)
    j += bd.Plane(origin=(0, YC - 1.0, 0), x_dir=(1, 0, 0), z_dir=(0, -1, 0)).location * bd.extrude(wedge, amount=F['t'] - 2.0)
    soft = sdf_round(tm(j, 0.05), 2.0, 1.0, 0.25)
    t = box(0, 200, YC, YC + 20, -40, 40)                                     # contact face exact plane y = YC
    t += box(0, 200, -100, 100, ZT, ZT + 20) + box(0, 200, -100, 100, ZB - 20, ZB)   # layer faces exact (0.4 gap to the links)
    for k in range(6):
        x = F['x0'] + 4 + k * 4.5
        t += box(x, x + 1.2, YC - 0.6, YC + 1, F['z0'] - 1, F['z1'] + 1)
    for p in (C1, D1):
        t += cylz(*p, PIN_HOLE_FIX / 2, ZB - 6, ZT + 6)
        t += cylz(*p, PIN_HOLE_FIX / 2 + 0.6, ZT - 0.6, ZT + 6) + cylz(*p, PIN_HOLE_FIX / 2 + 0.6, ZB - 6, ZB + 0.6)
    return tmm(mfm(soft) - mfm(tm(t, 0.02)))
