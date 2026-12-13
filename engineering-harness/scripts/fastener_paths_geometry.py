"""Axial clearance geometry in mm. The installed head face is z=0, +z points out.

A swept fastener is bounded by the running maximum radius of its STL along
+z. For each axial slab, the radius of every straight mesh edge is convex,
so joining the slab endpoint maxima gives an outer bound. This includes
turning a fastener about its own axis. It does not approximate a joint
swing or an angled tool. A negative envelope gap alone is not proof of
solid penetration, especially for tessellated countersinks.
"""
from functools import cached_property
import numpy as np
import manifold3d as md
import trimesh

# Numerical tolerances in mesh coordinates, not manufacturing allowances.
EPS = 1e-5
Z_EPS = 2e-5
SEAT_TOL = .01
REPORT_RANGE = 3.0


def frame(axis):
    seed = np.eye(3)[np.argmin(np.abs(axis))]
    y = np.cross(axis, seed)
    y /= np.linalg.norm(y)
    return np.column_stack((np.cross(y, axis), y, axis))


def cross2(a, b):
    return a[..., 0]*b[..., 1] - a[..., 1]*b[..., 0]


def crop(q, lower, upper):
    return q[((q.max(axis=1) >= lower).all(axis=1) &
              (q.min(axis=1) <= upper).all(axis=1))]


def radial_gap(q, bottom, top, r0, r1=None, pad=REPORT_RANGE):
    """Minimum radius minus linearly varying gauge radius over clipped triangles.

    Includes interior axis piercings, cut edges on both slab planes and
    projected edge minima, even for an edge parallel to the axis. Away
    from the axis a smooth interior stationary point extends along a
    generator to the polygon boundary. A missing result means outside
    the search pad, never a measured infinite clearance.
    """
    if not len(q) or top <= bottom:
        return None
    r1 = r0 if r1 is None else r1
    limit = max(r0, r1) + pad
    q = crop(q, [-limit, -limit, bottom], [limit, limit, top])
    if not len(q):
        return None
    slope = (r1-r0)/(top-bottom)
    p = q[:, 0]
    u, v = q[:, 1]-p, q[:, 2]-p
    det = cross2(u, v)
    valid = np.abs(det) > 1e-15
    denom = np.where(valid, det, 1.)
    a = cross2(v, p)/denom
    b = cross2(p, u)/denom
    z = p[:, 2] + a*u[:, 2] + b*v[:, 2]
    hit = valid & (a >= -1e-10) & (b >= -1e-10) & (a+b <= 1+1e-10)
    hit &= (z >= bottom) & (z <= top)
    best = None
    if hit.any():
        axial = float(z[hit].max() if slope >= 0 else z[hit].min())
        best = (float(-r0 - slope*(axial-bottom)), axial)
        if slope == 0:
            return best
    # Crop original edges to the slab. Pair the cut endpoints from each
    # triangle on each slab plane to include newly created edges.
    p = q.reshape(-1, 3)
    end = q[:, [1, 2, 0]].reshape(-1, 3)
    v = end-p
    w = v[:, 2]
    flat = (w == 0)
    by = np.where(flat, 1., w)
    t0, t1 = (bottom-p[:, 2])/by, (top-p[:, 2])/by
    low = np.maximum(0., np.minimum(t0, t1))
    high = np.minimum(1., np.maximum(t0, t1))
    low[flat], high[flat] = 0., 1.
    keep = (low <= high) & (~flat | ((p[:, 2] >= bottom) & (p[:, 2] <= top)))
    start = [p[keep]+v[keep]*low[keep, None]]
    stop = [p[keep]+v[keep]*high[keep, None]]
    for plane, t in ((bottom, t0), (top, t1)):
        mask = (p[:, 2] < plane) != (end[:, 2] < plane)
        pairs = p[mask]+v[mask]*t[mask, None]
        start.append(pairs[::2])
        stop.append(pairs[1::2])
    p = np.vstack(start)
    if not len(p):
        return best
    v = np.vstack(stop)-p
    xy, uv = p[:, :2], v[:, :2]
    norm2 = (uv*uv).sum(axis=1)
    dot = (xy*uv).sum(axis=1)
    safe = np.maximum(norm2, 1e-30)
    # Stationary point of |xy + t uv| - slope * t * dz.
    t = -dot/safe
    if slope:
        dz = slope*v[:, 2]
        t += dz*np.abs(cross2(xy, uv))/(safe*np.sqrt(np.maximum(norm2-dz*dz, 1e-30)))
        t = np.where(dz >= np.sqrt(norm2), 1., np.where(-dz >= np.sqrt(norm2), 0., t))
    pt = p + np.clip(t, 0., 1.)[:, None]*v
    gap = np.linalg.norm(pt[:, :2], axis=1) - r0 - slope*(pt[:, 2]-bottom)
    i = gap.argmin()
    if gap[i] <= pad:
        candidate = float(gap[i]), float(pt[i, 2])
        best = candidate if best is None else min(best, candidate)
    return best


def profile(q, kind, seat_type):
    """Split a stepped STL by the onset of the main head enlargement.

    Each result segment contains [start, end, lower radius, upper radius].
    Separate limits on either side of an axial station preserve flat shoulders.
    An ambiguous, nonstandard screw remains an unresolved finding.
    """
    points = q.reshape(-1, 3)
    zs = points[:, 2]
    tip = float(zs.min())
    radius = float(np.linalg.norm(points[:, :2], axis=1).max())
    if tip >= -Z_EPS or abs(zs.max()) > .002 or radius < Z_EPS:
        raise ValueError("head datum must be centred on the outer face, axis pointing out")
    bounds = np.array([points.min(axis=0), points.max(axis=0)])
    issues = []
    if np.max(np.abs(bounds[:, :2].mean(axis=0))) > max(.01, .01*radius):
        issues.append("shaft or head off the declared centreline")
    stations = np.unique(np.round(zs, 5))
    # Merge numerical duplicate stations from arbitrary world rotations.
    stations = stations[np.r_[True, np.diff(stations) > Z_EPS]]
    stations[0], stations[-1] = tip, 0.
    if len(stations) > 512 or len(stations)*len(points) > 40_000_000:
        # A dense thread or vendor surface cannot be represented by
        # hundreds of independent contours economically. Retain the
        # maximum radius for each bin and require an independent review.
        issues.append("complex profile, conservative binned envelope requires review")
        edges = np.linspace(tip, 0., 129)
        maxima = np.zeros(128)
        levels = np.clip(np.searchsorted(edges, zs, side="right")-1, 0, 127)
        np.maximum.at(maxima, levels, np.linalg.norm(points[:, :2], axis=1))
        maxima = np.maximum.accumulate(maxima)
        split = np.flatnonzero(maxima >= .90*radius)
        boundary = int(split[0]) if len(split) else 0
        if not boundary or not maxima[boundary-1]:
            return dict(tip=tip, radius=radius, shaft=radius, shoulder=0.,
                        segments=[[tip, 0., radius, radius]], split=1, issues=issues)
        shaft = float(maxima[boundary-1])
        # Follow the outer head's first step for placement, keeping
        # any preceding thread excursion on the shaft side.
        shoulder = float(zs[np.linalg.norm(points[:, :2], axis=1) >= .9*radius].min())
        section = points[zs < shoulder-Z_EPS]
        if len(section):
            shaft = max(shaft, float(np.linalg.norm(section[:, :2], axis=1).max()))
        return dict(tip=tip, radius=radius, shaft=shaft, shoulder=shoulder,
                    segments=[[tip, shoulder, shaft, shaft], [shoulder, 0., radius, radius]],
                    split=1, issues=issues)
    end = q[:, [1, 2, 0]].reshape(-1, 3)
    v = end-points
    lo = np.minimum(zs, end[:, 2])
    hi = np.maximum(zs, end[:, 2])
    segments = []
    previous = 0.
    for low, high in zip(stations[:-1], stations[1:]):
        mid = .5*(low+high)
        crossing = (lo < mid) & (hi >= mid)
        if not crossing.any():
            raise ValueError("disconnected or missing axial section in the fastener")
        x, y = points[crossing], v[crossing]
        def width(z):
            t = np.clip((z-x[:, 2])/y[:, 2], 0., 1.)
            return float(np.linalg.norm(x[:, :2]+t[:, None]*y[:, :2], axis=1).max())
        r0 = max(previous, width(low))
        previous = max(r0, width(high))
        if segments and abs(segments[-1][2]-previous) < EPS and abs(r0-previous) < EPS:
            segments[-1][1] = float(high)
            segments[-1][3] = max(segments[-1][3], previous)
        else:
            segments.append([float(low), float(high), r0, previous])
    if abs(previous-radius) > .002:
        issues.append("unresolved axial extremum")
    # Use the long shaft land, avoiding the tip chamfer, to find the start
    # of the head. Conical heads can comprise several consecutive slopes.
    lands = [i for i, (z, t, a, b) in enumerate(segments)
             if z < tip*.45 and abs(a-b) < .002 and b < .98*radius]
    if lands:
        idx = max(lands, key=lambda i: segments[i][1]-segments[i][0])
        split = idx+1
        if seat_type != 'cone':
            # A flat underhead face is an abrupt increase, not a chamfer.
            split = max(range(idx+1, len(segments)),
                        key=lambda i: segments[i][2]-segments[i-1][3], default=split)
    else:
        split = len(segments)
    if split >= len(segments):
        if kind == 'screw':
            issues.append("no distinct screw head or underhead shoulder")
        shoulder = 0.
    else:
        shoulder = segments[split][0]
        if seat_type == 'cone' and not any(b-a > EPS for _, _, a, b in segments[split:]):
            issues.append("declared countersink has no conical head")
    shaft = segments[split-1][3]
    return dict(tip=tip, radius=radius, shaft=shaft, shoulder=shoulder,
                segments=segments, split=split, issues=issues)


def face_depth(q, xy, high):
    """First projected surface from above (high) or from below (low)."""
    values = np.full(len(xy), -np.inf if high else np.inf)
    for begin in range(0, len(q), 512):
        faces = q[begin:begin+512]
        a = faces[:, 0]
        b, c = faces[:, 1]-a, faces[:, 2]-a
        det = cross2(b, c)
        keep = np.abs(det) > 1e-13
        if not keep.any():
            continue
        a, b, c, det = (x[keep] for x in (a, b, c, det))
        x = xy[:, 0, None]-a[:, 0]
        y = xy[:, 1, None]-a[:, 1]
        u = (x*c[:, 1]-y*c[:, 0])/det
        v = (y*b[:, 0]-x*b[:, 1])/det
        covered = (u >= -1e-9) & (v >= -1e-9) & (u+v <= 1.000000001)
        z = a[:, 2]+u*b[:, 2]+v*c[:, 2]
        if high:
            # A wall passing above the outer face is an approach
            # obstruction, not the underhead working face.
            values = np.maximum(values, np.max(np.where(covered & (z <= .002), z, -np.inf), axis=1))
        else:
            values = np.minimum(values, np.min(np.where(covered, z, np.inf), axis=1))
    return values


def bearing(fastener, support, shape, seat_type, expected):
    """Only the named seat counts, even if a different part touches first."""
    r, shank = shape['radius'], shape['shaft']
    pin = shape['split'] == len(shape['segments'])
    inner = .05*r if pin else shank + .02*(r-shank)
    angles = np.arange(36)*np.pi/18
    directions = np.column_stack((np.cos(angles), np.sin(angles)))
    xy = np.concatenate([directions*i for i in np.linspace(inner, .985*r, 11)])
    low = face_depth(fastener, xy, False)
    high = face_depth(support, xy, True)
    gap = low-high
    valid = np.isfinite(gap)
    matching = valid & (np.abs(gap-expected) <= SEAT_TOL)
    observed = float(gap[valid].min()) if valid.any() else None
    contact = bool((valid & (np.abs(gap) <= SEAT_TOL)).any())
    rings = int(matching.reshape(11, 36).any(axis=1).sum())
    span = float(np.ptp(low[matching])) if matching.any() else None
    reasons = []
    if observed is None or abs(observed-expected) > SEAT_TOL:
        reasons.append("seat gap not verified on the named support")
    if rings < 2:
        reasons.append("insufficient bearing evidence across the working face")
    if seat_type == 'cone' and (span is None or span < SEAT_TOL):
        reasons.append("no conical working face contact")
    if seat_type == 'flat' and span is not None and span > SEAT_TOL:
        reasons.append("bearing is not flat")
    if seat_type == 'running' and contact:
        reasons.append("running seat touches its support")
    return dict(contact=contact, gap_mm=observed, samples=len(xy), valid=int(valid.sum()),
                matching=int(matching.sum()), rings=rings, axial_span_mm=span, issues=reasons)


class Part:
    """Cache mesh triangles and broad-phase bounds in the installed frame."""
    def __init__(self, path):
        try:
            self.mesh = trimesh.load(str(path), force='mesh')
            if not len(self.mesh.faces) or not np.isfinite(self.mesh.vertices).all():
                raise ValueError("empty or nonfinite mesh")
            self.bounds = np.array(self.mesh.bounds)
            self.closed = bool(self.mesh.is_volume)
        except Exception as exc:
            raise ValueError(f"{path.name}: unreadable solid: {exc}") from exc

    @cached_property
    def triangles(self):
        q = np.asarray(self.mesh.triangles)
        return q, q.min(axis=1), q.max(axis=1)

    @cached_property
    def solid(self):
        if not self.closed:
            return None
        solid = md.Manifold(md.Mesh64(np.ascontiguousarray(self.mesh.vertices, dtype='float64'),
                                     np.ascontiguousarray(self.mesh.faces, dtype='uint64')))
        return solid if solid.status() == md.Error.NoError and not solid.is_empty() else None

    def band_box(self, origin, rotation, radius, bottom, top):
        # The local z band in the original frame, with an exact circular box.
        axis = rotation[:, 2]
        e = radius*np.sqrt(np.maximum(0., 1.-axis*axis))
        low = origin+np.minimum(bottom*axis, top*axis)-e
        high = origin+np.maximum(bottom*axis, top*axis)+e
        if np.any(self.bounds[0] > high) or np.any(self.bounds[1] < low):
            return None
        return low, high

    def query(self, origin, rotation, radius, bottom, top):
        box = self.band_box(origin, rotation, radius, bottom, top)
        if box is None:
            return np.empty((0, 3, 3))
        low, high = box
        q, lo, hi = self.triangles
        take = ((hi >= low).all(axis=1) & (lo <= high).all(axis=1))
        return (q[take]-origin)@rotation


def overlap(a, b, relative):
    """Positive solid interference at the installed pose in b's frame."""
    if a.solid is None or b.solid is None:
        return None
    solid = a.solid.transform(relative[:3]) ^ b.solid
    if solid.status() != md.Error.NoError:
        return None
    return abs(float(solid.volume()))
