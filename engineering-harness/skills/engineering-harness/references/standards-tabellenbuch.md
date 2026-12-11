# Mechanical standards and FDM design guidance

Lukas Timm’s design rule is to name the mating feature and the fit for every fastener. Use the applicable edition of the cited standard or an authorized engineering handbook such as the Tabellenbuch Metall to look up limits. Record the source, edition, nominal size, tolerance or fit class, and numeric limits in the project drawing or check inputs. The FDM starting values below come from the harness design process. Confirm them on the intended printer with a fit coupon.

## 1. Every fastener is a pair (Paarung)

| Element | Mating element(s) that must exist in the model | Check |
|---|---|---|
| Screw (HWS_) | thread: heat-set insert (HWI_), nut (HWN_), metal thread in a bought part, or self-tap length ≥ 1.5-2 d in PETG; seat for the head (counterbore/flat); clearance hole in every clamped part | `fastener_check.py` (no thread / short engagement), `section_views.py` |
| Pin (HWP_) | a hole in BOTH parts, ≥ 2 mm (better 1.5 d) engagement each; fit designation per side (press / transition / clearance) | `fastener_check.py` (pin held by < 2 parts = FAIL) |
| Insert (HWI_) | the hole per maker (ruthex M3: Ø4.0, depth ≥ 6.7), wall ≥ 2.0 mm, a screw that reaches ≥ 0.8 × insert length | `fastener_check.py` |
| Standoff / spacer | screw or thread at both ends, seated faces on both parts | `fastener_check.py` (spacer) + section |
| Hole in a printed part | a fastener, pin, cable or a written reason (vent, weight, grid pattern) | design review |
| Plug / connector | the receptacle, pull space, cable route | `cable_plan.py` |

## 2. Clearance holes (ISO 273)

Look up the nominal fastener size and select the fine, medium or coarse clearance series according to the assembly and its tolerance chain. Record the resulting bore diameter in the model. For horizontal printed holes, the harness starts by adding 0.1 mm to its printed allowance and using a teardrop or flat top above Ø6 mm, then confirms by coupon.

## 3. Counterbores and seating faces (DIN 974-1, ISO 4762)

Look up the head envelope for the fastener you actually buy, then use the applicable counterbore or countersink designation. Use ISO 7380, DIN 7984 or ISO 10642 when applicable to button, low-profile or countersunk heads. Include driver clearance and space for the head to sit flush where the design requires it. For a printed coupon, the harness starts with 0.2 mm added to the diameter and 0.4 mm to the head depth for a flush seat.

## 4. Screw lengths (ISO 4762 and selected supplier)

Calculate clamped thickness plus engagement plus any washer. Look up the available nominal lengths, round to the next suitable size and check that the screw cannot bottom out. Harness starting values for engagement are at least 0.8 diameter in a steel nut, 1.0–1.25 in a tapped steel or cast thread, 1.5–2 in aluminium, and 2–2.5 in self-tapping PETG or PLA (1.5 minimum). Check the insert manufacturer’s engagement limits. The harness leaves at least 1 mm at the bottom of a blind hole.

## 5. Fits for pins and bores (ISO 286 and selected pin standard)

Choose the fit for each joint by its job: fixed, removable locating, clearance or bearing. Use the applicable ISO 286 diameter range and hole/shaft tolerance classes to calculate the worst-case interference or clearance. For the dowel itself, consult the appropriate ISO 2338 or ISO 8734 designation and the supplier drawing. Record each side of the joint explicitly.

**FDM translation:** post-process a bore to reach a specified metal fit. Where a printed fit is suitable, the PETG starting points are a bore at pin diameter minus 0.1 mm for a press trial, plus 0.1 mm for a slip trial, or a further 0.05 mm for a horizontal slip bore. For example, label a reamed Ø3 bore with the applicable H7 designation and label a trial printed slip bore “Ø3.1 printed, slip”. Verify the actual dimensions with the fit coupon.

## 6. General tolerances (ISO 2768-1 where applicable)

Specify the general class on the drawing and look up its values for the relevant size ranges in the edition selected for the project. State the tolerances of functional features individually. Use a fit coupon for pins, bores and mating faces instead of assuming the printer holds the class across all orientations.

## 7. Edge distance and bearing (Randabstand, Lochleibung)

| Material / process | min centre-to-edge e1 (load direction) | min centre-to-edge e2 (side) | min wall hole-edge | min ligament hole-hole | bearing pressure allowable (static, incl. safety) |
|---|---|---|---|---|---|
| Steel connection | per applicable joint and load case in EN 1993-1-8 | per EN 1993-1-8 | per joint design | per EN 1993-1-8 | per EN 1993-1-8 |
| Aluminium 6061/6082 | 1.5 d | 1.5 d | 1.0 | 1.0 d | ~150-200 MPa |
| FDM PETG/PLA/ASA (printed hole, perimeters around it) | **2.5 d** | **2.0 d** | **≥ 1.3 (3 perimeters)**, around inserts ≥ 2.0 | ≥ 1.3 and ≥ 0.5 d | PETG 20, PLA 25, ASA 18 MPa (in-plane); across layers × 0.5 |
| FDM, hole axis parallel to layers (horizontal hole) | 3 d | 2.5 d | ≥ 2.0 | ≥ 1.5 | × 0.5 (layers peel) |

Bearing check p = F / (d × t) ≤ allowable; t = clamped thickness of that part. For pins and screws in shear through a printed part this is usually the limit, not the steel. Locating-only pins (no load) may use 2.0 d centre-to-edge; say so in the design log.

## 8. Thread engagement in FDM (from insert data and AREM practice)

| Joint | Rule |
|---|---|
| Heat-set insert M3 (ruthex RX-M3×5.7) | hole Ø4.0, depth ≥ 6.7; wall ≥ 2.0; screw engages ≥ 4.5 mm |
| Self-tapping M2 into PETG | pilot Ø1.6-1.7, engagement ≥ 4 mm (2 d), boss Ø ≥ 4.6 (wall ≥ 1.4) |
| Self-tapping M3 into PETG | pilot Ø2.5-2.6, engagement ≥ 6 mm, boss Ø ≥ 6.5; only where it is assembled ≤ 3 times |
| Nut trap M3 (ISO 4032) | look up the selected nut’s width across flats and thickness, then add 0.2 mm and 0.3 mm respectively for the initial printed coupon, nut inserted from the side away from the load |

## 9. How the harness uses this

- Every fit in the model carries a designation in the design log and on the drawing (e.g. "pin Ø3 m6 / plate Ø3 H7 reamed, pod Ø2.9 printed press").
- `tolerance_stack.py` chains take explicit numeric limits from the project’s cited standard, measurement or coupon. A printed starting allowance such as ±0.15 mm is a modelling input until checked. A dimension measured from a photo is recorded with its uncertainty, for example ±0.5 mm, until a caliper value is available.
- `fastener_check.py` enforces the pairing and prints edge/wall warnings that are confirmed in `section_views.py` pictures.

Save this synthetic tolerance stack as `chains.json` and pass it to `tolerance_stack.py` to compare worst-case and statistical results.

```json
[
  {
    "name": "Printed coupon clearance",
    "items": [
      {"name": "printed bore", "nom": 3.35, "tol": 0.15, "sign": 1},
      {"name": "sample pin", "nom": 3.0, "tol": 0.05, "sign": -1}
    ],
    "req": {"min": 0.10, "max": 0.60}
  }
]
```
