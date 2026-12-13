---
name: dfa-review
description: Holistic design-for-assembly / design-for-print pass on a mechanical design - challenge every part and fastener, merge, print-in-place, snap fits, drop needless adjustability. Use at G1, before every G2, whenever fasteners or parts are added, and when the project owner says "DFA", "think holistically", "challenge the design", "print in place", "too many parts/screws", "push back".
---

# DFA review (Boothroyd-Dewhurst, adapted to FDM)

**Every revision** · Follow the [mandatory fastener review](../engineering-harness/references/fastener-review.md). Use the access results to challenge hardware count, assembly order and tool changes before accepting an architecture. Missing evidence or findings block even a draft plate.

Lukas, 4 Dec 2026: "Why aren't you thinking holistically? Challenging designs, pushing back, DFA, optimizing for
print in place, as much print as possible, creative ways." This pass is not optional and not a summary: its job is to
delete parts and fasteners and to say no to features that cost more than they give. Run it BEFORE detailing
fasteners, again before G2, and on every design that grows parts.

## 1. Function first
For every part and every fastener write its function in one line (locate, clamp, carry load, pivot, adjust, retain,
route cable, protect). A part without a function goes. A function served by 3 parts gets one.

## 2. The three questions (per part, per fastener)
1. Does it MOVE relative to the part it touches (in use, not during assembly)?
2. Must it be a DIFFERENT MATERIAL (steel pin for accuracy, brass thread for re-assembly, bought electronics)?
3. Must it come APART for assembly or service (how often, by whom)?
All three "no" -> merge it into its neighbour. Count the theoretical minimum Nmin.

## 3. Challenge the requirement, not only the part
- Adjustability: is it adjusted once, rarely or often? Once -> make it fixed (reprint a variant), with the value set
  by a parameter. Every adjustable joint in FDM adds play; for stereo/calibrated sensors play is a defect.
- Modularity: separate pods are justified only if positions really change; a rigid bar beats N pods for a stereo baseline.
- Service: which parts must be swappable in the field? Only those get reversible joints.
Bring these as decisions to the project owner with numbers (parts, fasteners, steps before/after, what is lost). Push back.

## 4. Joining hierarchy (use the highest that works)
1. Integral: one printed part (merge).
2. Print-in-place: hinges/captive parts only where play does not matter (lids, covers, cable doors); clearance
   0.35-0.5 mm, never for accuracy, never as a stereo/optics pivot.
3. Snap fit / press fit / heat stake: cantilever hooks (PETG strain <= 2.5 %, see formula), printed pegs through PCB
   holes, clips for boards, lids, cables. Design for 10+ cycles if serviced.
4. Steel pins + 1 bolt with nut (repeatable location, Lukas's rule 2 pins + 1 screw).
5. Heat-set insert only for blind holes that are opened often and have no room for a nut.
6. Thread-forming screws for plastics (e.g. Delta PT/WN 1452) only if deliberate.
NEVER: sheet-metal screws (ISO 7049/DIN 7981 "ST") in printed plastic; printed threads; inserts or new holes in
frozen (already printed) parts; a fastener whose other side is reachable but uses an insert instead of a nut.

Snap hook (cantilever, rectangular): deflection y = 2/3 * eps * L^2 / t; PETG eps_allow 2.5 % (1.5 % for many cycles),
hook length L >= 6 t, root fillet >= 0.5 t, hook in the layer plane (print so the arm is not split by layers).

## 5. Print-in-place and FDM opportunities
- Captive features printed in one go: lids on a print-in-place hinge, cable clips, strain reliefs, living hinges
  only in PP/TPU (not PETG).
- Combine plates on one print when they are never separated; split only for bed size or material.
- Orientation decides strength: hooks and clips in the XY plane.

## 6. Output of the pass (always)
`scripts/dfa_pass.py functions.json --meshes MESH_DIR --ids part_ids.py --json out.json` produces:
part and fastener count by kind, assembly-time estimate, theoretical minimum, DFA index, rule violations
(sheet-metal screws in plastic, inserts with reachable back side, inserts in frozen parts, adjustable joints without a
stated need), and the merge/print-in-place candidates. Write the result into the design log ("DFA pass") and
the PDM artifact, and ask the project owner for the decisions in one message (recommendation first). Add every accepted rule to
lessons.md.
