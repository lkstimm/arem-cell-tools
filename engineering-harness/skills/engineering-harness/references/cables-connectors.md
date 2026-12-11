# Cables and connectors

Cables are parts. Each one is modelled, routed, clash-checked and listed in the BOM with its exact connector type (straight or angled, length).

## How to model a cable

1. **Receptacle side:** the plug inserts along the receptacle axis. Model the plug as a solid box: metal insertion part (inside the receptacle) + overmold/strain relief outside.
2. **Straight exit:** the cable leaves the overmold straight for at least the strain-relief length before the first bend.
3. **Bend:** inner bend radius ≥ the minimum for that cable type. Model as a swept tube with real OD.
4. **Route:** channels, slots or clips with ≥ 1 mm clearance; no cable passes through a solid (`clash_check.py` classes `BUY_cable*`, `BUY_ffc*` and `BUY_plug*` as cable parts and reports every solid they enter).
5. **Angled plugs:** a bend right at the receptacle needs a 90° plug or a 90° adapter. It becomes its own BOM line ("USB-C Winkeladapter 90°, Stecker/Buchse"), its body is modelled from its listing, and the artifact labels it.
6. **Service:** a plug must be pullable: free space along the insertion axis ≥ plug length + 10 mm, and room for fingers (≥ 15 mm around the overmold) unless it is a fixed internal cable.

## Design envelopes (defaults until the real cable is measured)

Status: design assumptions from typical parts; replace with measured values from the inventory entry.

| Connector | Overmold W × T × L (outside the receptacle) | Straight exit | Min inner bend radius |
|---|---|---|---|
| USB-C straight (generic cable) | 12.5 × 6.5 × 25 mm | 10 mm after overmold | 4 × OD (≈ 16-20 mm for 4-5 mm cable) |
| USB-C straight, slim (Mojave case, measured clearance 10 × 16) | 10 × 6.5 × 20 | 10 | 4 × OD |
| USB-C 90° plug | use listing dimensions | n/a | 4 × OD after the plug |
| USB-C 90° adapter (plug/socket) | ≈ 12 × 7 × 20 incl. offset; check listing | n/a | as cable plugged into it |
| USB-A straight | 16 × 8 × 30 | 10 | 4 × OD |
| Lightning straight | 10 × 6 × 20 | 10 | 4 × OD |
| D-Tap plug | 17 × 11 × 30 | 15 | 5 × OD |
| RJ45 with boot | 15 × 14 × 35 | 15 | 4 × OD (Cat6 ≈ 25 mm) |
| DC barrel 5.5/2.1 | Ø10 × 25 | 10 | 4 × OD |
| FFC 0.5 mm, 26 pin (Luxonis) | width 14, thickness 0.3 | ≥ 3 mm straight at ZIF | fold allowed with 1 mm radius; no repeated flexing at the fold; sharp creases only once |
| Dupont 2.54 | 2.6 × 2.6 × 14 per pin + 10 straight | 10 | 5 mm |

Plug engagement depth for USB-C ≈ 6.5 mm inside the receptacle (plan the receptacle face as the reference).

## Cable plan table (required per design)

| id | from (part, connector) | to (part, connector) | type + length to buy | angled? | route (channel/slot ids) | model path length | slack |

Path length + 10 % + 40 mm at each end for plugs, then round up to the next standard length (FFC 50/76/102/152/203 mm; USB 0.25/0.3/0.5/1 m).


## Added 4 Dec 2026 (Onebox v9.2 cable review)
- **Luxonis FFC stock cable: 26-pin, same-sided, 152 mm, Molex 15166 (151660281)**, shipped with the boards; longer Molex 15166 lengths exist. Plan every ribbon against 152 mm incl. a 25 mm loop for pivoting camera cradles; turn the board so its connector edge faces the cameras before buying longer ribbons.
- **OAK 4 FFC connectors** are at known board positions (bought-parts.md, BK3498 PcbDoc): use them, never guess from a picture. Four of five ports are on the bottom side.
- **Ribbon through a narrow gap:** stand it on edge (width vertical) between board edge and lidar legs; lie it flat when crossing over a pod.
- **Slot for a plug = overmold + 1 mm per side**, not the receptacle: USB-C needs >= 14 × 8.5 mm (12.5 × 6.5 overmold). A 9 mm slot under the ESP32 in the v9.2 LCD head was useless.
- **Wires into a closed bay need a channel or a pass-through** with the connector body size; a lid over the bay must not cut the harness off (v9.2 Dupont from the round display could not reach the ESP).
- **Port direction is a requirement**: hub/board ports face open space with pull space (plug length + 10 mm). VEMONT hub ports are all on one long side; facing the tray wall blocks all eight.
- **Captive cables have a fixed length**: measure it, route it, compare (hub captive USB-C vs. a 195 mm route).
- Use `scripts/cable_plan.py` with `cables.json`; `--export` writes the envelopes as `BUY_cable_*`/`BUY_ffc_*` for `clash_check.py` and the explorer.
