"""Shared mesh helpers: loading an assembly folder, robust overlap measurement, name classes."""
import fnmatch, glob, os
import numpy as np, trimesh

CABLE_PREFIX = ("BUY_cable", "BUY_ffc", "BUY_plug", "cable_", "ffc_", "plug_")

try:
    import manifold3d  # noqa: F401
    HAVE_MANIFOLD = True
except Exception:
    HAVE_MANIFOLD = False


def load_dir(d, ignore=()):
    out = {}
    for f in sorted(glob.glob(os.path.join(d, "*.stl"))):
        n = os.path.basename(f)[:-4]
        if any(fnmatch.fnmatch(n, p) for p in ignore): continue
        m = trimesh.load(f, force="mesh")
        if len(m.faces): out[n] = m
    return out


def is_cable(n): return n.startswith(CABLE_PREFIX)


def bbox_overlap(a, b, pad=0.0):
    return bool(np.all(a.bounds[0] - pad <= b.bounds[1]) and np.all(b.bounds[0] - pad <= a.bounds[1]))


def overlap_volume(a, b):
    """Intersection volume in mm3 if a boolean engine works on both meshes, else None."""
    if not (a.is_watertight and b.is_watertight): return None
    try:
        r = trimesh.boolean.intersection([a, b], engine="manifold" if HAVE_MANIFOLD else None)
        return float(abs(r.volume)) if r is not None and len(r.faces) else 0.0
    except Exception:
        return None


def penetration(points, solid, chunk=4000):
    """Signed distance of points into a watertight solid (positive = inside). Returns array."""
    out = []
    for i in range(0, len(points), chunk):
        out.append(trimesh.proximity.signed_distance(solid, points[i:i + chunk]))
    return np.concatenate(out) if out else np.zeros(0)


def sample(m, n=3000):
    pts, _ = trimesh.sample.sample_surface_even(m, n) if len(m.faces) > 50 else (m.vertices, None)
    return np.vstack([pts, m.vertices[:: max(1, len(m.vertices) // 1000)]])


def match(name, patterns): return any(fnmatch.fnmatch(name, p) for p in patterns)
