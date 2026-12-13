#!/usr/bin/env python3
"""Check embedded load-path, stiffness and FDM evidence against installed STLs.

python -B structure_gate.py pdm.json --meshes out/render_meshes [--release]

Use pdm["load_bearing"]=True for structural projects. The presence of a
structural_review, a load-bearing printed item or the redundant profile also
activates the gate. structural_review contains mesh (the frame STL stem),
structure, stiffness, fdm and optionally requirements and mesh_dir. Reports
must be JSON objects, never filenames. Unfavourable but complete reviews can
be retained as G1 rework / G2 hold with no released parts. Missing evidence,
stale bytes and unsupported approvals raise ValueError before export.
"""
import argparse
import io
import zipfile
import hashlib
import json
import math
from pathlib import Path


def gate_statuses(pdm):
    """Read the gate map or the named gate records used by the PDM explorer."""
    gates = pdm.get("gates", {})
    if isinstance(gates, dict):
        return dict(gates)
    statuses = {}
    for gate in gates:
        key = gate["id"]
        if key in statuses:
            raise ValueError(f"duplicate gate {key}")
        statuses[key] = gate.get("status", "open")
    return statuses


def _redundant(pdm):
    return pdm.get("structural_profile") == "redundant"


def required(pdm):
    return (_redundant(pdm) or "structural_review" in pdm or bool(pdm.get("load_bearing"))
            or any(isinstance(p, dict) and p.get("load_bearing") for p in pdm.get("printed", [])))


def _require(test, message):
    if not test:
        raise ValueError("structural review: " + message)


def _object(parent, key):
    value = parent.get(key)
    _require(isinstance(value, dict) and value, f"missing or invalid {key}")
    return value


def _number(row, key):
    v = row.get(key)
    _require(type(v) in (float, int) and math.isfinite(v) and v >= 0,
             f"{key} must be a non-negative finite number")
    return v


def _flag(row, key):
    _require(type(row.get(key)) is bool, f"missing boolean {key}")
    return row[key]


def _stem(name):
    _require(isinstance(name, str) and name.strip() and name == Path(name).name
             and "\\" not in name and name not in (".", ".."), f"invalid mesh name {name!r}")
    return name


def _sha(path):
    _require(path.is_file() and path.stat().st_size, f"missing or empty STL {path}")
    sha = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            sha.update(chunk)
    return sha.hexdigest()


def mesh_directory(pdm, pdm_file, override=None):
    """Resolve the actual review inputs, preferring snapshot-local meshes."""
    if override is not None:
        return Path(override)
    root = Path(pdm_file).resolve().parent
    if (root / "render_meshes").is_dir():
        return root / "render_meshes"
    review = pdm.get("structural_review")
    if isinstance(review, dict) and review.get("mesh_dir"):
        return root / review["mesh_dir"]
    if (root / "meshes").is_dir():
        return root / "meshes"
    return root / "out" / "render_meshes"


def _requirements(review, redundant):
    spec = review.get("requirements", {})
    _require(isinstance(spec, dict), "invalid requirements")
    defaults = {"min_paths": 6, "min_cases": 5, "min_pitches": 3, "min_loads": 4}
    known = set(defaults) | {"paths", "orientations", "loads"}
    _require(not (spec.keys() - known), f"unknown requirements {sorted(spec.keys()-known)}")
    result = {}
    for key, floor in defaults.items():
        floor = floor if redundant else 1
        minimum = spec.get(key, floor)
        _require(type(minimum) is int and minimum >= floor, f"{key} must be >= {floor}")
        result[key] = minimum
    for key in ("paths", "orientations", "loads"):
        names = spec.get(key, [])
        _require(isinstance(names, list) and all(isinstance(n, str) and n.strip() for n in names)
                 and len(set(names)) == len(names), f"invalid {key} requirements")
        result[key] = set(names)
    if redundant:
        result["orientations"].update(s + a for s in "+-" for a in "XYZ")
        _require(len(result["paths"]) >= result["min_paths"], "name all critical load paths")
    return result


def _structure(report, req, reasons):
    paths = _object(report, "paths")
    _require(req["paths"] <= paths.keys() and len(paths) >= req["min_paths"],
             "missing required load paths")
    flags = []
    for name, row in paths.items():
        _require(isinstance(row, dict) and name.strip(), "invalid load path")
        connected = _flag(row, "connected")
        gap = _number(row, "gap_mm")
        flags.append(connected)
        if not connected or gap > 0:
            reasons.append(f"{name}: disconnected or positive gap")
        if "sampled_bottleneck_mm2" in row and not _number(row, "sampled_bottleneck_mm2"):
            reasons.append(f"{name}: no continuous section")
    _require(_flag(report, "all_connected") == all(flags), "inconsistent all_connected")
    if "connected_count" in report:
        _require(report["connected_count"] == sum(flags), "inconsistent connected_count")
    if report.get("gate", "PASS") != "PASS":
        reasons.append("structural path decision pending")
    if report.get("watertight", True) is not True or report.get("bodies", 1) != 1:
        reasons.append("invalid frame topology")


def _stiffness(report, req, reasons, redundant):
    cases = report.get("cases")
    _require(isinstance(cases, list) and len(cases) >= req["min_cases"], "missing stiffness cases")
    names = set()
    for case in cases:
        _require(isinstance(case, dict) and isinstance(case.get("name"), str)
                 and case["name"].strip() and case["name"] not in names, "missing or duplicate stiffness case")
        names.add(case["name"])
        if not _flag(case, "ok"):
            reasons.append(f"stiffness failed: {case['name']}")
        elif "deflection_mm" not in case and "stress_MPa" not in case:
            reasons.append(f"{case['name']}: no quantitative hand result")
        inputs = case.get("inputs", {})
        _require(isinstance(inputs, dict), "invalid case inputs")
        if "limit_defl_mm" in inputs and _number(case, "deflection_mm") > _number(inputs, "limit_defl_mm"):
            reasons.append(f"{case['name']}: deflection exceeds design input")
        for value, limit in (("stress_MPa", "stress_limit_MPa"), ("deflection_mm", "limit_defl_mm")):
            if limit in case and _number(case, value) > _number(case, limit):
                reasons.append(f"{case['name']}: {value} exceeds limit")
    grids = report.get("fea")
    _require(isinstance(grids, list) and len(grids) >= req["min_pitches"], "missing FEA resolutions")
    pitches, expected = set(), None
    for grid in grids:
        _require(isinstance(grid, dict), "invalid FEA grid")
        if redundant or "sha256" in grid:
            _require(grid.get("sha256") == report["sha256"], "stale FEA grid SHA-256")
        pitch = _number(grid, "pitch_mm")
        _require(pitch > 0 and pitch not in pitches, "invalid or repeated FEA pitch")
        pitches.add(pitch)
        loads = _object(grid, "load_cases")
        _require(len(loads) >= req["min_loads"] and req["loads"] <= loads.keys()
                 and (expected is None or expected == loads.keys()), "incomplete or inconsistent FEA loads")
        expected = set(loads)
        for name, result in loads.items():
            _require(name.strip() and isinstance(result, dict) and result, f"no FEA result for {name}")
            _require(any(type(result.get(k)) in (int, float)
                         for k in ("response", "deflection_mm", "stress_MPa", "peak_displacement_mm")),
                     f"no quantitative FEA result for {name}")
            if result.get("ok", True) is not True or result.get("converged", True) is not True:
                reasons.append(f"FEA failed: {name} at {pitch} mm")
    if not _flag(report, "validated") or report.get("engineering_status", "PASS") != "PASS":
        reasons.append("stiffness validation pending")


def _trial(part, name, master, orientations, reasons):
    trials = _object(part, "trials")
    _require(orientations <= trials.keys(), f"{name}: missing FDM orientations")
    candidate = part.get("lowest_support_candidate")
    _require(isinstance(candidate, str) and candidate in trials, f"{name}: untested print orientation")
    for axis, trial in trials.items():
        _require(axis.strip() and isinstance(trial, dict), f"{name}: invalid FDM trial")
        _number(trial, "support_mm2")
        _number(trial, "bed_contact_mm2")
        fits = _object(trial, "fits")
        _require(all(type(b) is bool for b in fits.values()), f"{name}: invalid bed fit")
        _require(type(trial.get("bodies")) is int, f"{name}: missing body count")
        watertight = _flag(trial, "watertight")
        if not watertight or trial["bodies"] < 1:
            reasons.append(f"{name}: invalid solid at {axis}")
    chosen = trials[candidate]
    if (not any(chosen["fits"].values()) or not chosen["bed_contact_mm2"]
            or part.get("bed_contact_criterion_met", True) is not True):
        reasons.append(f"{name}: no usable bed placement")
    if master or chosen["bodies"] > 1:
        if _number(part, "min_interbody_gap_mm") <= 0 or part.get("max_interbody_overlap_mm3", 0) != 0:
            reasons.append(f"{name}: print-in-place clearance failed")
    for key in ("support_removal", "print_in_place"):
        evidence = _object(part, key)
        if not _flag(evidence, "validated"):
            reasons.append(f"{name}: {key} pending")


def _printed_names(pdm):
    rows = pdm.get("printed")
    _require(isinstance(rows, list) and rows, "missing printed BOM")
    names = set()
    for row in rows:
        _require(isinstance(row, dict) and isinstance(row.get("mesh"), str), "invalid printed BOM row")
        for value in row["mesh"].split(","):
            names.add(_stem(value.strip()))
    return names


def master_directory(root):
    root = Path(root)
    if root.name == "render_meshes" and (root.parent / "files").is_dir():
        return root.parent / "files"
    return root.parent / "masters"


def _fdm(pdm, report, root, frame, redundant, req, reasons):
    parts = _object(report, "parts")
    expected = _printed_names(pdm)
    _require(expected == parts.keys() and frame in expected, "FDM parts do not match the printed BOM")
    masters = report.get("masters", {})
    _require(isinstance(masters, dict) and not (parts.keys() & masters.keys()), "invalid FDM masters")
    master_dir = master_directory(root)
    if redundant:
        # Fixed and moving members are analysed individually AND as print-in-place masters.
        installed = {p.stem for p in root.glob("*.stl") if not p.stem.startswith(("BUY_", "HW"))}
        _require(installed == expected, "unexpected or unreviewed printed meshes")
        installed_masters = {p.stem for p in master_dir.glob("*.stl")} - expected
        _require(installed_masters <= masters.keys(), "missing print-in-place master review")
    if report.get("gate") != "PASS":
        _require(report.get("gate") in ("HOLD", "FAIL", "REWORK"), "invalid printability decision")
        reasons.append("printability not approved")
    for key in ("support_removal", "print_in_place"):
        if key in report and not _flag(_object(report, key), "validated"):
            reasons.append(f"assembly: {key} pending")
    hashes = {}
    for table, folder in ((parts, root), (masters, master_dir)):
        for name, part in table.items():
            digest = _sha(folder / (_stem(name) + ".stl"))
            _require(isinstance(part, dict) and part.get("sha256") == digest, f"stale FDM SHA-256 for {name}")
            hashes[name] = digest
            _trial(part, name, table is masters, req["orientations"], reasons)
    return hashes


def enforce(pdm, meshes, *, release=False):
    """Return a review for the actual STL directory or raise before any output."""
    if not required(pdm):
        return {"status": "N/A", "reasons": []}
    review = _object(pdm, "structural_review")
    json.dumps(review, allow_nan=False)
    redundant = _redundant(pdm)
    req = _requirements(review, redundant)
    frame = _stem(review.get("mesh"))
    _require(meshes is not None, "pass the installed STL directory")
    root = Path(meshes)
    frame_hash = _sha(root / (frame + ".stl"))
    reports = {key: _object(review, key) for key in ("structure", "stiffness", "fdm")}
    for key in ("structure", "stiffness"):
        _require(reports[key].get("sha256") == frame_hash, f"stale {key} SHA-256 for {frame}")
    reasons = []
    _structure(reports["structure"], req, reasons)
    _stiffness(reports["stiffness"], req, reasons, redundant)
    hashes = _fdm(pdm, reports["fdm"], root, frame, redundant, req, reasons)
    gates = gate_statuses(pdm)
    g1, g2 = gates.get("G1"), gates.get("G2")
    if reasons:
        _require((g1, g2) == ("rework", "hold") and not pdm.get("released"),
                 "negative evidence requires G1=rework, G2=hold, released=[]: " + reasons[0])
    else:
        _require((g1, g2) in (("rework","hold"), ("pass","hold"), ("pass","pass")),
                 "invalid structural gate state or waiver")
        _require(g2 == "pass" or not pdm.get("released"), "held parts cannot be released")
    if release:
        _require(not reasons and (g1, g2) == ("pass", "pass"), "release requires G1 and G2 pass")
    return dict(status="PASS" if g2 == "pass" else "HOLD", reasons=reasons,
                mesh=frame, sha256=frame_hash, verified_stl=hashes)


def _bed_axis(part):
    # Inverse of the exporter XYZ sequence applied to the downward bed normal.
    x, y = (math.radians(part.get(k, 0)) for k in ("rx", "ry"))
    v = (math.sin(y), -math.sin(x)*math.cos(y), -math.cos(x)*math.cos(y))
    for axis, component in zip("XYZ", v):
        if math.isclose(abs(component), 1.0, abs_tol=1e-10):
            return ("+" if component > 0 else "-") + axis
    return None


def plate_proof(pdm, check, job, plate):
    """Bind the issued 3MF to the reviewed STLs, tested orientations and job."""
    if check["status"] == "N/A":
        return None
    _require(check["status"] == "PASS", "plate is not released")
    review = pdm["structural_review"]
    fdm = review["fdm"]
    printer = plate.get("printer", job.get("printer", "a1mini"))
    bed = {"p1s":"p256", "a1":"p256", "x1":"p256", "big":"big400"}.get(printer, printer)
    _require(plate.get("parts"), "empty plate")
    for item in plate["parts"]:
        name = _stem(item.get("mesh", item["name"]))
        _require(name in check["verified_stl"] and _sha(Path(item["stl"])) == check["verified_stl"][name],
                 f"unreviewed or stale print STL {name}")
        record = fdm["parts"].get(name) or fdm["masters"][name]
        axis = record["lowest_support_candidate"]
        _require(_bed_axis(item) == axis, f"untested print pose for {name}")
        _require(record["trials"][axis]["fits"].get(bed) is True, f"untested bed fit for {name}")
    payload = dict(review=review, baseline=pdm.get("baseline"), printer=printer,
                   settings=job.get("settings"), plate=plate)
    return hashlib.sha256(json.dumps(payload, sort_keys=True, allow_nan=False).encode()).hexdigest()


def verify_3mf(raw, expected):
    """Reject unlabeled or stale released packages before publishing a manifest."""
    if expected is None:
        return
    try:
        with zipfile.ZipFile(io.BytesIO(raw)) as archive:
            proof = archive.read("Metadata/structural_review.sha256").decode("ascii")
            _require(proof == expected and not archive.testzip(), "stale or damaged 3MF")
    except (KeyError, zipfile.BadZipFile, UnicodeError) as exc:
        raise ValueError("structural review: missing 3MF provenance") from exc


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pdm", type=Path)
    parser.add_argument("--meshes", type=Path)
    parser.add_argument("--release", action="store_true")
    args = parser.parse_args()
    try:
        pdm = json.loads(args.pdm.read_text())
        result = enforce(pdm, mesh_directory(pdm, args.pdm, args.meshes), release=args.release)
    except (OSError, ValueError) as exc:
        parser.exit(1, f"FAIL {exc}\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
