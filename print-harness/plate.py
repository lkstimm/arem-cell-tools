"""Offline plate preparation adapted from engineering-harness bambu_3mf.py."""
from dataclasses import dataclass
import hashlib
import json
from pathlib import Path
import re
import xml.etree.ElementTree as ET
import zipfile

import numpy as np
import trimesh
from trimesh.transformations import rotation_matrix

from fdm_check import analyse_mesh

BEDS = {"a1mini": 180, "a1": 256, "p1s": 256, "x1": 256, "p256": 256, "big400": 400}
GAP = 6.0
EDGE = 2.0
CORE = 'http://schemas.microsoft.com/3dmanufacturing/core/2015/02'
CONTENT_TYPES = '''<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/><Default Extension="config" ContentType="text/xml"/></Types>'''
RELATIONSHIPS = '''<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Target="/3D/3dmodel.model" Id="rel0" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel"/></Relationships>'''
SETTING_KEYS = {'wall_loops', 'sparse_infill_density', 'sparse_infill_pattern', 'enable_support'}
NAME = re.compile(r'^[A-Za-z0-9][A-Za-z0-9_.-]{0,62}$')


@dataclass
class Object:
    name: str
    mesh: trimesh.Trimesh
    settings: dict


def digest(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def safe_name(value):
    if not isinstance(value, str) or not NAME.fullmatch(value) or '..' in value:
        raise ValueError('Part, plate and baseline identifiers may use letters, numbers, underscores, dots and hyphens.')
    return value


def resolve_inside(base, value):
    if not isinstance(value, str) or Path(value).is_absolute():
        raise ValueError('Artifact paths must be relative to their manifest.')
    candidate = (base / value).resolve()
    if not candidate.is_relative_to(base.resolve()):
        raise ValueError('Artifact path must stay inside its manifest directory.')
    return candidate


def read_json(path):
    value = json.loads(Path(path).read_text(encoding='utf-8'))
    if not isinstance(value, dict):
        raise ValueError('Expected a JSON object.')
    return value


def write_json(path, value):
    path = Path(path)
    temporary = path.with_suffix(path.suffix + '.tmp')
    temporary.write_text(json.dumps(value, indent=2, sort_keys=True) + '\n', encoding='utf-8')
    temporary.replace(path)


def load_mesh(path, rotation):
    if path.suffix.lower() != '.stl' or not path.is_file():
        raise ValueError('Each mesh must be an STL file.')
    if path.stat().st_size > 32 * 1024 * 1024:
        raise ValueError('This release handles STL files up to 32 MiB each.')
    mesh = trimesh.load(str(path), force='mesh')
    if not len(mesh.faces) or not np.isfinite(mesh.vertices).all() or not mesh.is_volume:
        raise ValueError('Mesh must be finite, watertight and consistently wound with positive volume.')
    if not isinstance(rotation, list) or len(rotation) != 3 or not all(type(a) in (float, int) and np.isfinite(a) for a in rotation):
        raise ValueError('Rotation needs three finite Euler angles in degrees.')
    for axis, degrees in zip(np.eye(3), rotation, strict=True):
        mesh.apply_transform(rotation_matrix(np.radians(degrees), axis))
    mesh.apply_translation(-mesh.bounds[0])
    return mesh


def settings(value):
    if not isinstance(value, dict) or set(value) - SETTING_KEYS or any(not isinstance(item, (str, int)) for item in value.values()):
        raise ValueError('Use only the supported per-object slicer settings.')
    return value


def rotated(mesh):
    copied = mesh.copy()
    copied.apply_transform(rotation_matrix(np.pi / 2, [0, 0, 1]))
    copied.apply_translation(-copied.bounds[0])
    return copied


def pack(objects, bed):
    """Largest footprint first, bottom-left candidates, 0°/90° rotation, then centre the group."""
    if not objects or len(objects) > 40:
        raise ValueError('A plate supports 1 to 40 loaded objects.')
    objects = sorted(objects, key=lambda item: -np.prod(item.mesh.extents[:2]))
    placed = []
    output = []
    for obj in objects:
        best = None
        for mesh in (obj.mesh, rotated(obj.mesh)):
            width, depth, height = mesh.extents
            if height > bed:
                raise ValueError(f'{obj.name} exceeds the selected envelope height.')
            candidates = {(EDGE, EDGE)} | {(right + GAP, low) for _, low, right, _ in placed} | {
                (left, high + GAP) for left, _, _, high in placed} | {(EDGE, high + GAP) for _, _, _, high in placed}
            for x, y in candidates:
                if x + width > bed - EDGE + 1e-6 or y + depth > bed - EDGE + 1e-6:
                    continue
                if any(x < right + GAP - 1e-6 and left < x + width + GAP - 1e-6 and
                       y < high + GAP - 1e-6 and low < y + depth + GAP - 1e-6 for left, low, right, high in placed):
                    continue
                if best is None or (y, x) < best[:2]:
                    best = (y, x, mesh)
        if best is None:
            raise ValueError(f'{obj.name} does not fit on the selected plate with the specified clearance.')
        y, x, mesh = best
        mesh = mesh.copy()
        mesh.apply_translation((x, y, 0))
        placed.append((x, y, x + mesh.extents[0], y + mesh.extents[1]))
        output.append(Object(obj.name, mesh, obj.settings))
    low = np.min([obj.mesh.bounds[0] for obj in output], axis=0)
    high = np.max([obj.mesh.bounds[1] for obj in output], axis=0)
    offset = [(bed - (high[i] - low[i])) / 2 - low[i] for i in range(2)]
    for obj in output:
        obj.mesh.apply_translation((*offset, 0))
    return output


def write_3mf(path, name, objects):
    model = ET.Element('model', {'unit': 'millimeter', 'xmlns': CORE})
    ET.SubElement(model, 'metadata', {'name': 'Title'}).text = name
    ET.SubElement(model, 'metadata', {'name': 'Application'}).text = 'AREM print harness'
    resources = ET.SubElement(model, 'resources')
    build = ET.SubElement(model, 'build')
    config = ET.Element('config')
    plate = ET.SubElement(config, 'plate')
    ET.SubElement(plate, 'metadata', key='plater_id', value='1')
    ET.SubElement(plate, 'metadata', key='plater_name', value=name)
    for index, obj in enumerate(objects, 1):
        i = str(index)
        mesh = obj.mesh
        center = mesh.bounds.mean(axis=0)
        center[2] = 0
        item = ET.SubElement(resources, 'object', {'id': i, 'name': obj.name, 'type': 'model'})
        geometry = ET.SubElement(item, 'mesh')
        vertices = ET.SubElement(geometry, 'vertices')
        triangles = ET.SubElement(geometry, 'triangles')
        for vector in mesh.vertices - center:
            ET.SubElement(vertices, 'vertex', {axis: f'{value:.6f}' for axis, value in zip('xyz', vector, strict=True)})
        for face in mesh.faces:
            ET.SubElement(triangles, 'triangle', {f'v{j}': str(v) for j, v in enumerate(face, 1)})
        transform = '1 0 0 0 1 0 0 0 1 ' + ' '.join(f'{v:.6f}' for v in center)
        ET.SubElement(build, 'item', {'objectid': i, 'transform': transform, 'printable': '1'})
        entry = ET.SubElement(config, 'object', id=i)
        ET.SubElement(entry, 'metadata', key='name', value=obj.name)
        ET.SubElement(entry, 'metadata', key='extruder', value='1')
        for key, value in sorted(obj.settings.items()):
            ET.SubElement(entry, 'metadata', key=key, value=str(value))
        part = ET.SubElement(entry, 'part', id=i, subtype='normal_part')
        ET.SubElement(part, 'metadata', key='name', value=obj.name)
        instance = ET.SubElement(plate, 'model_instance')
        ET.SubElement(instance, 'metadata', key='object_id', value=i)
        ET.SubElement(instance, 'metadata', key='instance_id', value='0')
    entries = {'[Content_Types].xml': CONTENT_TYPES, '_rels/.rels': RELATIONSHIPS,
               '3D/3dmodel.model': ET.tostring(model, encoding='utf-8', xml_declaration=True),
               'Metadata/model_settings.config': ET.tostring(config, encoding='utf-8', xml_declaration=True)}
    with zipfile.ZipFile(path, 'w') as archive:
        for key, data in entries.items():
            archive.writestr(zipfile.ZipInfo(key), data, compress_type=zipfile.ZIP_DEFLATED)


def read_gate(source):
    if source is None:
        return {}, 'open'
    pdm = read_json(source)
    gates = pdm.get('gates', {})
    if isinstance(gates, list):
        status = next((gate.get('status') for gate in gates if gate.get('id') == 'G2'), 'open')
    else:
        status = gates.get('G2', 'open')
    return pdm, str(status).strip().lower()


def prepare(spec_path, output, pdm_path=None, *, draft=False):
    source = Path(spec_path).resolve()
    output = Path(output).resolve()
    spec = read_json(source)
    pdm, gate = read_gate(pdm_path)
    parts = spec['parts']
    if not isinstance(parts, list) or not 1 <= len(parts) <= 40:
        raise ValueError('A plate should list 1 to 40 part definitions.')
    names = [safe_name(part['name']) for part in parts]
    if len(set(names)) != len(names):
        raise ValueError('Part identifiers must be unique.')
    baseline = safe_name(pdm.get('baseline', 'pending'))
    if not draft:
        released = pdm.get('released', [])
        if baseline == 'pending' or not isinstance(released, list) or any(name not in released for name in names) or gate not in ('pass', 'pass with waivers'):
            raise ValueError('Release needs a recorded baseline, a G2 pass and every part named in the released list.')
    printer = spec['printer']
    if printer not in BEDS:
        raise ValueError('Choose an explicit supported printer envelope.')
    name = safe_name(spec['plate'])
    defaults = settings(spec.get('settings', {}))
    objects, checks = [], []
    for part in parts:
        part_name = part['name']
        count = part.get('qty', 1)
        if type(count) is not int or count < 1 or count + len(objects) > 40:
            raise ValueError('Use positive part quantities within the 40-object plate limit.')
        mesh_path = resolve_inside(source.parent, part['stl'])
        mesh = load_mesh(mesh_path, part.get('rotation', [0, 0, 0]))
        check = analyse_mesh(mesh.copy())
        if check['bodies'] != 1:
            raise ValueError(f'{part_name} must be a single watertight body.')
        overrides = {**defaults, **settings(part.get('settings', {}))}
        checks.append({'part': part_name, 'qty': count, 'mesh': part['stl'], 'sha256': digest(mesh_path), 'geometry': check})
        for i in range(count):
            objects.append(Object(part_name if count == 1 else f'{part_name}_{i + 1}', mesh, overrides))
    packed = pack(objects, BEDS[printer])
    output.mkdir(parents=True, exist_ok=True)
    filename = f'{"DRAFT_NOT_RELEASED_" if draft else ""}{name}_{printer}.3mf'
    file = output / filename
    temp = file.with_suffix('.tmp')
    write_3mf(temp, name, packed)
    temp.replace(file)
    result = {'schema': 1, 'baseline': baseline, 'g2': gate, 'status': 'DRAFT' if draft else 'RELEASED',
              'printer': printer, 'bed_mm': BEDS[printer], 'plate': filename, 'plate_sha256': digest(file),
              'parts': checks, 'placed': [{'part': obj.name, 'bounds_mm': obj.mesh.bounds.tolist()} for obj in packed]}
    manifest = output / 'plate.json'
    write_json(manifest, result)
    return manifest
