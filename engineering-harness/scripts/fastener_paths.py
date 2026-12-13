"""Measure axial removal paths and their reverse insertion paths from full CAD STLs.

measure(mesh_dir, plan) returns a JSON-compatible mapping by installed STL
stem. Stage and service transforms are active, right-handed, rigid 4x4
matrices from the installed frame. All lengths are mm. A moving item's
head point is the centre of its outermost face, axis points out. No
patterns or inferred omissions. The default service model contains every
STL. A service obstruction is recorded independently of planned assembly.

The mesh of the moving part supplies its tip, shaft and head profile.
Surface clearances are computed over continuous axial sweeps including the
approach of the tool, handle and a cylindrical hand proxy. Positive axial
travel is long enough to clear the entire stage. Gaps are nominal, not
tolerance, thread, torque, strength or ergonomics qualifications.
"""
from pathlib import Path
import math
import numpy as np

if __package__:
    from . import fastener_paths_geometry as geom
else:
    import fastener_paths_geometry as geom

EPS, Z_EPS = geom.EPS, geom.Z_EPS
IDENTITY = np.eye(4)
CHANNELS = ('head', 'shaft', 'tool', 'handle', 'hand')


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def number(item, name, *, zero=False):
    x = item.get(name)
    require(type(x) in (float, int) and math.isfinite(x) and (x >= 0 if zero else x > 0),
            f"invalid {name}")
    return float(x)


def array(value, shape, label):
    try:
        x = np.asarray(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{label}: malformed numeric array") from exc
    require(x.shape == shape and x.dtype.kind in "iuf" and np.isfinite(x).all(),
            f"{label}: expected finite array of shape {shape}")
    return x.astype(float)


def rigid(matrix):
    m = array(matrix, (4, 4), "transform")
    r = m[:3, :3]
    require(np.max(np.abs(m[3]-IDENTITY[3])) < 1e-8 and
            np.max(np.abs(r.T@r-np.eye(3))) < 1e-7 and np.linalg.det(r) > 0,
            "nonrigid transform")
    return m


def stage(raw, parts):
    require(isinstance(raw, dict), "stage must be a mapping")
    ids = raw.get('present')
    require(isinstance(ids, list) and ids and all(isinstance(n, str) and n for n in ids)
            and len(ids) == len(set(ids)), "missing, invalid or duplicate present IDs")
    transforms = raw.get('transforms', {})
    require(isinstance(transforms, dict), "invalid transforms")
    unknown = (set(ids) | set(transforms))-set(parts)
    require(not unknown, f"unknown meshes: {sorted(unknown)}")
    mats = {n: rigid(t) for n, t in transforms.items()}
    active = {n: mats.get(n, IDENTITY) for n in sorted(ids)}
    # Direction-independent travel bound, computed once for the whole pose.
    lo, hi = np.full(3, np.inf), np.full(3, -np.inf)
    for name, t in active.items():
        box = parts[name].bounds
        c = t[:3, :3]@box.mean(axis=0)+t[:3, 3]
        size = np.abs(t[:3, :3])@((box[1]-box[0])*.5)
        lo, hi = np.minimum(lo, c-size), np.maximum(hi, c+size)
    return active, float(np.linalg.norm(hi-lo))


def validate(n, item, active, service):
    require(isinstance(item, dict), "bad item")
    require(n in active and n in service, f"{n}: missing moving mesh at assembly or service")
    for field in ('seat', 'mate'):
        partner = item.get(field)
        require(isinstance(partner, str) and partner != n and partner in active and partner in service,
                f"{n}: missing or invalid {field} partner")
    require(item.get('kind') in ('screw', 'sleeve', 'pin'), "unrecognised kind")
    require(isinstance(item.get('drive'), str) and item['drive'].strip(), "missing drive")
    for key in ('tool_d', 'tool_length', 'handle_d', 'handle_length', 'hand_d'):
        number(item, key)
    number(item, 'reserve_mm', zero=True)
    typ = item.get('seat_type')
    require(typ in ('flat', 'cone', 'running'), "unrecognised seat type")
    gap = number(item, 'seat_gap_mm', zero=True)
    travel = number(item, 'seat_travel_mm', zero=True)
    require((gap > 0) == (typ == 'running'), "only running seats have a positive seat gap")
    require(not travel or typ == 'cone', "only a conical seat can use seat travel")
    h = array(item.get('head'), (3,), "head")
    axis = array(item.get('axis'), (3,), "axis")
    length = float(np.linalg.norm(axis))
    require(abs(length-1.) < 1e-6, "outward axis must be a unit vector")
    return h, geom.frame(axis/length)


def relative(a, b):
    """Rigid transform from part a's reference frame to part b's frame."""
    m = IDENTITY.copy()
    m[:3, :3] = b[:3, :3].T @ a[:3, :3]
    m[:3, 3] = b[:3, :3].T @ (a[:3, 3]-b[:3, 3])
    return m


def record(nearest, name, ob, result):
    if result is None:
        return
    gap, z = result
    if name not in nearest or gap < nearest[name]['gap_mm']:
        nearest[name] = dict(id=ob, gap_mm=round(gap, 8), at_mm=round(z, 8))


def inspect_part(parts, n, item, pose, shape, h, frame, moving):
    active, extent = pose
    tip, shoulder = shape['tip'], shape['shoulder']
    radius, shaft = shape['radius'], shape['shaft']
    pin = shape['split'] == len(shape['segments'])
    allowance = item['reserve_mm']
    pad = max(geom.REPORT_RANGE, allowance+EPS)
    travel = extent-tip+pad
    blade = item['tool_length']
    handle = item['handle_length']
    grip = blade+min(15., handle*.5)
    gauges = {
        'tool': (Z_EPS, travel+blade, item['tool_d']*.5),
        'handle': (blade, travel+blade+handle, item['handle_d']*.5),
        'hand': (grip, travel+blade+handle, item['hand_d']*.5),
    }
    limit = max(radius, *(v[2] for v in gauges.values()))+pad
    nearest, contact, volumes, obstacles = {}, {}, {}, {k: {} for k in CHANNELS}
    unknown, issues, tip_hits, seating = [], [], [], {}
    mate_gap = None

    def warn(key, name, gap):
        obstacles[key][name] = round(min(gap, obstacles[key].get(name, math.inf)), 8)

    def approach(key, ob, q, lo, hi, r, *, report=None):
        answer = geom.radial_gap(q, lo, hi, r, pad=pad)
        record(nearest, report or key, ob, answer)
        if answer is None:
            return
        gap = answer[0]
        if gap <= EPS:
            warn(key, ob, gap)
        elif gap < allowance-EPS:
            issues.append(f"{key} reserve below target at {ob}")

    for ob, transform in active.items():
        if ob == n:
            continue
        counterpart = parts[ob]
        matrix = relative(active[n], transform)
        origin = matrix[:3, :3]@h+matrix[:3, 3]
        local_frame = matrix[:3, :3]@frame
        q = counterpart.query(origin, local_frame, limit, tip-pad, travel+blade+handle)
        if ob == item['seat']:
            region = geom.crop(q, [-radius, -radius, tip-pad], [radius, radius, travel])
            contact = geom.bearing(moving, region, shape, item['seat_type'], item['seat_gap_mm'])
            issues.extend(contact['issues'])
        if not counterpart.closed:
            # Even an open shell with a missing near cap and no surface
            # intersection must remain unresolved when the path enters
            # its bounding volume. Do not use the wider reporting pad.
            bands = [(tip, travel, radius), *gauges.values()]
            if ob in (item['seat'], item['mate']) or any(
                    counterpart.band_box(origin, local_frame, r+allowance, lo, hi) is not None
                    for lo, hi, r in bands):
                unknown.append(ob)
        if not len(q):
            continue
        for key, (start, end, size) in gauges.items():
            approach(key, ob, q, start, end, size)

        # The free head approach and the mating cone are separate. The
        # named seat is still tested against the actual metal and tool.
        seat = ob == item['seat']
        mate = ob == item['mate']
        travel_in_seat = item['seat_travel_mm'] if seat else 0.
        body = geom.crop(q, [-radius-pad, -radius-pad, tip-pad],
                         [radius+pad, radius+pad, travel])
        if not len(body):
            continue
        approach('head', ob, body, travel_in_seat+Z_EPS, travel, radius)
        record(nearest, 'head_raw', ob, geom.radial_gap(body, .02, travel, radius, pad=pad))
        if travel_in_seat:
            answer = geom.radial_gap(body, Z_EPS, travel_in_seat+Z_EPS, radius, pad=pad)
            record(nearest, 'seat_entry', ob, answer)
            if answer is not None and answer[0] < -EPS:
                # The first infinitesimal motion can still lie inside
                # the STL chord error of a mating cone. Never forgive
                # a separate lip or an off-seat fastener.
                outer = geom.radial_gap(body, .02, travel_in_seat+Z_EPS, radius, pad=pad)
                if (contact['issues'] or answer[0] < -geom.SEAT_TOL or
                        (outer is not None and outer[0] < -EPS)):
                    warn('head', ob, answer[0])
                else:
                    seating[ob] = "negative chord gap at cone origin, review exact bearing faces"

        # Every shaft moves through the complete approach path too.
        free = geom.radial_gap(body, Z_EPS, travel, shaft, pad=pad)
        record(nearest, 'shaft_approach', ob, free)
        if free is not None and free[0] <= EPS:
            warn('shaft', ob, free[0])

        seated = geom.crop(body, [-radius-pad, -radius-pad, tip-pad],
                           [radius+pad, radius+pad, Z_EPS])
        if not len(seated):
            continue
        evidence = geom.radial_gap(seated, tip+Z_EPS, shoulder-Z_EPS, shaft, pad=pad)
        record(nearest, 'bore', ob, evidence)
        if mate and evidence is not None:
            mate_gap = evidence[0]
        # Check the immediate distal face independently of the bore. An
        # insert may bear on the shaft but must not hide a closed bottom.
        tip_r = shape['segments'][0][2]
        tip_answer = geom.radial_gap(seated, tip-Z_EPS, tip+min(.25, -tip/10), max(tip_r-EPS, 0.), pad=pad)
        record(nearest, 'tip', ob, tip_answer)
        if (tip_answer is not None and tip_answer[0] < -EPS and not (pin and seat)
                and (not mate or tip_answer[0] < -geom.SEAT_TOL)):
            tip_hits.append(ob)
            warn('shaft', ob, tip_answer[0])
        record(nearest, 'beyond_tip', ob,
               geom.radial_gap(seated, tip-pad, tip-Z_EPS, tip_r, pad=pad))
        # Verify the actual installed solids as well as the conservative
        # turning envelope. Never remove the whole named mate or support.
        check = geom.crop(seated, [-radius-EPS, -radius-EPS, tip-EPS],
                         [radius+EPS, radius+EPS, EPS])
        if not len(check):
            continue
        volume = geom.overlap(parts[n], counterpart, matrix)
        if volume is None:
            unknown.append(ob)
        elif volume > 1e-4:
            volumes[ob] = round(volume, 8)
        elif volume > 1e-8:
            if seat and not contact['issues']:
                seating[ob] = f"mesh contact residual {volume:.7g} mm³, review exact bearing faces"
            else:
                volumes[ob] = round(volume, 10)

        hits = []
        for i, (start, end, r0, r1) in enumerate(shape['segments']):
            key = 'shaft' if i < shape['split'] else 'head'
            # Avoid counting the end plane itself as radial overlap on
            # the designated seat. The face is checked by bearing rays.
            a = start
            if seat and (key == 'head' or pin) and i == (0 if pin else shape['split']):
                a += .002
            if mate and key == 'shaft' and i > 0:
                a += Z_EPS
            if end <= a:
                a = start
            r = r0+(r1-r0)*(a-start)/(end-start)
            answer = geom.radial_gap(check, a, end, r, r1, pad=pad)
            record(nearest, key+'_sweep', ob, answer)
            if answer is None:
                continue
            gap = answer[0]
            if gap > EPS:
                continue
            hits.append(key)
            if (seat and key == 'head' and item['seat_type'] == 'cone'
                    and not contact['issues'] and ob not in volumes):
                # The actual mating triangles can coincide even when a
                # polygonal countersink is smaller than the circumcircle.
                if gap < -geom.SEAT_TOL:
                    warn(key, ob, gap)
                    issues.append(f"cone envelope requires clarification at {ob}")
                continue
            if key == 'shaft' and mate and ob not in volumes:
                if gap < -EPS:
                    issues.append(f"nominal shaft envelope enters mate {ob}")
                continue
            warn(key, ob, gap)
        if ob in volumes:
            for key in set(hits or ['shaft']):
                warn(key, ob, 0.)
    if not parts[n].closed:
        unknown.append(n)
    if mate_gap is None or mate_gap > max(.25, allowance):
        issues.append("shaft does not approach the declared mate")
    if unknown:
        issues.append("open or unresolved solids: "+", ".join(sorted(set(unknown))))
    if volumes:
        issues.append("seated solid overlap: "+", ".join(sorted(volumes)))
    return dict(blockers={k: sorted(v) for k, v in obstacles.items()},
                margins=obstacles, seat=contact, nearest=nearest, tip=sorted(tip_hits),
                unresolved=sorted(set(unknown)), overlaps_mm3=volumes, seat_diagnostics=seating,
                approach_mm=travel, reporting_radius_mm=pad, issues=sorted(set(issues)))


def measure(mesh_dir: Path, plan: dict) -> dict:
    """Replay the submitted physical sequence. Invalid geometry inputs fail closed.

    Each item's assembly and service dictionaries contain blocking IDs for
    head, shaft (including tip), tool, handle and hand. Assembly issues and
    unknown service geometry require review. Service-only obstructions and
    reserve shortfalls remain visible separately for the service plan.
    """
    folder = Path(mesh_dir)
    require(folder.is_dir(), "missing mesh directory")
    files = sorted(f for f in folder.iterdir() if f.suffix.lower() == '.stl')
    require(files and len({f.stem for f in files}) == len(files), "missing or ambiguous STL set")
    require(isinstance(plan, dict) and isinstance(plan.get('items'), dict)
            and plan['items'], "missing items")
    require(isinstance(plan.get('stages'), list) and plan['stages'], "missing stages")
    parts = {f.stem: geom.Part(f) for f in files}
    stages = {}
    for value in plan['stages']:
        key = value.get('id') if isinstance(value, dict) else None
        require(isinstance(key, str) and key and key not in stages, "missing or duplicate stage id")
        stages[key] = stage(value, parts)
    service = stage(plan.get('service', dict(present=list(parts))), parts)
    result = {}
    for n, item in plan['items'].items():
        require(isinstance(n, str) and n in parts, f"{n}: unknown moving mesh")
        require(isinstance(item, dict) and isinstance(item.get('stage'), str)
                and item['stage'] in stages, f"{n}: unknown stage")
        assembly = stages[item['stage']]
        h, rotation = validate(n, item, assembly[0], service[0])
        moving = (parts[n].triangles[0]-h)@rotation
        shape = geom.profile(moving, item['kind'], item['seat_type'])
        observations = {}
        for role, pose in (('assembly', assembly), ('service', service)):
            observations[role] = inspect_part(parts, n, item, pose, shape, h, rotation, moving)
        a, s = observations['assembly'], observations['service']
        issues = shape['issues']+a['issues']
        if s['unresolved']:
            issues.append("unresolved service geometry: "+", ".join(s['unresolved']))
        result[n] = dict(assembly=a['blockers'], service=s['blockers'],
                         seat=a['seat'], issues=sorted(set(issues)), profile=shape,
                         details=observations)
    return result
