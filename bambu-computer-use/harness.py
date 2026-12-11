#!/usr/bin/env python3
"""Stage and inspect an unsliced local 3MF for review in Bambu Studio."""

import argparse
import json
import math
from dataclasses import dataclass
from pathlib import Path
import re
import struct
import subprocess
import sys
import xml.etree.ElementTree as ET
import zipfile

CORE = 'http://schemas.microsoft.com/3dmanufacturing/core/2015/02'
MODEL_PATH = '3D/3dmodel.model'
MAX_FILE_SIZE = 40 * 1024 * 1024
MAX_OBJECTS = 60
MAX_TRIANGLES = 400_000
DRAFT_PREFIX = 'DRAFT_NOT_RELEASED_'
ET.register_namespace('', CORE)


@dataclass(frozen=True)
class Mesh:
    vertices: list
    triangles: list
    size: tuple


@dataclass(frozen=True)
class Part:
    label: str
    mesh: Mesh
    support: bool | None


@dataclass(frozen=True)
class Placement:
    part: Part
    x: float
    y: float
    width: float
    depth: float
    turned: bool


def fail(message):
    raise ValueError(message)


def read_json(path):
    value = json.loads(path.read_text(encoding='utf-8'))
    if not isinstance(value, dict):
        fail(f'Expected an object in {path.name}.')
    return value


def number(value, lower, upper, label):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not lower <= value <= upper:
        fail(f'{label} must be between {lower} and {upper}.')
    return float(value)


def mesh_from_stl(path):
    if path.suffix.lower() != '.stl' or not path.is_file() or path.stat().st_size > MAX_FILE_SIZE:
        fail(f'Expected an STL of at most 40 MiB: {path.name}.')
    data = path.read_bytes()
    count = struct.unpack_from('<I', data, 80)[0] if len(data) >= 84 else 0
    if count and len(data) == 84 + 50 * count:
        if count > MAX_TRIANGLES:
            fail(f'Too many triangles in {path.name}.')
        point_values = [value for t in struct.iter_unpack('<12fH', data[84:]) for value in (t[3:6], t[6:9], t[9:12])]
    else:
        points = re.findall(rb'^\s*vertex\s+(\S+)\s+(\S+)\s+(\S+)\s*$', data, flags=re.MULTILINE)
        point_values = [tuple(map(float, coords)) for coords in points]
    if not point_values or len(point_values) % 3 or len(point_values) > MAX_TRIANGLES * 3:
        fail(f'Invalid or oversized STL: {path.name}.')
    if not all(math.isfinite(coord) for xyz in point_values for coord in xyz):
        fail(f'STL has non-finite coordinates: {path.name}.')
    base = tuple(min(p[axis] for p in point_values) for axis in range(3))
    size = tuple(max(p[axis] for p in point_values) - base[axis] for axis in range(3))
    if not all(value > 0 for value in size):
        fail(f'STL has an empty dimensional extent: {path.name}.')
    index = {}
    faces = []
    for i in range(0, len(point_values), 3):
        face = tuple(index.setdefault(p, len(index)) for p in point_values[i:i+3])
        if len(set(face)) == 3:
            faces.append(face)
    if not faces:
        fail(f'No non-degenerate triangles in {path.name}.')
    verts = [tuple(coord - base[axis] for axis, coord in enumerate(p)) for p in index]
    return Mesh(verts, faces, size)


def arrange(parts, width, depth, gap, edge):
    # Largest footprint first, using the same two allowed XY orientations as the lab tool.
    arranged = []
    for part in sorted(parts, key=lambda p: -p.mesh.size[0] * p.mesh.size[1]):
        main_width, main_depth, _ = part.mesh.size
        candidates = []
        xs = {edge, *(p.x + p.width + gap for p in arranged)}
        ys = {edge, *(p.y + p.depth + gap for p in arranged)}
        for turned, w, d in ((False, main_width, main_depth), (True, main_depth, main_width)):
            for x in xs:
                for y in ys:
                    if x + w > width - edge + 1e-8 or y + d > depth - edge + 1e-8:
                        continue
                    clash = any(x < p.x + p.width + gap - 1e-8 and p.x < x + w + gap - 1e-8
                                and y < p.y + p.depth + gap - 1e-8 and p.y < y + d + gap - 1e-8 for p in arranged)
                    if not clash:
                        candidates.append((y, x, turned, w, d))
        if not candidates:
            fail(f'{part.label} does not fit the requested bed, edge and gap. Split into separate plates.')
        y, x, turned, w, d = min(candidates)
        arranged.append(Placement(part, x, y, w, d, turned))
    dx = (width - max(p.x + p.width for p in arranged) - min(p.x for p in arranged)) / 2
    dy = (depth - max(p.y + p.depth for p in arranged) - min(p.y for p in arranged)) / 2
    return [Placement(p.part, p.x + dx, p.y + dy, p.width, p.depth, p.turned) for p in arranged]


def xml_bytes(node):
    return ET.tostring(node, encoding='utf-8', xml_declaration=True)


def q(name):
    return f'{{{CORE}}}{name}'


def write_3mf(path, placements, name, draft):
    model = ET.Element(q('model'), {'unit': 'millimeter', 'xml:lang': 'en-US'})
    ET.SubElement(model, q('metadata'), {'name': 'Title'}).text = (DRAFT_PREFIX if draft else '') + name
    ET.SubElement(model, q('metadata'), {'name': 'Application'}).text = 'AREM local plate harness'
    resources, build = ET.SubElement(model, q('resources')), ET.SubElement(model, q('build'))
    object_config = ET.Element('config')
    for i, placement in enumerate(placements, 1):
        oid = str(i)
        part = placement.part
        obj = ET.SubElement(resources, q('object'), {'id': oid, 'type': 'model', 'name': part.label})
        mesh = ET.SubElement(obj, q('mesh'))
        vertices, triangles = ET.SubElement(mesh, q('vertices')), ET.SubElement(mesh, q('triangles'))
        for x, y, z in part.mesh.vertices:
            if placement.turned:
                x, y = part.mesh.size[1] - y, x
            ET.SubElement(vertices, q('vertex'), {k: f'{v:.5f}' for k,v in zip('xyz', (x, y, z))})
        for a,b,c in part.mesh.triangles:
            ET.SubElement(triangles, q('triangle'), {'v1': str(a), 'v2': str(b), 'v3': str(c)})
        transform = f'1 0 0 0 1 0 0 0 1 {placement.x:.5f} {placement.y:.5f} 0'
        ET.SubElement(build, q('item'), {'objectid': oid, 'transform': transform})
        row = ET.SubElement(object_config, 'object', {'id': oid})
        ET.SubElement(row, 'metadata', {'key': 'name', 'value': part.label})
        ET.SubElement(row, 'metadata', {'key': 'extruder', 'value': '1'})
        if part.support is not None:
            ET.SubElement(row, 'metadata', {'key': 'enable_support', 'value': '1' if part.support else '0'})
        normal_part = ET.SubElement(row, 'part', {'id': oid, 'subtype': 'normal_part'})
        ET.SubElement(normal_part, 'metadata', {'key': 'name', 'value': part.label})
    plate = ET.SubElement(object_config, 'plate')
    ET.SubElement(plate, 'metadata', {'key': 'plater_id', 'value': '1'})
    for i in range(1, len(placements) + 1):
        instance = ET.SubElement(plate, 'model_instance')
        ET.SubElement(instance, 'metadata', {'key': 'object_id', 'value': str(i)})
        ET.SubElement(instance, 'metadata', {'key': 'instance_id', 'value': '0'})
    types = b'<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/><Default Extension="config" ContentType="text/xml"/></Types>'
    rels = b'<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Target="/3D/3dmodel.model" Id="rel0" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/></Relationships>'
    with zipfile.ZipFile(path, 'x', zipfile.ZIP_DEFLATED) as archive:
        archive.writestr('[Content_Types].xml', types)
        archive.writestr('_rels/.rels', rels)
        archive.writestr(MODEL_PATH, xml_bytes(model))
        archive.writestr('Metadata/model_settings.config', xml_bytes(object_config))


def stage(args):
    spec = read_json(args.spec)
    name = spec.get('name')
    if not isinstance(name, str) or not re.fullmatch(r'[a-zA-Z0-9][a-zA-Z0-9-]{0,59}', name):
        fail('Plate name must be 1–60 letters, digits or hyphens.')
    if not args.draft:
        if not args.pdm:
            fail('Use --draft for preview or supply a G2-approved --pdm file.')
        pdm = read_json(args.pdm)
        if not isinstance(pdm.get('gates'), dict) or pdm['gates'].get('G2') not in ('pass', 'pass with waivers'):
            fail('The supplied release record does not show a G2 pass.')
        if not isinstance(pdm.get('released'), list):
            fail('The release record needs a released list.')
    bed = spec.get('bed')
    if not isinstance(bed, dict):
        fail('Specify your local plate dimensions in the bed object.')
    width = number(bed.get('width_mm'), 1, 2000, 'Bed width')
    depth = number(bed.get('depth_mm'), 1, 2000, 'Bed depth')
    gap = number(spec.get('gap_mm', 6), 0, 40, 'Part spacing')
    edge = number(spec.get('edge_mm', 6), 0, min(width, depth)/2-.001, 'Edge clearance')
    items = spec.get('parts')
    if not isinstance(items, list) or not items:
        fail('Add at least one STL to parts.')
    parts, labels = [], set()
    for item in items:
        if not isinstance(item, dict):
            fail('Each part must be an object.')
        label, file = item.get('name'), item.get('stl')
        if not isinstance(label, str) or not label.strip() or len(label) > 90 or any(ord(c) < 32 for c in label):
            fail('Every part requires a readable name under 90 characters.')
        if label in labels or not isinstance(file, str):
            fail('Part names must be distinct and refer to a local STL.')
        labels.add(label)
        if not args.draft and label not in pdm['released']:
            fail(f'Part is absent from the supplied G2 release record: {label}.')
        repeats = item.get('qty',1)
        if type(repeats) is not int or not 1 <= repeats <= MAX_OBJECTS - len(parts):
            fail(f'Quantity must be a positive integer and the plate may hold up to {MAX_OBJECTS} objects.')
        if 'support' in item and type(item['support']) is not bool:
            fail('Support must be true or false.')
        mesh = mesh_from_stl(args.spec.parent / file)
        if sum(len(p.mesh.triangles) for p in parts) + len(mesh.triangles) * repeats > MAX_TRIANGLES:
            fail(f'The plate exceeds {MAX_TRIANGLES:,} triangles. Split into separate plates.')
        for i in range(repeats):
            parts.append(Part(f'{label} #{i+1}' if repeats > 1 else label, mesh, item.get('support')))
    placements = arrange(parts, width, depth, gap, edge)
    args.out.mkdir(parents=True, exist_ok=True)
    project = args.out / ((DRAFT_PREFIX if args.draft else '') + name + '.3mf')
    write_3mf(project, placements, name, args.draft)
    summary = {
        'project': str(project), 'status': 'draft' if args.draft else 'staged_after_declared_G2_pass',
        'bed_mm': [width, depth], 'edge_mm': edge, 'gap_mm': gap, 'gcode': False,
        'objects': [{'name': p.part.label, 'footprint_mm': [round(p.width, 3), round(p.depth, 3)],
                     'origin_mm': [round(p.x, 3), round(p.y, 3)], 'rotated_xy_90': p.turned} for p in placements],
    }
    print(json.dumps(summary, indent=2))


def inspect_file(path):
    if not path.is_file() or path.suffix.lower() != '.3mf':
        fail('Expected a local 3MF file.')
    with zipfile.ZipFile(path) as archive:
        names = archive.namelist()
        if len(names) != len(set(names)):
            fail('3MF contains duplicate member names.')
        if any('gcode' in Path(name).suffix.lower() or 'slice_info' in Path(name).name.lower() for name in names):
            fail('Package includes sliced toolpath output. Supply the unsliced review project.')
        if archive.getinfo(MODEL_PATH).file_size > 60 * 1024 * 1024:
            fail('Model is too large for this review command.')
        data = archive.read(MODEL_PATH)
    if b'<!DOCTYPE' in data.upper():
        fail('Unexpected XML declaration in the model.')
    model = ET.fromstring(data)
    objects = {o.get('id'):o.get('name') for o in model.findall(f'{q("resources")}/{q("object")}')}
    items = model.findall(f'{q("build")}/{q("item")}')
    if not items or not all(item.get('objectid') in objects for item in items):
        fail('The model build does not reference its objects correctly.')
    return {'project': str(path), 'unit': model.get('unit'), 'gcode': False,
            'objects': [objects[item.get('objectid')] for item in items], 'status': 'draft' if path.name.startswith(DRAFT_PREFIX) else 'unsliced'}


def inspect(args):
    print(json.dumps(inspect_file(args.project), indent=2))


def studio(args):
    inspect_file(args.project)
    if sys.platform != 'darwin':
        fail('Open the project from Bambu Studio’s File menu on this platform.')
    subprocess.run(['open', '-a', 'BambuStudio', str(args.project.resolve())], check=True)
    print('Opened the unsliced project in Bambu Studio for local review.')


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='command', required=True)
    prepare = commands.add_parser('stage', help='Arrange local STLs and write an unsliced 3MF')
    prepare.add_argument('spec', type=Path)
    prepare.add_argument('--out', type=Path, required=True)
    decision = prepare.add_mutually_exclusive_group(required=True)
    decision.add_argument('--draft', action='store_true')
    decision.add_argument('--pdm', type=Path)
    prepare.set_defaults(action=stage)
    for name, action, help_text in [('inspect', inspect, 'Report the unsliced project objects'),
                                    ('studio', studio, 'Open the unsliced project in Bambu Studio on macOS')]:
        command = commands.add_parser(name, help=help_text)
        command.add_argument('project', type=Path)
        command.set_defaults(action=action)
    args = parser.parse_args(argv)
    try:
        args.action(args)
    except (ValueError, KeyError, OSError, ET.ParseError, zipfile.BadZipFile, subprocess.CalledProcessError) as error:
        parser.exit(2, f'Error: {error}\n')


if __name__ == '__main__':
    main()
