#!/usr/bin/env python3
"""BOM completeness, sourcing and inventory check.

Usage: bom_check.py pdm.json [--meshes MESH_DIR] [--inventory inventory.csv] [--json out.json]

Checks every entry in bought[] and fasteners[]:
  - qty, source_url (http...), dims_status in {measured, datasheet, cad, icd, assumed}; price_eur needs price_date
  - assumed dimensions are listed as HOLD
With --meshes: every BUY_* mesh (except cables/plugs drawn as routing) must match a bought[] "mesh" pattern.
With --inventory (CSV columns: id,name,qty_have,qty_ordered,location,source_url,...): each bought item with
"inventory_id" (or same name) gets have / ordered / TO ORDER; the shortfall list is the order list.
Exit 1 if a bought item has no source link or a BUY_ mesh has no BOM line.
"""
import argparse, csv, glob, json, os, sys
from meshlib import match

STATUS = {"measured", "datasheet", "cad", "icd", "assumed"}


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("pdm"); ap.add_argument("--meshes"); ap.add_argument("--inventory"); ap.add_argument("--json")
    a = ap.parse_args(); P = json.load(open(a.pdm)); issues = []; hold = []; rows = []
    inv = {}
    if a.inventory:
        for r in csv.DictReader(open(a.inventory, encoding="utf-8")):
            inv[r.get("id") or r["name"]] = r; inv.setdefault(r["name"].lower(), r)
    for kind in ("bought", "fasteners"):
        for b in P.get(kind, []):
            n = b.get("name", "?")
            if not b.get("qty"): issues.append(f"{n}: no qty")
            if not str(b.get("source_url", "")).startswith("http") and not b.get("have"): issues.append(f"{n}: no source link")
            st = b.get("dims_status")
            if kind == "bought" and st not in STATUS: issues.append(f"{n}: dims_status missing ({st})")
            if st == "assumed": hold.append(n)
            if b.get("price_eur") is not None and not b.get("price_date"): issues.append(f"{n}: price without date")
            stock = "-"
            if inv:
                r = inv.get(b.get("inventory_id", "")) or inv.get(n.lower())
                need = float(b.get("qty", 0) or 0)
                if r is None: stock = "TO ORDER (not in inventory)"
                else:
                    have, ordered = float(r.get("qty_have") or 0), float(r.get("qty_ordered") or 0)
                    stock = "have" if have >= need else ("ordered" if have + ordered >= need else f"TO ORDER {need - have - ordered:g}")
            rows.append(dict(kind=kind, name=n, qty=b.get("qty"), status=st, source=b.get("source_url", ""), stock=stock))
    if a.meshes:
        for f in sorted(glob.glob(os.path.join(a.meshes, "BUY_*.stl"))):
            m = os.path.basename(f)[:-4]
            if m.startswith(("BUY_cable", "BUY_ffc", "BUY_plug")): continue
            rule=next((x for x in P.get("part_ids",[]) if match(m,[x["pattern"]])),{})
            if rule.get("included_in") and any(x.get("id")==rule["included_in"] for x in P.get("bought",[])): continue
            if not any(b.get("mesh") and match(m, [q.strip() for q in b["mesh"].split(",")]) for b in P.get("bought", [])): issues.append(f"mesh {m}: no BOM line")
    for r in rows: print(f"{r['kind'][:4]} {str(r['qty']):>6} {r['name'][:46]:46s} {str(r['status']):9s} {r['stock']:22s} {'link' if r['source'].startswith('http') else 'NO LINK'}")
    for i in issues: print("  ISSUE", i)
    if hold: print("  HOLD (assumed dims):", ", ".join(hold))
    order = [r for r in rows if str(r["stock"]).startswith("TO ORDER")]
    if order: print("  order list:", ", ".join(f"{r['name']} ({r['stock']})" for r in order))
    if a.json: json.dump(dict(rows=rows, issues=issues, hold=hold, order=order), open(a.json, "w"), indent=1)
    fail = any(("no source link" in i) or i.startswith("mesh ") for i in issues)
    print("FAIL" if fail else "PASS"); sys.exit(1 if fail else 0)


if __name__ == "__main__":
    main()
