# Design log (agentically generated doc next to the PDM)

Keep one living design log next to the PDM artifact, as a document or Markdown file. Lukas asked for it on 2 Dec 2026: "document all the findings and decisions along the way". It is written DURING the work, section by section, not at the end.

## Structure (one tab)
1. **Überblick** – what the version is, link to the PDM baseline, configurations table (alternatives), printer + material.
2. **Entscheidungslog** – table, newest first: Nr · Entscheidung · Grund · Verworfen · Von (project owner / Claude / finding). Every architecture choice, every changed requirement, every default Claude set.
3. **Befunde aus den Harness-Checks** – table Check · Ergebnis (PASS/FAIL/knapp/Info) · Detail with numbers; one line per open conflict with the ways out.
4. **End-to-End-Review** – verdict first; connectors/cables, assembly order (numbered), stability (load paths, seams, natural frequencies), open risks.
5. **HOLD-Liste** – Maß/Frage · Status (aus Zeichnung / Datenblatt / geschätzt / offen) · hängt daran · Weg (M messen / R Research / E Mail-Entwurf).
6. **Lessons / Flywheel** – Korrektur · Regel · Check; every row also goes into `lessons.md` of this plugin.

## Rules
- Create the doc skeleton at the start of the version; fill a section as soon as its content exists.
- Facts only from scripts, drawings, confirmed project input or labelled estimates. Numbers with units.
- German, short sentences, tables for item × attribute.
- The PDM artifact links to the doc; the doc names the baseline version it describes.
- New version = new dated block in the same doc (or a new tab per major version), older entries stay.
