# Fits, inserts, print defaults

Starting values for a tuned 0.4 mm nozzle printer in PETG. A printed coupon overrides them. State them in the print sheet.

## Printers

| Printer profile | Nominal build volume (x × y × z) |
|---|---|
| Bambu A1 mini | 180 × 180 × 180 mm |
| 256 mm Bambu profiles (P1S/X1/A1) | 256 × 256 × 256 mm |
| Other printers | Check the selected profile and confirm the usable volume with the print operator |

Keep 4 mm margin on the bed edge.

## Material

| | PLA | PETG | ASA |
|---|---|---|---|
| Shrinkage uncompensated | 0.2-0.5 % | 0.15-0.45 % | 0.5-0.9 % |
| E in plane | 3000 MPa | 2000 MPa | 2000 MPa |
| Long-term stress | 15 MPa | 12 MPa | 12 MPa |
| Softening | 55 °C | 70 °C | 90 °C |

Across layers: 40-60 % strength. Stiffness model: shell at full E, core at E × infill².

## Geometry accuracy

XY ±0.15, Z ±0.10, vertical holes 0.05-0.25 small, horizontal holes > 6 mm teardrop or flat top, position ±0.10 + shrink × distance, elephant foot 0.1-0.3 (chamfer 0.4-0.6 on bed edges), min wall 0.8-0.9, structural wall 3-4 perimeters.

## Fits (AREM starting values)

| Feature | CAD value |
|---|---|
| Heat-set insert M3 (ruthex RX-M3×5.7) | hole Ø4.0, depth 6.5-6.7, wall ≥ 2 |
| Heat-set insert M2 | hole Ø3.2 |
| Heat-set insert 1/4"-20 | hole per maker (8.0 in Onebox), depth 13 |
| Clearance M2 / M3 / M4 | 2.4 / 3.4 / 4.5-4.8 (+0.4-0.8 for float) |
| Counterbore M3 / M4 head | Ø6.2 / Ø8.4-9.0 |
| Dowel pin Ø3 h6 | plate hole Ø3.1 then ream 3.0 H7; pod hole Ø2.9 press |
| Sliding fit printed/printed | 0.3-0.4 total, 0.20-0.25 per flank |
| Drop-in pocket for bought part | 0.5/side if screwed, 0.2/side if the pocket locates |
| Ball bearing seat | bore = OD + 0.05-0.10 (for example, 37.08 mm for a 37 mm bearing) |
| Printed shaft in bearing bore | bore - 0.10-0.15 (for example, 24.90 mm in a 25 mm bore) |
| Moving parts passing | ≥ 1.0 |

## Orientation

Functional surfaces on the bed or vertical, load in the layer plane, no support, then time. Pin and screw holes vertical in the print where accuracy matters. Prismatic parts print with the profile on the bed.

## Coupon

Every project: one 15-minute coupon with the critical bore, pin hole, insert hole, slot and groove at the real clearances.

**Fit coupons for bought parts (since 4 Dec 2026):** for every new pocket around a bought part (phone, camera module, hub, display, ESP, battery) cut a coupon from the real part geometry: the pocket walls, one locating feature, one screw boss, 1.2-2 mm floor. 10-20 min each, all on one plate, printed and test-fitted with the real part before the full parts. Record the result (fits / tight / loose + caliper number) in the design log; adjust the clearance in the source, not in the slicer.

## Printability traps found by fdm_check (v9)
- floating island in print orientation (phone holder top block 6 mm in the air) → connect to the body or reorient
- a bridge longer than 10 mm (72 mm phone lip) → remove or support by design
- flange that needs support (hub tray) → end blocks instead
- part modelled face-down (LCD head) → choose the orientation before the details


## Snap fits and print-in-place (PETG)
- Cantilever hook, rectangular section: y = 2/3 * eps * L^2 / t; eps_allow PETG 2.5 % (1.5 % for 10+ cycles), PLA 1.5 %, ASA 2 %. L >= 6 t, root fillet >= 0.5 t, arm in the XY plane.
- PCB on pegs: peg = hole - 0.15 mm, chamfered tip, plus one hook over the board edge (board thickness + 0.1 mm gap); no screws for camera modules.
- Print-in-place hinge: pin-to-bore clearance 0.4 mm radial, 0.5 mm axial, only where play is allowed (lids, doors); never for optics or stereo.
- Living hinges only in PP/TPU, never PETG/PLA.
