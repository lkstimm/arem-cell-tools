# Correction log

Every entry is a mistake Lukas caught (or a check caught after a claim), the rule that follows, and where it happened. Add new entries at the top of the matching section with date and project. Never delete entries.

## Printability

- **Claimed "support-free" without a mesh check.** EG-70 gripper v0.2: the jaw had 414 mm² of support under each finger after being described as support-free; body 3,766 mm², adapter 691 mm². Rule: run `fdm_check.py` on the print-oriented STL before any claim; report mm² per part. (gripper, Nov 2026)
- **Bridge longer than the own 10 mm rule.** Guide groove roof was a 12.6 mm bridge. Rule: > 10 mm bridge or > 2 mm flat ledge = support unless proven (coupon). (gripper v0.5)
- **Part too big for the real bed.** Roof-rail trolley and T-holders did not fit the A1 mini (180 × 180); wheelbase 200 → 150, holders 415 → 110 g. Rule: state the bed per part; default check A1 mini, 256 class and 400 cube. (roof rail, 25 Nov 2026)
- **Elephant foot pinches fits on the bed face.** Rule: 0.4-0.6 mm chamfer on bed edges of any fit or groove mouth. (gripper v0.5)
- **Pocket/ledge printed upside down needed support.** OAK tray pocket printed face-down: 1,423 mm². Fixed by removing the pocket (plate sits flat, clamps). Rule: choose orientation per feature; a pocket on the bed face makes an overhanging ledge. (Onebox v7)
- **Closed cable slot roof.** Hub tray cable notch had a 13 mm roof: 236 mm² support. Rule: open slots toward the mating part instead of roofing them. (Onebox v7)
- **Carbon fibre filament is unnecessary** at these loads (jaw stress 3.5-8 MPa). Rule: plain PETG default, ASA near heat, calculate before upgrading. (gripper)
- **Stiffness with infill, not solid.** Jaw tip deflection 0.24 mm solid vs 0.56 mm at 3 walls/20 %. Rule: report deflection for 2-3 wall/infill settings. (gripper)

- **Printer not asked; A1 mini is the main printer.** The v7 plate (250 × 190) does not fit Lukas's A1 mini (180). Rule: ask for the printer/build volume at the start of every design; default A1 mini; split larger parts into segments joined puzzle/dovetail-style with 2 pins + 1 screw per joint, and include the joints in stiffness and tolerance checks. (Onebox v7, 2 Dec 2026)

## Assembly, fasteners, access

- **Screw heads blocked the mating plate.** Servo-clamp screw heads blocked the top plate during assembly. Rule: model heads and washers as solids; countersink or sink where a part sits on top. (gripper v0.6, 24 Nov 2026)
- **Screw too long, bottomed on the wrong part.** M3×35 ended 0.7 mm below the horn, on the servo cover. Rule: check screw tip position against every part in the stack. (gripper v0.6.1)
- **Deck screws half under rail ends, standing proud.** Rule: access + clash check with all later-mounted parts. (gripper v0.6.1)
- **Bearing pushed out by the press fit; no axial retention.** Rule: every part needs a defined position in all 6 DOF; check assembly forces direction. (gripper v0.6.1)
- **Too many screws.** Lukas called the count "völlig übertrieben" and asked for 10-20 % of it, superglue where possible. Rule: count fasteners per version and justify each. (gripper, 21 Nov 2026)
- **Long body walls bend without connection to the top plate.** One extra screw per long side fixed it. Rule: tie long thin walls; check free spans. (gripper, 24 Nov 2026)
- **Fixing from below past the arm.** On the ECO65 the plate can only be screwed from below if the screws sit outside the wrist with room for the hex key. Rule: `access_check.py` per assembly step, with the real tool envelope. (Onebox v7)
- **Handle and tripod mount covered by the battery.** Rule: list every interface that must stay usable and check each against every module ("are you really this stupid" moment). (Onebox v4)
- **Holders cannot pass rounded rail corners; rounds kill usable rail length.** Rule: model the motion/insertion path of movable parts; prefer square nodes. Later: rails replaced by pin grid. (Onebox v5/v6)
- **Clamp/rail mounts lose calibration on every re-clamp.** Rule: 2 dowel pins + 1 screw from the insertion side; ream pin holes; inserts only where used. (Onebox v7, Lukas's sketch)

## Mechanisms

- **Printed linear guides: jaws fell to the side.** Play ±0.15 mm amplified at a 100 mm lever. Rule: printed slides only where accuracy does not matter; use pivots (round hole on a screw is the most accurate FDM feature) or steel rails. (gripper, 26 Nov 2026)
- **Grip force from current needs low friction.** Rule: estimate friction band and state the resulting force uncertainty. (gripper)

## Cables and connectors

- **Cables routed through components.** Onebox v7 renders showed USB tubes and FFCs passing through plates and pods; only solids had been clash-checked. Rule: every cable is geometry and goes into `clash_check.py`; plug bodies included. (Onebox v7, 2 Dec 2026)
- **Plug bent 90° a few mm after the receptacle.** Physically impossible with a straight cable. Rule: straight plug envelope + straight exit length before the first bend (`cables-connectors.md`); 90° only with a 90° plug/adapter that is a BOM line. (Onebox v7, 2 Dec 2026)
- **Mojave USB-C needs the full plug body.** USB on the right end; 10 × 16 mm clearance for the overmold. Rule: model the real plug, not the receptacle. (Onebox v5)
- **Wiring interference overlooked** in gripper designs. Rule: route wires as geometry with fixing points. (gripper)

## Bought parts and interfaces

- **ECO65 tool flange assumed as ISO 9409-1-50-4-M6.** Wrong: RealMan quick-start gives 6 × M4 on a 49 mm pitch circle (used correctly in the gripper). Rule: look up `bought-parts.md` and earlier project files before assuming a standard. (Onebox v7, 2 Dec 2026)
- **Dimensions from memory** (servo, camera boards, motors). Rule: source every dimension; mark guesses HOLD; make dependent features adjustable; ask for 2-3 caliper numbers. (gripper, OakRover, Onebox)
- **Heat: OAK 4 FFC draws 15-30 W** next to PETG (softens ~70 °C). Rule: air gap, heatsink/fan facing out, ASA nearby. (gripper v0.12)
- **Tool port power.** ECO65 tool port 1 A typical / 1.5 A max; overload burns the board. Rule: check every supply limit in the design. (gripper)
- **Ground reference.** Pi Zero UART died from a ground mismatch between two supplies during rewiring. Rule: one ground, connect ground first, never hot-plug mixed supplies. (gripper bring-up)
- **VB99 D-Tap is 14.54 V, 10 A.** Not a flight battery; above TB6612's 15 V margin. Rule: check voltage/current of every consumer. (OakRover, Onebox drone calc)

## Layout and ergonomics

- **Battery must face forward, horizontal, hand reaches the handle from behind.** Rule: model the hand/grip envelope and check finger clearance. (Onebox v4)
- **Handle 70 mm behind CoM** after going modular. Rule: compute CoM every version and report handle offset/moment. (Onebox v6)
- **Sensor FOV.** Rule: model camera/Mojave frusta (Mojave lens 70 × 53°, LED 95 × 58°) and check against rig parts and props. (Onebox v5)

- **iPhone cradle only rests in a slot - it can fall out.** Gravity-only retention, open ends, 9 mm front lip. Rule: every held part is retained in all directions under the dynamic factor (spring clamp, latch, screw), checked in `/eng-review`. (Onebox v7, 2 Dec 2026)
- **iPhone cameras looked into the heatsink and the other cameras.** Rule: every camera, including the phone's, gets a FOV frustum in the clash check; raise or move the module until the view is free. Form follows function, even when it looks less tidy. (Onebox v7, 2 Dec 2026)
- **The flywheel did not run.** Lessons existed in chats but were not turned into checks, so they came back. Rule: every correction ends as a lessons entry and, if checkable, a script check in the same session. (2 Dec 2026)

## Strength and stiffness

- **No stiffness numbers for the v7 plate** (10 mm PETG with 350 holes) or for the pods. Rule: rough strength/stiffness pass on every load path each version (`stiffness.py`, dynamic factor), FEA only near limits. (Onebox v7, 2 Dec 2026)

## Process and communication

- **Deliver every design as an artifact** with versioned baselines (PDM); never overwrite (roof rail v01 kept beside v02). (standing rule, 29 Nov 2026)
- **Bought parts marked with source link, price date, status.** (2 Dec 2026)
- **Label assumptions vs measured vs sourced**; hold yourself to bench-measurable predictions. (gripper)
- **Look at your own renders.** Several issues (cables through parts, floating parts) were visible in images that were sent without inspection. (Onebox v7)
- **Prefer Amazon sourcing**, live price/stock via Chrome, never remembered prices. (standing)
- **Physics before promises:** for drones/robots compute weight, thrust, power, flight time with stated assumptions before building. (Onebox drone, 2 Dec 2026)

## 2026-12-02 Artefakt inkrementell aktualisieren (Lukas)
- Nach JEDEM sichtbaren Zwischenschritt (Build, Bauteil geaendert, Check-Lauf, Fix) sofort ins PDM-Artefakt publizieren, Version-Label z. B. "v8.3 Rohstand: Trigger neu, Checks laufen".
- Nicht erst am Ende einer Kette von Fixes veroeffentlichen. Checks laufen danach, ihr Ergebnis wird als naechstes Inkrement nachgereicht.
- Im Chat nach jedem Publish eine Zeile: was ist neu, was laeuft noch.


## 2026-12-02 Onebox v8 (Flywheel-Lauf)
| Korrektur von Lukas / Befund | Regel | Check |
|---|---|---|
| Design gebaut, aber Artefakt nicht gezeigt ("wo ist mein Design-Artefakt") | Nach jedem Build sofort publizieren, danach Checks | SKILL Hard rule "Incremental publishing" |
| "Update the artefact more often" | Jede Fix-Runde = neue Artefakt-Version mit Label | artifact-pdm.md |
| Platzhalter-Zylinder statt echtem Ouster | Hersteller-CAD zuerst (data.ouster.io), Masse/Lochbild aus Zeichnung | bought-parts.md Pflichtfeld cad_source |
| Lidar-Sicht nur als Pyramide gepruft | Hersteller-FOV-Volumen nutzen | scripts/lidar_fov_check.py |
| Bestehenden Greifer nicht genutzt ("use a gripper design we had already") | Eigene Projekte zuerst nach Baugruppen durchsuchen | SKILL Start: Reuse first |
| Kabel durch Kamera-Wiege nach dem Kippen | Kabelpunkte an bewegten Teilen mitdrehen | clash_check |
| Teile ohne flache Druckflaeche (Wiege, Klemme liegend) | Druckausrichtung zuerst, Geometrie darauf auslegen | fdm_check |
| AprilTags in Flaechen, die beim Druck nach unten zeigen | Tag nur auf Flaechen oben/seitlich in Druckausrichtung | scripts/tags.py (pfn) |
| Puzzle-Fugen sind Gelenke | Jede Fuge mit verschraubtem Pod ueberbruecken; Steifigkeit mit/ohne | stiffness Lastfall je Fuge |
| Ouster abgesenkt -> Telefon/LCD im Lidar-Bild | Konsequenz sofort als Entscheidung vorlegen (maskieren / hoeher / Teile nach innen) | lidar_fov_check |
| Frontkameras 30 Grad sehen 23-43 % Greifer | Pitch je Kamera als Entscheidung, nicht pauschal | fov_check |
| Entscheidungen/Befunde nicht dokumentiert | Design-Log-Doc neben dem PDM, waehrend der Arbeit | references/design-log.md |
| osascript-Timeout bei sleep > 30 s; grep ohne Treffer bricht osascript ab | sleep <= 28 s, Befehle mit "; true" beenden | toolchain.md |
| Modulname inspect.py kollidiert mit Python | keine Skripte nach Stdlib-Modulen benennen | toolchain.md |
| Viewer zeigte Mojave im Greifer (Alternativen uebereinander) | Jede Konfiguration als eigene Ansicht/Baseline-Eintrag; Alternativen nie gleichzeitig rendern; clash-allow fuer Alternativen nur im Check, nie im Bild | glb_configs.sh-Muster in artifact-pdm.md |
| Montagematerial nicht im 3D-Modell ("no screws for adjustment?") | Jede Schraube, Einschmelzmutter, Stift, Druckstueck, Justierschraube wird als Geometrie mitmodelliert (HWS_/HWI_/HWP_) und gerendert; Helper (top_screw/under_screw/pin_holes) erfassen sie automatisch | Render zeigt Hardware; BOM-Zahlen aus der Geometrie |

- 2026-12-04 (harness 0.3.0): text-to-cad adopted as CAD runtime. `cad model dfm` on a whole assembly treats it as print-in-place and flags bought parts and contact between parts: run DFM per printed part in print orientation. A declared joint range is a claim; `cad model ranges` measures it (pilot: declared −60°, real stop −21°).

## 2026-12-04 Onebox v9 (v8 print failures)
| Correction / finding | Rule | Check |
|---|---|---|
| iPhone 14 Pro did not fit the v8 clamp: back lip ran over the camera plateau (2.19 mm from the edge, 1.85 mm proud), modelled bump was undersized, 0.2 mm clearance | Phones and other consumer devices only from the maker's dimensional drawing (Apple Accessory Design: developer.apple.com/.../dimensional-drawings/<model>.pdf), every protrusion modelled at drawing size; clearance from the fits table, never below 0.5 mm/side for a printed pocket | `cad model interference --sweep` along the real insertion path; plant the old fault once to prove the check |
| Camera mounts fit a generic 25 x 24 board, not the Luxonis OAK-FFC V2 modules; "demo modules" cut from the vendor STEP were M12/M8 panel connectors | Never invent a bought-part outline. Split the vendor STEP and look at each part before using or discarding it. No vendor CAD -> HOLD, with all three ways out (measure, ask the maker, read labels) | design log HOLD table; no print release with an `assumed` bought-part interface |
| Alternatives loaded into one model produced false clashes; one "inherited defect" was a porting mistake (flange replaces the spine in the arm config) | Port the old allow.json configuration rules first and build one model per configuration | bridge per configuration |
| Full-detail vendor board (600k faces) blew the bridge to 9 GB | Heavy vendor CAD stays mesh-checked (clash_check) or gets an envelope; keep it out of exact B-rep checks | toolchain |


## 2026-12-04 Onebox v9.2 (cable review, Bambu export, "HW is unforgiving")
| Correction / finding | Rule | Check |
|---|---|---|
| "Did you account for cable clearance?" - only openings existed: 9 mm USB-C slot for a 12 mm overmold, display Dupont wires could not reach the closed ESP bay, hub ports would face the tray wall, hub captive cable ~195 mm route vs ~150 mm cable, FFC routes up to 207 mm vs 152 mm stock | Openings are not a cable check. Every cable in cables.json with plug body, pull space, route, length vs stock, per mechanism state | `scripts/cable_plan.py` (planted fault: ESP slot, 384 mm³) |
| Cable check was run as an ad-hoc script after the parts were "done" | Cable plan is part of the architecture (G1) and re-checked every version, inside the harness | SKILL step 5, eng-review G2 |
| OAK 4 FFC connector positions were guessed from a board picture although bought-parts.md had them (BK3498 PcbDoc) | Read bought-parts.md at the start of every session, also after a context break | SKILL "Before the first design step" |
| Bambu files were handed out together with the news that two parts must be held | No print package before G2; drafts carry DRAFT_NOT_RELEASED_ in the name; partial release explicit | `scripts/bambu_3mf.py` refuses without G2 + released list |
| v8 prints failed (phone did not fit, camera mounts for the wrong board, hub pod for a guessed hub, LCD head printed with leftover support, puzzle plate seams hinged) | Hardware is unforgiving: fit before form, fit coupons for every new bought-part pocket, test-fit with the real part before the full print | fits-and-fdm.md "Fit coupons"; eng-review G2 |
| Puzzle seams of the split plate acted as hinges in the real print | Avoid seams in a structural plate: one-piece on a bigger printer, or lap joints with 2 pins + 2 screws per seam and a stiffness case per seam; prove with a coupon | stiffness.py seam case |
| Hub tray and LCD head were designed around guessed or partial dimensions (hub 136 × 25 × 11 vs 168 × 32.3) | A guessed bought-part outline never reaches G2: HOLD with measure / research / email draft | bought-parts.md status column |

## 2026-12-04 Onebox v9.3 re-run ("act like a trained engineer")
| Correction / finding | Rule | Check |
|---|---|---|
| Lukas had to point at: pins of the Mojave pod standing outside the plate (half in air), V-mount never reverse-engineered, a "weird" OAK spider | Review the model in text and visually in a loop, with cross sections at every interface, before showing it | `section_views.py`, `fastener_check.py` (pin held by < 2 parts) |
| Two printed plate sets exist; v9.2 had silently replaced them with a notched one-piece plate | Log every print; frozen parts are constraints; no new holes/notches without the project owner’s decision | `as_built.py` log/freeze/compat (planted fault: v9.2 plate) |
| Screws in the BOM but not in the model (cam pod clamp, spring plunger, pod-to-plate screws and pins, cradle inserts, phone mount inserts); hub screws ending in an empty plate hole | Every fastener is a modelled pair (screw + insert/nut/thread + holes); BOM is generated from the hardware geometry | `fastener_check.py` "no thread" |
| Checks were run on the decimated viewer meshes: invented "pins through solid plate", missed the OAK pod as a volume, showed a twisted spider | Checks only on full-precision cad exports; decimated GLB only for the viewer | checks.md |
| Fits and clearances were picked ad hoc | Designate every fit by the standard (Tabellenbuch: ISO 273, DIN 974, ISO 286, ISO 2768, ISO 4762) and translate to FDM | standards-tabellenbuch.md |
| Hole edge distances never checked (Randabstand / Lochleibung) | FDM: ≥ 2.5 d centre-to-edge in load direction, ≥ 3 perimeters wall, ≥ 2 mm around inserts; bearing p = F/(d t) vs material allowable | `fastener_check.py` warnings + section confirmation |
| Pitch screws of neighbouring camera pods cannot be reached even with a 22 mm L-key (pods 17 mm apart) | Every adjustment is reachable in the assembled state (access check with the real key, incl. short L-key) | `access_check.py` with tool_len 22 |
| OAK FFC connectors: guessed the board needed turning; v8 cables8.json already had J7/J10/J11 on the front edge | Read the previous version's cable plan and bought-parts data before routing | SKILL start |

## 2026-12-04 Onebox v9.4 fix round (harness 0.5.1)
| Correction / finding | Rule | Check |
|---|---|---|
| Two OAK pod pins sat on solid printed plate (no hole); the ring test counted the solid as "held" | A pin's axis must run through a hole in every part it sits in | `fastener_check.py` pin-in-solid test (0.5.1) |
| LCD head pivot hole had no bolt in the model; no check noticed | Every hole that crosses two parts needs its fastener; review the sections for empty holes until a script does it | `section_views.py` review; hole-without-fastener script = next harness step |
| Cradle ear insert broke out 1 mm (edge distance) | Check insert wall ≥ 2 mm in the section of every new insert | `fastener_check.py` wall warning + section |
| Plate rim holes were not clear through the printed rim; found by probing the as-printed mesh | Probe frozen parts along every new fastener axis before using a hole | `as_built.py compat` + probe |
| Nyloc nut needs the bolt to stick out | Bolt length = grip + nut height + 1-2 threads; take the next ISO 4762 length | standards-tabellenbuch.md §4 |
| Hex standoffs are thread providers, washers are not screws | Name nuts HWN_, washers HWW_; standoffs HWP_ ≥ 4.5 wide count as thread | fastener_check |

## 2026-12-04 Decimated meshes in pictures (systemic, Lukas: "WTF systemic issue")
| Correction / finding | Rule | Check |
|---|---|---|
| The assembly manual showed crumpled, twisted pods and cradles: the renderer decimated every mesh to 4,000 faces, one hour after the rule "checks only on full precision" was written - the rule covered checks, not pictures | Own parts and hardware are never decimated, in checks, explorer GLB, manual or any render. Only vendor meshes > 40k faces may be reduced, for the picture only. Pictures come from the full-precision cad export (STEP tessellated at 0.01 mm / 0.1 rad) | make_glb.py and assembly_pdf.py enforce it in code; a rule that only lives in text gets bypassed |
| A rule written in the harness was not applied to a new script written later in the same session | Every new script inherits the harness defaults (no decimation, magenta HW, part numbers); review new scripts against lessons.md before first use | review step |


## 2026-12-04 No holistic DFA challenge (Lukas: "Why aren't you thinking holistically? ... push back, DFA, print in place")
| Correction / finding | Rule | Check |
|---|---|---|
| Camera modules held by ISO 7049 ST2.2 sheet-metal screws, copied from the old BOM without asking why | Never sheet-metal screws in printed plastic; PCB modules sit on printed pegs through their holes + a snap hook, or bolt + nut | dfa_pass.py FAIL rule |
| Heat-set inserts used where the back side is reachable (pivots, clamps, plate tabs, hub tray) and pressed into already printed plates | Nut before insert; never modify frozen parts | dfa_pass.py FAIL rules (back_side_reachable, into_frozen) |
| 5 camera pods with pivot, clamp, detent plunger and 4 inserts each, for a pitch that is set once; 256 parts+fasteners, DFA index 0.11 | Challenge the requirement: adjusted once = fixed print; stereo pairs on one rigid bar; count parts and assembly time every version | dfa-review skill at G1 and G2 |
| Fixed the parts Lukas pointed at, one by one, instead of re-thinking the assembly | After any correction, run the DFA pass on the whole assembly before the next fix round | engineering-harness loop step 2 |


## 2026-12-04 Documents lagged behind the model (Lukas: "Assembly instructions, parts list, assemblies must always update as well")
| Correction / finding | Rule | Check |
|---|---|---|
| v9.4 parts list and manual described only the changed parts: 235 of 256 meshes on no parts-list line, 196 in no assembly step, 11 printed parts without STEP; hardware lines had no mesh link and could not be counted | Parts list is generated from the model, never hand-written; the manual covers every part of the baseline; every printed part has a STEP of its current revision | bom_from_model.py, assembly_pdf.py manifest, sync_check.py (G2) |
| Part registry was wrong where nobody measured: 24 of 28 'standoffs' were 3x8 pins, 2 were 2x6 pins, one screw M3x8 not M3x10 | Hardware sizes come from the measured geometry (fastener_check d/L, total length minus head height per standard) | bom_from_model.py length check |
| Threaded rods (BUY_rod) were outside the fastener check: 4 M3 rods without nuts passed 'every fastener has a pair' | Rods, studs and threaded inserts are fasteners whatever their prefix | finding F-SYNC-2, fastener_check scope |
| A mesh-boolean part (Mojave pod Rev B) had no STEP | Every printed part revision is rebuilt in B-rep (source STEP + features), volume compared with the mesh | sync_check step rule |
| Manual pages for small parts under a big plate showed nothing | focus crop + new parts drawn on top; look at every page | assembly_pdf.py focus=, visual review |


## 2026-12-04 Parts not held (Lukas: "Look at the LCD. Is it secured in place? Is every part fully defined?")
| Correction / finding | Rule | Check |
|---|---|---|
| v9.4 LCD sat in a pocket open to the front, nothing held it; ESP free in +-y; Mojave sensor hung under its pod without any fastener - all passed clash, fastener and sweep checks | Every part must be held in all directions; checks that only look for overlaps cannot see a missing retention | retention_check.py (26 directions, rays, embree) at G1 and G2 |
| Display mounted from the visible side | Mount from the back against a printed lip (lip printed first, face on the bed), then a holder, then the board, then the lid with bolt + nut | LCD head Rev C pattern |
| Print-in-place joints | 0.4 mm radial / axial gap, teardrop bores, sweep the whole range for the gap, support only under the moving part and removable; quantify the play (angle) and lock with one clamp | PIP pod OBX-P-012/013 |
| Claude tried to write G2 = pass for its own test-print release; blocked | G2 / release only by the project owner or an independent reviewer; Claude exports drafts and asks | bambu_3mf.py gate |
| Bambu Studio not installed on the Mac, GitHub downloads blocked in the cloud | Slicing needs Bambu Studio CLI on the Mac; confirm availability with the operator | toolchain |


## 2026-12-05 Real vendor CAD instead of placeholders (Lukas: "bring in the real Ouster model")
| Correction / finding | Rule | Check |
|---|---|---|
| Ouster was a d87 cylinder since v8; the real CAD (700-105332-04 BR) showed the pin hole/slot at +-x, the plate pins were at +-y (ICD angle read wrong) | Interfaces of bought parts come from the vendor STEP, placed by fitting its holes onto our fasteners, never from a summary table alone | assemble: hole positions measured on the vendor mesh |
| v8 Ouster screws M3x12 hung 3 mm below the counterbore and would bottom out in the 4 mm thread before clamping | Every screw: head seated on its face AND tip short of the thread bottom (grip + engagement <= thread depth - 0.5) | retention_check play on the screwed cluster; drawing thread depth |
| Lidar plate (142 x 112) sits in the official Ouster FOV volume: ~20 % of beams hit the rig | Every lidar/camera gets a field-of-view check with the vendor FOV volume / rays | scripts/sensor_fov_check.py |
| Vendor STEP body invalid (2 shells, open seams) -> mesh not watertight -> excluded from the exact clash check | Repair vendor bodies for checks (pymeshfix + convex hull of trimmed features, manifold union), compare volume with the STEP | ouster95.closed_mesh pattern |
| v9.4 camera pods: two pins at the front, one screw 25-30 mm behind; a push on the camera top levers the pod about the rear screw and pulls the pins out (Lukas: "scheiss Idee"). Same flaw found by the new check on the OAK+lidar tower (held only by pins) and the phone mount (holes without hardware) | Pins locate, screws hold: a screw behind every tipping edge, a screw between the pins, keep the remote one | joint_check.py (8 load directions, tipping edge vs screws) mandatory at G1 and G2 |
| v9.5 MJ Rev A: printed 1/4" stud and a fixed d4.35 anti-twist pin on the same connector - the Mojave cannot be screwed on, the pin blocks the turn. Also the connector screws sat under the sensor footprint. All checks passed (end state only) | Every thread needs a part that may turn; walk the joining motion; tools for later fasteners outside the device footprint | SKILL rule, eng-review G1/G2 checklist |
| bambu_3mf packer rotate fallback placed parts on occupied areas (256 bed: hub tray over pods); only the slicer noticed (moved parts to a 2nd plate) | Pack with an overlap check; after slicing, verify one G-code per plate | bambu_3mf.py bottom-left fill + overlap check; slice check per plate |

- **10 Dec 2026, Mini-Parallelgreifer v0.1/v0.2 (Lukas: "so dämliche Form-an-Form geklatschte Designs ... ohne Phasen, Rundungen"):** the body was boxes unioned at right angles; a 2D-only rounding (shapely buffer in plan) still left every top/bottom edge and every junction sharp (form_check FAIL on v0.2 although it looked rounder from above). Fix: 3D SDF rounding of the outer form + exact functional re-cuts (form_round.py), load-path truss into one bulkhead on a thicker neck, 45 deg/fillet transitions, brand + part id embossed. Gate: form_check before any print bed. Also: rounding adds material - re-run clash/sweep (it did not collide here, but it can) and keep tool/key spaces as exact cuts.


## 2026-12-11 Mini gripper OBX-G-100 overnight run (Lukas: "Skillify das alles ... Ultra gut")
| Correction / finding | Rule | Check |
|---|---|---|
| Flange used only 4 of 6 M4 holes, body solid around them ("Die Bohrungen sollen in Benutzung sein ... braucht nicht so unendlich viel Material") | Use every hole of an interface; each screw gets an insertion bore + straight hex-key channel through the body; relieve the body (I-beam truss, hollow neck, flange pockets) | check4 pattern: insertion path + Ø3.2 key line per screw vs bare body |
| Pin cap on the geared crank sat on the tooth sector, 3/4 in the air | Caps/heads need full seating; sink a pocket into a gear hub instead of adding a ring | section through every pin head |
| Red-circle markup misread, a round built in the wrong direction ("Ne…") | Unclear markup: ask in one line before building | - |
| Taubin smoothing after SDF rounding made the body non-manifold (volume 0) | No mesh smoothing after form_round; finer pitch or smoothing in the distance field | watertight + volume in check |
| OCC text compound not watertight, booleans failed | Emboss/deboss text via manifold CrossSection (TextPath, EvenOdd) | watertight |
| Flange screws checked for key room only, head could not get in | Check the screw insertion path (head Ø + 0.4) as well as the tool line | check4 |
| bambu_plate.py mapped objects by order: body got no supports, wrong names/layer heights | Map 3MF objects by source file name (value="NN.stl"); verify per object after slice | bambu_plate.py _src_index |
| Tree supports -> "gcode path conflict"; STL > 25 MB could not be staged | normal(auto) supports; simplify meshes to < 25 MB | slice warnings |
| Gripper fixed to the arm through its own body (6 M4 with key channels): removal meant taking the gripper apart | Robot interface as quick change: adapter stays on the arm, gripper slides on a keyed spigot with 4 radial screws | check5 pattern: radial key lines vs full gripper at 0/-40 deg |
| Collision check passed a 0.0 mm cap/servo contact and could not see binding gears; tolerance chain needed for backlash | Final QA gate: clearance matrix with declared contacts + fits + chains + retention before every plate | final_qa.py |
| "backlash 0.25" parameter was per gear: real total 0.52 mm, jaw 2 play +-0.59 mm; reduced to 0.39 total via 0.18/gear, servo crush ribs, A2 bore 6.15 | Measure nominal of a chain on the model, never from a parameter name | final_qa chains, gear rotate-to-contact |
| Body pin bores lay horizontal in print orientation (would print 0.1-0.2 small at the top); found only in the picture | Name print orientation per bore; horizontal bores get flat-top teardrops | fits table + section image |
| Bambu 'gcode path conflict' between body and adapter: body supports grew into the neighbour; whole body stood on 12 mm of support | Render the G-code (supports red) after every slice and look; restrict supports / space parts | gcode_preview.py |
| One-plate layout failed with the shelf packer at 5 mm gap | Packer on an edge grid with 4 placement rules; gap 4 before splitting plates | bambu_plate.py relayout |
| 2026-12-11 printed v0.5 gripper (Lukas): pins far too tight in links/jaws | Printed fits: nominal clearance is not enough. Vertical holes print ~0.15-0.25 small, vertical pins ~+0.1 (seam, elephant foot). The fits table must use the AS-PRINTED band per orientation, and a fit coupon is printed before the first part with new fits | final_qa fits with print offset per orientation |
| Printed d6 pins standing vertical broke easily (layers across the shear plane; my 1.2 MPa estimate ignored assembly loads, press caps, hammering) | Load-bearing pins never printed vertical: bought steel dowels (ISO 8734/2338) or printed lying down with a D-flat; check assembly loads, not only operating loads | DFA / joint_check |
| Horn screw holes designed for M2 (d2.7) although the STS3215 horn is M3 (Lukas: "du weisst doch dass der Flansch M3 ist") | Thread sizes of bought interfaces come from the datasheet/STEP with source, never from a comment "M2/M2.5" | fastener_check against bought-part interface table |
| Servo held only by 0.05 crush ribs + cap at one end: fell out, not defined; retention_check passed because a declared interference counted as blocking | Bought actuators are fixed by their own mounting features (screws into their threads/ears), never by friction; retention_check must treat declared interference as NOT holding | retention without crush/press contacts |
| Body printed with spaghetti: support_on_build_plate_only (used to clear a slice conflict) dropped all internal supports; my G-code check looked at where support WAS, not where it was MISSING | Never fix a slicer conflict by cutting supports; G-code check must flag unsupported overhangs (layer area not resting on the layer below) | gcode_preview overhang map |
| Positive: keyed spigot quick-change flange fit 0.2/side "unheimlich toll"; overall finish/form pass "toll" | keep: spigot 0.2 radial clearance + key + face contact; SDF form pass | - |
| 2026-12-11 v0.5 assembled (photos/videos): Lukas had to drill out pin/horn holes; the press cap on pin A2 cracked; filament ran out mid-print (top in black) | Printed press caps (-0.24 interference + vertical shrink) split: use bought retention (shoulder screws ISO 7379 / retaining rings) for joints; check filament on the spool >= plate grams + 15 % before go | pre-print checklist: spool weight |
| 2026-12-11 v0.6: overhang map first gave false hot spots: Bambu writes round walls as G2/G3 arcs, objects with other layer grids get no ; Z_HEIGHT, support top z-gap | Parse arcs, z from extrusion moves, base = filled outline of the 0.65 mm below; validate every new check against a known-bad print (v0.5 spaghetti found, v0.6 clean) | gcode_preview.py |
| 2026-12-11 v0.6: QA FAIL list was modelling noise (solid inserts without bore, undeclared flush faces, static servo STEP horn vs rotating screws) | Model inserts as tubes; declare flush faces; say model limits in the contact reason | final_qa contacts |
