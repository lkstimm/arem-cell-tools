#!/usr/bin/env python3
"""Mass and centre of mass of an assembly from world-frame meshes.

Usage: mass_com.py MESH_DIR pdm.json [--skip 'BUY_phone*'] [--grip x,y] [--json out.json]

Printed parts (no BUY_ prefix): volume x density x effective fill (pdm.json "print_defaults": density 1.27, fill 0.55).
Bought parts: "mass_g" from pdm.json bought[] matched by "mesh" pattern; mesh centroid as their CoM.
Bought meshes without a mass are listed (they must get a mass, datasheet or estimate).
--grip: handle/mount position in x,y; prints the horizontal offset of the CoM and the tipping moment.
"""
import argparse, json, math
import numpy as np
from meshlib import load_dir, match


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("dir"); ap.add_argument("pdm")
    ap.add_argument("--skip", action="append", default=[]); ap.add_argument("--grip"); ap.add_argument("--json")
    a = ap.parse_args()
    P = json.load(open(a.pdm)); pd = P.get("print_defaults", {}); rho = pd.get("density", 1.27); fill = pd.get("fill", 0.55)
    M = load_dir(a.dir, a.skip + ["BUY_cable*", "BUY_ffc*", "BUY_plug*"])
    tot = 0.0; mom = np.zeros(3); missing = []; rows = []; used = set()
    for n, m in M.items():
        if n.startswith("BUY_"):
            b = next((b for b in P.get("bought", []) if b.get("mesh") and match(n, [b["mesh"]])), None)
            if not b or b.get("mass_g") is None: missing.append(n); continue
            k = b["mesh"]; share = sum(1 for x in M if match(x, [k]))
            g = b["mass_g"] / max(1, share) * (b.get("qty", 1) if share == 1 else 1)
            c = m.centroid; used.add(b["name"])
        else:
            g = abs(m.volume) / 1000 * rho * fill; c = m.center_mass if m.is_watertight else m.centroid
        tot += g; mom += g * np.array(c); rows.append((n, round(g, 1)))
    for b in P.get("bought", []):                      # items without mesh but with a position
        if b.get("pos") and b.get("mass_g") and b["name"] not in used:
            tot += b["mass_g"]; mom += b["mass_g"] * np.array(b["pos"]); rows.append((b["name"], b["mass_g"]))
    com = (mom / tot).tolist()
    print(f"mass {tot:.0f} g, CoM [{com[0]:.1f}, {com[1]:.1f}, {com[2]:.1f}] mm")
    res = dict(mass_g=round(tot, 1), com_mm=[round(x, 1) for x in com], missing_mass=missing, parts=rows)
    if a.grip:
        gx, gy = [float(v) for v in a.grip.split(",")]; off = math.hypot(com[0] - gx, com[1] - gy)
        res["grip_offset_mm"] = round(off, 1); res["grip_moment_Nm"] = round(tot / 1000 * 9.81 * off / 1000, 2)
        print(f"grip at ({gx}, {gy}): CoM offset {off:.0f} mm, moment {res['grip_moment_Nm']} Nm")
    if missing: print("bought meshes without mass:", missing)
    if a.json: json.dump(res, open(a.json, "w"), indent=1)


if __name__ == "__main__":
    main()
