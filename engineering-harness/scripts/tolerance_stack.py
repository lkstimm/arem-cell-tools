#!/usr/bin/env python3
"""Tolerance chains: worst case, RSS and Monte Carlo failure rate.

Usage: tolerance_stack.py chains.json [--n 200000] [--json out.json]

chains.json:
[{"name": "pin pod -> plate repeatability", "req": {"max": 0.15},
  "items": [{"name": "pin hole plate (reamed)", "nom": 0.0, "tol": 0.02, "sign": 1},
            {"name": "pin h6", "nom": 0.0, "tol": 0.003, "sign": -1}],
  "shrink": {"length": 15.0, "pct": [0.15, 0.45]}, "adjust": 0.0}]
- nom/tol: nominal and symmetric +-tol of each contributor, sign +1/-1 in the chain.
- shrink: optional PETG shrink over a length, as bias (mean) + spread (uniform over the pct range).
- adjust: range an adjustment (slot, float) can absorb on top.
A chain passes if worst case is inside the requirement, or RSS is inside and |worst| <= requirement + adjust.
"""
import argparse, json, sys
import numpy as np


def run(c, n):
    nom = sum(i["sign"] * i["nom"] for i in c["items"])
    wc = sum(abs(i["tol"]) for i in c["items"]); rss = float(np.sqrt(sum(i["tol"] ** 2 for i in c["items"])))
    sh = c.get("shrink"); bias = spread = 0.0
    rng = np.random.default_rng(1)
    samp = np.full(n, nom, float)
    for i in c["items"]: samp += i["sign"] * rng.uniform(-i["tol"], i["tol"], n) if i.get("dist", "uniform") == "uniform" else i["sign"] * rng.normal(0, i["tol"] / 3, n)
    if sh:
        lo, hi = [p / 100 * sh["length"] for p in sh["pct"]]; bias = -(lo + hi) / 2; spread = (hi - lo) / 2
        samp += -rng.uniform(lo, hi, n); wc += spread; rss = float(np.sqrt(rss ** 2 + (spread / np.sqrt(3)) ** 2))
    req = c["req"]; lo_r, hi_r = req.get("min", -np.inf), req.get("max", np.inf)
    w_lo, w_hi = nom + bias - wc, nom + bias + wc; r_lo, r_hi = nom + bias - rss, nom + bias + rss
    fail_rate = float(np.mean((samp < lo_r) | (samp > hi_r)))
    adj = c.get("adjust", 0.0)
    wc_ok = w_lo >= lo_r and w_hi <= hi_r
    ok = wc_ok or (r_lo >= lo_r and r_hi <= hi_r and w_lo >= lo_r - adj and w_hi <= hi_r + adj)
    return dict(name=c["name"], nominal=round(nom + bias, 3), worst=[round(w_lo, 3), round(w_hi, 3)], rss=[round(r_lo, 3), round(r_hi, 3)],
                mc_fail_pct=round(100 * fail_rate, 3), requirement=[lo_r, hi_r], pass_worst_case=wc_ok, ok=ok)


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("chains"); ap.add_argument("--n", type=int, default=200000); ap.add_argument("--json")
    a = ap.parse_args(); out = [run(c, a.n) for c in json.load(open(a.chains))]; fail = False
    for r in out:
        fail |= not r["ok"]
        tag = "ok (worst case)" if r["pass_worst_case"] else ("ok (RSS + adjustment)" if r["ok"] else "FAIL")
        print(f"{tag:22s} {r['name']}: nominal {r['nominal']}, worst {r['worst']}, RSS {r['rss']}, MC fail {r['mc_fail_pct']} %, req {r['requirement']}")
    if a.json: json.dump(out, open(a.json, "w"), indent=1)
    print("FAIL" if fail else "PASS"); sys.exit(1 if fail else 0)


if __name__ == "__main__":
    main()
