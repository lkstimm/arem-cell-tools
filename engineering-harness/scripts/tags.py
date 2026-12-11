"""AprilTag 36h11 markers on every printed part: black cells recessed 0.6 mm, inlay bodies exported for a second
filament (AMS) or to be filled with black paint. Placement is automatic: the largest flat face that is not facing
down, has solid material under the whole tag and free space above it."""
import math, json
import numpy as np, cv2, cadquery as cq

DICT = cv2.aruco.getPredefinedDictionary(cv2.aruco.DICT_APRILTAG_36h11)
DEPTH = 0.6
SIZES = (1.6, 1.4, 1.2, 1.0)            # cell size mm (tag = 8 cells incl. black border, + 1 cell white quiet zone each side)


def bits(tag_id):
    img = cv2.aruco.generateImageMarker(DICT, tag_id, 80, borderBits=1)    # 8 x 8 cells, 10 px each
    return (img[5::10, 5::10] < 128)                                       # True = black


def _frame(n):
    n = np.array(n, float); n /= np.linalg.norm(n)
    up = np.array([0, 0, 1.0]) if abs(n[2]) < 0.9 else np.array([0, 1.0, 0])
    u = up - n * (up @ n); u /= np.linalg.norm(u); r = np.cross(u, n)
    return n, r, u


def _fits(solid, c, n, r, u, half):
    for a in np.linspace(-half, half, 7):
        for b in np.linspace(-half, half, 7):
            p = c + r * a + u * b
            if not solid.isInside(cq.Vector(*(p - n * (DEPTH + 0.4))), 0.01): return False
            if solid.isInside(cq.Vector(*(p + n * 0.4)), 0.01): return False
    return True


def place(shape, pfn=None, name=None):
    solid = shape.val()
    faces = [f for f in solid.Faces() if f.geomType() == "PLANE" and f.Area() > 140]
    faces.sort(key=lambda f: -f.Area())
    for cell in SIZES:
        half = cell * 5.0
        best = None
        for f in faces[:14]:
            nv = f.normalAt(f.Center()); n = np.array([nv.x, nv.y, nv.z])
            n, r, u = _frame(n)
            pn = pfn(name, np.array([f.Center().x, f.Center().y, f.Center().z]), n) if pfn else n
            pn = pn / max(np.linalg.norm(pn), 1e-9)
            if pn[2] < -0.3 or n[2] < -0.7: continue                      # not down in print, not a mating underside
            bb = f.BoundingBox(); c0 = np.array([f.Center().x, f.Center().y, f.Center().z])
            cands = [c0]
            for k in (0.25, 0.4):
                for sa in (-1, 1):
                    for vec in (r, u):
                        cands.append(c0 + sa * vec * k * max(bb.xlen, bb.ylen, bb.zlen))
            for c in cands:
                try:
                    if _fits(solid, c, n, r, u, half):
                        score = 2.0 if pn[2] > 0.7 else 1.0 if abs(pn[2]) < 0.3 else 0.5
                        best = (score, c, n, r, u, cell); break
                except Exception:
                    continue
            if best and best[0] >= 2.0: break
        if best: return best[1:]
    return None


def cells(c, n, r, u, cell, tag_id):
    B = bits(tag_id); out = None
    for i in range(8):
        for j in range(8):
            if not B[i, j]: continue
            a = (j - 3.5) * cell; b = (3.5 - i) * cell
            p = c + r * a + u * b - n * (DEPTH / 2)
            # orient box: build directly with the frame
            ax = cq.Plane(origin=tuple(float(v) for v in p), xDir=tuple(float(v) for v in r), normal=tuple(float(v) for v in n))
            bx = cq.Workplane(ax).rect(cell + 0.1, cell + 0.1).extrude(DEPTH / 2, both=True)
            out = bx if out is None else out.union(bx)
    return out


def tag_all(P, pfn=None, skip=()):
    names = sorted(n for n in P if not n.startswith("BUY_") and not any(n.startswith(k) for k in skip))
    meta, inlay = {}, {}
    for tid, n in enumerate(names):
        pl = place(P[n], pfn, n)
        if pl is None:
            meta[n] = dict(id=tid, placed=False); continue
        c, nn, r, u, cell = pl
        cl = cells(c, nn, r, u, cell, tid)
        P[n] = P[n].cut(cl); inlay[n] = cl
        meta[n] = dict(id=tid, placed=True, family="tag36h11", cell_mm=cell, tag_mm=round(8 * cell, 2), centre_world=[round(v, 2) for v in c],
                       normal_world=[round(v, 3) for v in nn], x_axis_world=[round(v, 3) for v in r], y_axis_world=[round(v, 3) for v in u])
    return P, meta, inlay
