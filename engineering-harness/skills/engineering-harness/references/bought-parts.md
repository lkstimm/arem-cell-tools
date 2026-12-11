# Bought parts already characterised

Status: `measured` (caliper), `datasheet`, `cad` (vendor model), `icd`, `assumed` (HOLD). Add every new part here with its source. The live stock status lives in the inventory artifact, not here.

| Part | Key dimensions | Status / source | Notes |
|---|---|---|---|
| SmallRig VB99 SE V-mount battery | 112 × 72 × 54 mm, 595 g; USB-C PD 65 W out, D-Tap 14.54 V 10 A | datasheet (SmallRig) | port side on the +x end assumed (HOLD) |
| SmallRig 2987 Mini V-mount plate | 72 × 59.8 × 19.6 mm, 63 g, 2 × 1/4"-20 countersunk | datasheet | hole positions unknown (HOLD): use a cross slot |
| Luxonis OAK 4 FFC (BK3498) | board 70.1 × 52.7; J7 (-11.9, 30.8) bottom, J10 (-0.2, 30.8) top, J11 (12.7, 30.8) bottom, J8 (21.8, 6.6) bottom, J9 (-21.7, 6.6) bottom, J4 USB-C (19.3, -23) top, opening right edge (mm from board centre, board long axis = y) | cad: luxonis/oak-hardware BK3498_R1D0 PcbDoc | 15-30 W; devkit heatsink footprint HOLD; plate 84 × 62 × 2 |
| Luxonis OAK-FFC V2 camera modules (mono and colour variants) | board 33.1 × 27 × 1.6; 4 × M2 holes on 27.9 × 21.6; back parts 2.4 high; FFC connector 19.5 × 3.3 × 2.4 on the back at the top edge, ribbon exits up | measured from photos on 5 mm grid (±0.3-0.5), 4 Dec 2026; obtain the matching STEP from the manufacturer before using it as a fit reference | the generic 25 × 24 board (V1 datasheet) is NOT these modules; v8 mounts fit the wrong board |
| Luxonis FFC ribbon (stock) | 26-pin 0.5 mm, same-sided, 152 mm, Molex 15166 151660281 | datasheet (Luxonis docs) | longer Molex 15166 lengths exist |
| PreAct Mojave (ASM-0022 ICD) | 90 × 25 × 25 mm, 80 g; top 2 × M3 × 0.5 depth 3.1 at 45 mm; bottom 1/4"-20 depth 6.35 + Ø4.5 × 10 pin 14 mm toward lens; lens 30.55 from centre; USB-C on end face (long axis vertical); lens 70 × 53°, LED 95 × 58° | PreAct ASM-0022 ICD (obtain the matching revision from the manufacturer) | full USB plug body 10 × 16 clearance; keep cooling openings free |
| VEMONT USB-C hub (10 Gbps, 8 ports) | 168 × 32.3 mm (measured on 5 mm grid, ±0.5); thickness ≈ 12 (HOLD: caliper); all 8 ports (4 × USB-A, USB-A, 2 × USB-C 3.2, PD) on ONE long side; captive USB-C leaves at one end | measured from photos 4 Dec 2026 | the old 136 × 25 × 11 guess made the v8 pod useless; ports must face open space; captive cable length HOLD (measure) |
| ESP32-C3 Super Mini | 18 × 22.5 × 1 mm, USB-C on short edge | datasheet | USB-C plug overmold needs a 14 × 8.5 opening, not the receptacle size |
| Round TFT 1.28" GC9A01 (measured unit) | Ø38.2, 4.6 thick, tab 23.3 wide reaching 26.5 from centre, header 19.4 wide; Dupont housings 14 long | measured from photos 4 Dec 2026 (listing said Ø39.3 × 4.2) | Dupont wires need a path into the ESP bay |
| iPhone 14 Pro | 147.5 × 71.5 × 7.85 mm, 206 g; camera plateau 1.85 proud, 2.19 from the edge; full outline from the drawing | Apple Accessory Design Guidelines dimensional drawing (iPhone 14 Pro dimensional drawing) | Lightning port; v8 clamp lip ran over the plateau with 0.2 mm clearance |
| Feetech STS3215 | 45.4 × 24.8 mm body; horn Ø20, 4 holes on 14 mm PCD; 12 V, stall 2.7 A | cad: SO-ARM100 | |
| RealMan ECO65-B tool flange | 6 × M4 on 49 mm pitch circle | RealMan quick-start (used in EG-70) | tool port 12/24 V, 1 A typ / 1.5 A max; RS485 on pins 1/2 |
| RealMan ECO65-B base | per `github.com/RealManRobot/rm_models` (sparse checkout ECO65) | cad | 7.8 kg incl. controller, 610 mm reach |
| T-Motor F90 2806.5 1300 KV | 46.6 g, 45.1 A peak (60 s), up to 2360 g thrust | datasheet (T-Motor store / resellers) | drone variant |
| Ouster OS0 (rev 7) lidar | Ø87, 58.85 high without cap, 74.2 with thermal cap; 377 g without cap, 447 g with radial cap (rev 06/07 drawings differ slightly); bottom 4 × M3 × 0.5 on 72 mm bolt circle + Ø2 J7 pin hole and Ø2 slot; top 4 × M3 + 4 pin holes + 1 × M6; 14-20 W; VFOV 90° (±45°) | datasheet + drawing 840-103574 (Clearpath docs mirror) | self-occlusion: rig parts within 45° below the optical centre are in the beams; base is the heat path, mount on Ouster's aluminium plate or metal; supply voltage of the rev in hand HOLD; Ouster alu mount plate hole pattern HOLD |
| ruthex M3 × 5.7 insert | hole Ø4.0 | datasheet | |
| Dowel pin Ø3 × 8 h6 | ISO 2338 / 8734 | standard | |

## Standard fasteners preferred

DIN 912 M3 × 6 / 8 / 10 / 12 / 16, M2 × 12, countersunk ISO 10642 where something sits on top, DIN 9021 large washers for clamping edges. Keep to as few lengths as possible.


## Added 2 Dec 2026
| Part | Data | Source / status |
|---|---|---|
| Ouster OS0 rev7 (BR, radial cap) | dia 87, h 58.35 (73.5 with cap), base y=0; 4 x M3x0.5 on 72 BCD at 30/150/240/300 deg; pin hole 2.015 J7 + slot at 90/270 deg; connector boss radial at -Z, 4..14 mm above base; lidar origin 36.18 mm above base; 9-34 V, 14-20 W; 447 g (377 g without cap) | cad: data.ouster.io sensor-cad-rev7-os0.zip (700-105332-04-OS0ExteriorSpec_*.STEP, includes FOV volume); drawing 840-103574 |
| Ouster OSX universal baseplate | 110 x 110 x 22.5 alu, heat sink + tripod thread | cad: accessories-cad-rev7-os0.zip 320-102985-08 |
| Ouster cable overmold 90 deg | 820-104884, 42 mm out, 46 mm down | cad: accessories zip, cable_cad |
| Project gripper | record the flange datum, envelope, mounting pattern and jaw position for the selected pose | project CAD for the selected revision |
| RK09 pot 10k, D-shaft 6, bushing M7 | finger trigger | assumed |
