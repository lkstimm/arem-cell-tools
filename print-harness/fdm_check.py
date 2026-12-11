#!/usr/bin/env python3
"""FDM printability check on STL files that are already in print orientation (the bed is the lowest z).

Usage: fdm_check.py DIR_OR_STL [...] [--printer a1mini|p256|big400] [--json out.json]

Per part: size, which beds it fits (A1 mini 180, 256 class, 400 cube; 90 deg rotation allowed), watertight,
number of bodies, bed contact area, and downward-facing regions steeper than 45 deg that are not on the bed:
  bridge/ledge<=10   short side <= 10.5 mm (prints as a bridge or short ledge; still check ledges > 2 mm)
  STEEP              mostly sloped overhang (between 45 deg and ~10 deg from horizontal), larger than 10.5 mm
  NEEDS SUPPORT      mostly horizontal and larger than 10.5 mm
Exit code 1 if any part needs support or does not fit the chosen printer.
"""
import argparse, glob, json, os, sys
import numpy as np, trimesh

BEDS = {"a1mini": (180, 180, 180), "p256": (256, 256, 256), "big400": (400, 400, 400)}
MARGIN = 4.0


def fits(ext, bed):
    a, b, c = ext
    X, Y, Z = bed
    return c <= Z and ((a <= X - MARGIN and b <= Y - MARGIN) or (b <= X - MARGIN and a <= Y - MARGIN))


def analyse(path, max_overhang=45.0, bridge=10.5, min_area=3.0):
    return analyse_mesh(trimesh.load(path, force="mesh"), max_overhang, bridge, min_area)


def analyse_mesh(m, max_overhang=45.0, bridge=10.5, min_area=3.0):
    if not len(m.faces) or not np.isfinite(m.vertices).all():
        raise ValueError("Invalid, empty or non-finite STL mesh")
    m.apply_translation((0, 0, -m.bounds[0][2]))
    fn = m.face_normals; cz = m.triangles_center[:, 2]
    thr = -np.cos(np.radians(max_overhang))
    bad = np.where((fn[:, 2] < thr) & (cz > 0.3))[0]
    regions = []
    if len(bad):
        s = set(bad.tolist())
        adj = [e for e in m.face_adjacency if e[0] in s and e[1] in s]
        for comp in trimesh.graph.connected_components(adj, nodes=bad):
            c = np.array(list(comp)); a = float(m.area_faces[c].sum())
            if a < min_area: continue
            v = m.triangles[c].reshape(-1, 3); ext = v.max(0) - v.min(0); span = float(min(ext[0], ext[1]))
            horiz = float(np.mean(fn[c][:, 2] < -0.98))
            kind = "bridge/ledge<=10" if span <= bridge else ("NEEDS SUPPORT" if horiz >= 0.5 else "STEEP")
            regions.append(dict(kind=kind, area_mm2=round(a, 1), span_mm=round(span, 1), z_mm=round(float(v[:, 2].min()), 1),
                                xy_mm=[round(float(x), 1) for x in v[:, :2].mean(0)]))
    ext = (m.bounds[1] - m.bounds[0]).tolist()
    bedf = (fn[:, 2] < -0.99) & (cz < 0.05)
    return dict(
        size_mm=[round(x, 1) for x in ext], fits={k: fits(ext, b) for k, b in BEDS.items()},
        watertight=bool(m.is_watertight), bodies=len(m.split(only_watertight=False)),
        volume_cm3=round(float(abs(m.volume)) / 1000, 1), bed_contact_mm2=round(float(m.area_faces[bedf].sum()), 1),
        support_mm2=round(sum(r["area_mm2"] for r in regions if r["kind"] == "NEEDS SUPPORT"), 1),
        steep_mm2=round(sum(r["area_mm2"] for r in regions if r["kind"] == "STEEP"), 1),
        regions=sorted(regions, key=lambda r: -r["area_mm2"])[:8])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("paths", nargs="+"); ap.add_argument("--printer", default="a1mini", choices=list(BEDS))
    ap.add_argument("--json")
    a = ap.parse_args()
    files = []
    for p in a.paths:
        files += sorted(glob.glob(os.path.join(p, "*.stl"))) if os.path.isdir(p) else [p]
    if not files: ap.error("No STL files found")
    rep, fail = {}, False
    for f in files:
        r = analyse(f); rep[os.path.basename(f)] = r
        ok = r["support_mm2"] == 0 and r["fits"][a.printer] and r["bodies"] == 1 and r["watertight"]
        fail |= not ok
        beds = ",".join(k for k, v in r["fits"].items() if v) or "NONE"
        print(f"{'OK ' if ok else 'XX '} {os.path.basename(f):40s} {r['size_mm']} fits[{beds}] support {r['support_mm2']} mm2 steep {r['steep_mm2']} "
              f"bodies {r['bodies']}{'' if r['watertight'] else ' NOT-WATERTIGHT'}")
        for g in r["regions"][:3]:
            if g["kind"] != "bridge/ledge<=10" or g["span_mm"] > 2.0:
                print(f"      {g['kind']:17s} {g['area_mm2']:7.1f} mm2 span {g['span_mm']} at z {g['z_mm']} xy {g['xy_mm']}")
    if a.json: json.dump(dict(printer=a.printer, parts=rep), open(a.json, "w"), indent=1)
    print(f"\n{'FAIL' if fail else 'PASS'}: {len(files)} parts, printer {a.printer} {BEDS[a.printer]}")
    sys.exit(1 if fail else 0)


if __name__ == "__main__":
    main()
