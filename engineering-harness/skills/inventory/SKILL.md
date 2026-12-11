---
name: inventory
description: Maintain the project owner's hardware inventory. Use for stock, orders, locations, arrivals, and procurement questions such as "haben wir das?", "Inventar", "Bestand", "bestellt", "ist angekommen", or "was fehlt?". Check it before choosing bought parts and generating order lists.
---

# Central inventory

Use the workbook or UTF-8 CSV that the project owner identifies as the source of truth. If the owner uses a connected spreadsheet, open only that identified workbook. Confirm the source if none has been supplied. Keep one canonical inventory across projects and use filtered exports for individual builds.

## Columns

`id` (short, stable, e.g. `vb99se`), `name`, `category` (electronics / cable / fastener / mechanical / tool / filament / robot), `qty_have`, `qty_ordered`, `ordered_on`, `expected`, `location`, `project` (where it is used), `source_url`, `price_eur`, `price_date`, `dims_status` (measured / datasheet / assumed), `key_dims`, `notes`.

## Use

- **Before choosing a bought part:** look it up and prefer suitable parts already in stock. Record "vorhanden" or "nicht im Inventar".
- **Every design version:** export the relevant rows to `inventory.csv` next to `pdm.json` and run `python "${CLAUDE_PLUGIN_ROOT}/scripts/bom_check.py" pdm.json --inventory inventory.csv`. Record the result (have / ordered / to order) in the private project BOM and report. For a public BOM, include the required quantities and parts sources. Keep personal stock, locations and order details in the private inventory.
- **When an order is confirmed by the project owner:** add or update `qty_ordered`, `ordered_on`, `expected`, source link, price and date.
- **When something arrives or is measured:** move the received quantity from `qty_ordered` to `qty_have` and set `location`. Record any measurements in `key_dims` with status `measured` and update the bought-parts reference.
- **When something is broken or used up:** reduce `qty_have`, put the reason in `notes` (e.g. "UART pins dead").
- Mark inferred quantities "unbestätigt" in `notes` until the project owner confirms them.

Minimal example CSV with an illustrative stock count:

```csv
id,name,qty_have,qty_ordered
example-m3-insert,M3 heat-set insert,6,0
```

Set `inventory_id` in a `pdm.json` bought-part entry to `example-m3-insert` to match this row. The checker can also match by part name.
