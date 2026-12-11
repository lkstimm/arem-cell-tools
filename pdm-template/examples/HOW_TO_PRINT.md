# Print handoff

The inspection fixture is a browser demonstration. Its print manifest is a draft with an open G2 gate and zero export plates.

For a real job, finish fit and assembly checks, verify the G2 release and associate the chosen parts with the frozen baseline. The production harness records printer, part quantities, orientations and per-object settings and adds each exported plate's filename, byte count and SHA-256 to `print/manifest.json`. Its exporter can make a Base64 transport copy for artifact hosts that cannot serve a binary 3MF.

The shop should decode and verify the checksum before slicing, confirm the printer and material, inspect the sliced plate and record the actual part number, revision, count and defects after the job. The viewer reports the declared release state. It has no printer connection or release authority.
