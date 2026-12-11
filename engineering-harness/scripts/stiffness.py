#!/usr/bin/env python3
"""First-order strength and stiffness for printed plates, arms and stems (hand formulas, no FEA).
Use it on every load path; use FEA (skfem/gmsh) when a result is within 2x of a limit.

Usage: stiffness.py cases.json [--json out.json]

cases.json:
[{"name": "plate edge under camera pods, held at the grip", "type": "cantilever",
  "length": 90, "width": 190, "thickness": 10, "material": "PETG", "walls": 4, "infill": 0.25,
  "hole_fraction": 0.18, "load_N": 6.0, "point": "end", "g_factor": 3.0, "limit_defl_mm": 0.2},
 {"name": "camera pod wall", "type": "cantilever", "length": 46, "width": 29.6, "thickness": 6, "load_N": 0.3, "mass_g": 20}]
- type cantilever (point load at the end, or "uniform"), or "simply_supported" (centre load).
- Effective modulus: printed shell (walls x 0.45 mm per face) at full E, core at E x infill^2; holes reduce
  the section by hole_fraction (stiffness) and add a stress concentration of 2.5.
- g_factor: dynamic factor (handheld bumps 2-3, drone 3-5, arm motion 2).
- Prints deflection, max bending stress vs the long-term limit (PETG 12 MPa, half across layers) and the first natural frequency.
"""
import argparse, json, math, sys

MAT = {"PETG": (2000.0, 12.0, 1.27), "PLA": (3000.0, 15.0, 1.24), "ASA": (2000.0, 12.0, 1.07), "PETG-CF": (3500.0, 15.0, 1.30)}


def section(c):
    E, s_lim, rho = MAT[c.get("material", "PETG")]
    b, t = c["width"], c["thickness"]; walls = c.get("walls", 4); fill = c.get("infill", 0.25)
    shell = min(t / 2, walls * 0.45)
    I_shell = b * (t ** 3 - (t - 2 * shell) ** 3) / 12; I_core = b * (t - 2 * shell) ** 3 / 12
    EI = E * (I_shell + I_core * fill ** 2) * (1 - c.get("hole_fraction", 0.0))
    return E, s_lim, rho, EI, b * t ** 2 / 6 * (1 - c.get("hole_fraction", 0.0))


def run(c):
    E, s_lim, rho, EI, W = section(c); L = c["length"]; F = c["load_N"] * c.get("g_factor", 1.0)
    if c["type"] == "cantilever":
        if c.get("point", "end") == "uniform": d = F * L ** 3 / (8 * EI); Mb = F * L / 2
        else: d = F * L ** 3 / (3 * EI); Mb = F * L
    else:
        d = F * L ** 3 / (48 * EI); Mb = F * L / 4
    kt = 2.5 if c.get("hole_fraction", 0) > 0 else 1.0
    sigma = Mb / W * kt; lim = s_lim / (2 if c.get("across_layers") else 1)
    k = F / d if d else float("inf")
    m = (c.get("mass_g") or c["load_N"] / 9.81 * 1000) / 1000
    f1 = 1 / (2 * math.pi) * math.sqrt(k * 1000 / m) if m > 0 and d else None
    ok = sigma <= lim and (d <= c.get("limit_defl_mm", float("inf")))
    return dict(name=c["name"], load_N=round(F, 2), deflection_mm=round(d, 3), stress_MPa=round(sigma, 2), stress_limit_MPa=lim,
                stiffness_N_per_mm=round(k, 1), f1_Hz=round(f1, 0) if f1 else None, ok=ok)


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("cases"); ap.add_argument("--json"); a = ap.parse_args()
    out = [run(c) for c in json.load(open(a.cases))]; fail = False
    for r in out:
        fail |= not r["ok"]
        print(f"{'ok  ' if r['ok'] else 'FAIL'} {r['name']}: {r['load_N']} N -> {r['deflection_mm']} mm, {r['stress_MPa']} MPa (limit {r['stress_limit_MPa']}), "
              f"k {r['stiffness_N_per_mm']} N/mm, f1 {r['f1_Hz']} Hz")
    print("estimate (hand formulas); confirm with FEA when within 2x of a limit")
    if a.json: json.dump(out, open(a.json, "w"), indent=1)
    sys.exit(1 if fail else 0)


if __name__ == "__main__":
    main()
