#!/usr/bin/env python3
"""Create a self-contained two-baseline review fixture with original sample geometry."""

import argparse
import json
import math
from pathlib import Path
import shutil
import struct
import tempfile

from pdm_baseline import freeze, put_json

ROOT = Path(__file__).resolve().parents[1]
COLOURS = {
    "base": [0.26, 0.30, 0.35, 1],
    "printed": [0.94, 0.33, 0.07, 1],
    "hardware": [0.77, 0.035, 0.37, 1],
    "connector": [0.26, 0.31, 0.32, 1],
    "cable": [0.16, 0.36, 0.57, 1],
}


def extrude(vertices, low, high):
    positions = [(x, y, z) for y in (low, high) for x, z in vertices]
    count = len(vertices)
    indices = []
    for i in range(1, count - 1):
        indices.extend((0, i, i + 1, count, count + i + 1, count + i))
    for i in range(count):
        j = (i + 1) % count
        indices.extend((i, count + i, j, j, count + i, count + j))
    return positions, indices


def box(x, y, z, width, height, depth):
    left, right = x - width / 2, x + width / 2
    near, far = z - depth / 2, z + depth / 2
    vertices = [(left, near), (right, near), (right, far), (left, far)]
    return extrude(vertices, y - height / 2, y + height / 2)


def pin(x, z):
    ring = [(x + 3 * math.cos(angle * math.tau / 18), z + 3 * math.sin(angle * math.tau / 18))
            for angle in range(18)]
    return extrude(ring, 8, 28)


def write_glb(path, revision):
    seats = [
        ("fixture_base", "base", extrude([(-73, -45), (73, -45), (79, -39), (79, 39),
            (73, 45), (-73, 45), (-79, 39), (-79, -39)], 0, 9)),
        ("rail_left", "printed", box(-47, 15, 2, 15, 12, 64)),
        ("rail_right", "printed", box(47, 15, 2, 15, 12, 64)),
        ("locator_left", "hardware", pin(-20, -14)),
        ("locator_right", "hardware", pin(20, -14)),
        ("BUY_dummy_connector_left", "connector", box(-62, 16, -29, 13, 14, 14)),
        ("BUY_dummy_connector_right", "connector", box(63, 16, -29, 13, 14, 14)),
        ("BUY_cable_example", "cable", box(0.5, 15, -33, 112, 3, 5)),
    ]
    if revision == "A":
        seats.append(("reference_stop", "printed", box(0, 24, 25, 50, 30, 15)))
    else:
        seats.extend([
            ("reference_stop", "printed", box(0, 26, 28, 50, 34, 11)),
            ("reference_stop_step", "printed", box(0, 14, 19, 50, 10, 12)),
        ])

    document = {
        "asset": {"version": "2.0", "generator": "AREM PDM inspection fixture example"},
        "scene": 0, "scenes": [{"nodes": list(range(len(seats)))}], "nodes": [],
        "meshes": [], "accessors": [], "bufferViews": [], "materials": [],
    }
    data = bytearray()

    def add_buffer(raw, target):
        while len(data) % 4:
            data.append(0)
        index = len(document["bufferViews"])
        document["bufferViews"].append({"buffer": 0, "byteOffset": len(data), "byteLength": len(raw), "target": target})
        data.extend(raw)
        return index

    points = []
    material_ids = {name: index for index, name in enumerate(COLOURS)}
    for name, colour in COLOURS.items():
        document["materials"].append({"name": name, "doubleSided": True, "pbrMetallicRoughness": {
            "baseColorFactor": colour, "metallicFactor": .48 if name == "hardware" else .05, "roughnessFactor": .5,
        }})

    for name, colour, (positions, indices) in seats:
        points.extend(positions)
        minimum = [min(axis) / 1000 for axis in zip(*positions)]
        maximum = [max(axis) / 1000 for axis in zip(*positions)]
        coords = [coordinate / 1000 for vertex in positions for coordinate in vertex]
        point_view = add_buffer(struct.pack(f"<{len(coords)}f", *coords), 34962)
        index_view = add_buffer(struct.pack(f"<{len(indices)}H", *indices), 34963)
        index = len(document["accessors"])
        document["accessors"].extend([
            {"bufferView": point_view, "componentType": 5126, "count": len(positions), "type": "VEC3", "min": minimum, "max": maximum},
            {"bufferView": index_view, "componentType": 5123, "count": len(indices), "type": "SCALAR"},
        ])
        document["nodes"].append({"name": name, "mesh": len(document["meshes"])})
        document["meshes"].append({"primitives": [{
            "attributes": {"POSITION": index}, "indices": index + 1, "material": material_ids[colour],
        }]})

    data.extend(b"\0" * ((-len(data)) % 4))
    document["buffers"] = [{"byteLength": len(data)}]
    header = json.dumps(document, separators=(",", ":")).encode("utf-8")
    header += b" " * ((-len(header)) % 4)
    path.write_bytes(struct.pack("<4sII", b"glTF", 2, 28 + len(header) + len(data)) +
                     struct.pack("<I4s", len(header), b"JSON") + header +
                     struct.pack("<I4s", len(data), b"BIN\0") + data)
    x, _, z = zip(*points)
    return max(x) - min(x), max(z) - min(z)


def snapshot(template, entry, envelope):
    rev = entry["stop_rev"]
    finding_status = "fixed in v0.2" if rev == "B" else "open"
    result = {key: value for key, value in template.items() if key != "baselines"}
    result.update({
        "baseline": entry["version"],
        "baselines": [{k: v for k, v in item.items() if k != "stop_rev"} for item in template["baselines"]],
        "views": {"front": [.45, .34, -.50], "op": [-.40, .40, .48], "top": [0,.82,-.01], "under": [.4,-.14,-.50]},
        "printed": [
            {"name": "FIX-P-001 Fixture base", "qty": 1, "mesh": "fixture_base", "material": "PETG", "orientation": "flat", "size": "158 × 90 × 9", "bed": "180 mm"},
            {"name": "FIX-P-002 Locating rails", "qty": 2, "mesh": "rail_*", "material": "PETG", "orientation": "flat", "size": "15 × 64 × 12", "bed": "180 mm"},
            {"name": f"FIX-P-003 Reference stop · Rev {rev}", "qty": 1, "mesh": "reference_stop*", "material": "PETG", "orientation": "flat", "bed": "180 mm"},
        ],
        "bought": [
            {"name": "Dummy connector", "qty": 2, "mesh": "BUY_dummy_connector_*", "role": "Cable routing placeholder", "dims": "13 × 14 × 14", "dims_status": "assumed"},
        ],
        "fasteners": [{"name": "Reference locating pin", "qty": 2, "mesh": "locator_*", "where": "Inspect and replace with your chosen pin specification."}],
        "cables": [{"id": "C1", "from": "Left connector", "to": "Right connector", "type": "Illustrative cable path"}],
        "checks": {
            "Mesh envelope": {"pass": envelope[0] <= 160 and envelope[1] <= 100, "summary": f"{envelope[0]} × {envelope[1]} mm, calculated from GLB input vertices"},
            "Print release": {"pass": None, "summary": "Sample data. No machine or material validation performed."},
        },
        "gates": [{"id": "G1", "name": "Example geometry", "status": "pass"},
                  {"id": "G2", "name": "Print release", "status": "open"}],
        "findings": [{"id": "F1", "gate": "G1", "severity": "minor", "text": "Show the stepped stop interface clearly.", "status": finding_status}],
        "hold": [{"text": "Fit coupon and material validation", "ways": "Validate on your printer before making functional hardware."}],
    })
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "demo")
    parser.add_argument("--three-prefix", default="../node_modules/three/",
                        help="Same-origin URL prefix for the pinned Three.js package.")
    args = parser.parse_args()
    target = args.output.resolve()
    if target.exists():
        parser.error("Choose a new output directory. Existing baselines are never overwritten.")
    if not args.three_prefix.endswith("/") or not all(c.isalnum() or c in "/._-" for c in args.three_prefix):
        parser.error("Provide a same-origin path prefix ending in slash.")
    template = json.loads((ROOT / "examples/fixture.input.json").read_text(encoding="utf-8"))
    target.mkdir(parents=True)
    viewer = (ROOT / "explorer/index.html").read_text(encoding="utf-8")
    (target / "index.html").write_text(viewer.replace("../node_modules/three/", args.three_prefix), encoding="utf-8")
    with tempfile.TemporaryDirectory() as temp:
        model = Path(temp) / "fixture.glb"
        for entry in template["baselines"]:
            envelope = write_glb(model, entry["stop_rev"])
            document = snapshot(template, entry, envelope)
            public_entry = {key: value for key, value in entry.items() if key != "stop_rev"}
            public_entry["gates"] = {gate["id"]: gate["status"] for gate in document["gates"]}
            checks = Path(temp) / "checks.json"
            put_json(checks, document["checks"])
            freeze(target, document, public_entry, model, checks)
            put_json(target / "pdm.json", document)
    print_dir = target / "print"
    print_dir.mkdir()
    put_json(print_dir / "manifest.json", {
        "project": template["project"], "baseline": template["baselines"][-1]["version"],
        "release": {"status": "DRAFT · sample only", "gate_G2": "open"}, "plates": [],
        "parts_list": "pdm.json", "skill": "print/HOW_TO_PRINT.md",
    })
    shutil.copyfile(ROOT / "examples/HOW_TO_PRINT.md", print_dir / "HOW_TO_PRINT.md")
    print(f"Example with two baselines written to {target}")


if __name__ == "__main__":
    main()
