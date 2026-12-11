"""Prepare, slice, review and optionally submit a single FDM plate."""
import argparse
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
import subprocess
import sys
import tempfile
import zipfile

import numpy as np

from gcode_preview import parse
from octoprint import OctoPrint
from plate import digest, prepare, read_json, resolve_inside, safe_name, write_json

MAX_GCODE = 64 * 1024 * 1024
FIXTURE_MARK = b'; AREM_OFFLINE_FIXTURE'


def load_plate(manifest):
    info = read_json(manifest)
    if info.get('schema') != 1 or info.get('status') not in ('DRAFT', 'RELEASED'):
        raise ValueError('Expected a prepared plate manifest.')
    plate = resolve_inside(Path(manifest).resolve().parent, info['plate'])
    if digest(plate) != info['plate_sha256']:
        raise ValueError('Prepared plate checksum differs from its manifest.')
    return info, plate


def slice_plate(manifest, executable, machine, process, filament):
    info, plate = load_plate(manifest)
    settings = [Path(p).resolve(strict=True) for p in (machine, process, filament)]
    if any(p.suffix.lower() != '.json' or ';' in str(p) for p in settings):
        raise ValueError('Provide three ordinary JSON profile files.')
    for config in settings:
        read_json(config)
    driver = Path(executable).resolve(strict=True)
    root = Path(manifest).resolve().parent
    path = root / ('DRAFT_NOT_RELEASED_slice.gcode' if info['status'] == 'DRAFT' else 'slice.gcode')
    if path.exists():
        raise ValueError('Slice output already exists. Prepare a new job directory to revise it.')
    with tempfile.TemporaryDirectory(dir=root) as temp:
        out = Path(temp)
        cmd = [str(driver), '--load-settings', f'{settings[0]};{settings[1]}', '--load-filaments', str(settings[2]),
               '--slice', '0', '--outputdir', temp, str(plate)]
        result = subprocess.run(cmd, check=False, stdin=subprocess.DEVNULL, capture_output=True, timeout=300)
        if result.returncode:
            raise ValueError('Slicer returned a failure. Check the same plate and profiles in its native preview.')
        candidates = sorted(out.rglob('*.gcode'))
        if len(candidates) == 1:
            if candidates[0].stat().st_size > MAX_GCODE:
                raise ValueError('Slicer output is larger than 64 MiB.')
            data = candidates[0].read_bytes()
        elif not candidates:
            artifacts = sorted(out.rglob('*.gcode.3mf'))
            if len(artifacts) != 1:
                raise ValueError('Expected exactly one single-plate G-code output.')
            with zipfile.ZipFile(artifacts[0]) as bundle:
                entries = [item for item in bundle.infolist() if item.filename.lower().endswith('.gcode')]
                if len(entries) != 1 or entries[0].file_size > MAX_GCODE:
                    raise ValueError('Slicer archive must contain one G-code file of at most 64 MiB.')
                data = bundle.read(entries[0])
        else:
            raise ValueError('Expected one single-plate G-code output.')
    if not data:
        raise ValueError('The slicer returned an empty G-code file.')
    temp_path = path.with_suffix('.tmp')
    temp_path.write_bytes(data)
    temp_path.replace(path)
    write_json(root / 'slice.json', {'schema': 1, 'printer': info['printer'], 'plate_sha256': info['plate_sha256'],
              'gcode': path.name, 'gcode_sha256': digest(path),
              'profile_sha256': dict(zip(('machine', 'process', 'filament'), map(digest, settings), strict=True))})
    return path


def safe_gcode(path):
    if path.suffix.lower() != '.gcode' or path.stat().st_size > MAX_GCODE:
        raise ValueError('Use one local G-code file up to 64 MiB.')
    return path.read_bytes()


def evaluate(manifest, gcode):
    info, plate = load_plate(manifest)
    path = Path(gcode).resolve()
    root = Path(manifest).resolve().parent
    if path.parent != root:
        raise ValueError('Keep the sliced file alongside its plate.json.')
    safe_name(path.name)
    data = safe_gcode(path)
    checksum = hashlib.sha256(data).hexdigest()
    slicer_record = root / 'slice.json'
    evidence = {}
    if slicer_record.exists():
        sliced = read_json(slicer_record)
        if sliced.get('plate_sha256') != info['plate_sha256'] or sliced.get('gcode') != path.name or sliced.get('gcode_sha256') != checksum:
            raise ValueError('Prepared plate or sliced file does not match the slicer record.')
        evidence = {'profile_sha256': sliced['profile_sha256']}
    trace = parse(path)
    if not trace or checksum != digest(path):
        raise ValueError('No extrusion moves found, or the file changed during review.')
    report = np.asarray([move[:5] for move in trace])
    if not np.isfinite(report).all():
        raise ValueError('Preview contains non-finite motion coordinates.')
    xy_min, xy_max = float(report[:, :4].min()), float(report[:, :4].max())
    max_z = float(report[:, 4].max())
    if xy_min < -0.02 or xy_max > info['bed_mm'] + 0.02 or float(report[:, 4].min()) < 0 or max_z > info['bed_mm']:
        raise ValueError('A reviewed extrusion is outside the configured printer envelope.')
    return {'schema': 1, 'baseline': info['baseline'], 'printer': info['printer'], 'status': info['status'],
            'plate_manifest': Path(manifest).name, 'plate_sha256': info['plate_sha256'], 'gcode': path.name,
            'gcode_sha256': checksum, 'fixture': FIXTURE_MARK in data[:512], **evidence,
            'layers': len(np.unique(np.round(report[:, 4], 3))), 'max_z_mm': round(max_z, 3), 'extrusion_segments': len(trace)}


def approve(manifest, gcode, reviewer, profile):
    reviewed = evaluate(manifest, gcode)
    if reviewed['status'] != 'RELEASED' or reviewed['fixture']:
        raise ValueError('Draft plates and offline fixtures cannot be approved for submission.')
    if not reviewer.strip() or len(reviewer) > 120 or not profile.strip() or len(profile) > 120:
        raise ValueError('A reviewer and the checked printer/material profile are required.')
    root = Path(manifest).resolve().parent
    reviewed.update(status='APPROVED', reviewer=reviewer.strip(), profile=profile.strip(),
                    approved_at=datetime.now(timezone.utc).isoformat())
    out = root / 'review.json'
    write_json(out, reviewed)
    return out


def ready_bytes(review):
    review = Path(review).resolve()
    info = read_json(review)
    if info.get('schema') != 1 or info.get('status') != 'APPROVED' or info.get('fixture') is not False:
        raise ValueError('Submit requires the reviewed G-code and approved review.json.')
    manifest = resolve_inside(review.parent, info['plate_manifest'])
    plate_info, _ = load_plate(manifest)
    if (plate_info['status'] != 'RELEASED' or plate_info['g2'] not in ('pass', 'pass with waivers') or
            plate_info['plate_sha256'] != info['plate_sha256'] or plate_info['baseline'] != info['baseline'] or
            plate_info['printer'] != info['printer']):
        raise ValueError('Prepared release no longer matches the recorded review.')
    path = resolve_inside(review.parent, info['gcode'])
    safe_name(path.name)
    data = safe_gcode(path)
    if hashlib.sha256(data).hexdigest() != info['gcode_sha256'] or FIXTURE_MARK in data[:512]:
        raise ValueError('Sliced artifact changed after review or is a fixture.')
    printer_filename = f"arem-{info['gcode_sha256'][:16]}.gcode"
    return info, printer_filename, data


def submit(review, *, start, bed_clear, seconds, client=None):
    if start and not bed_clear:
        raise ValueError('Verify the actual bed is clear before using --start --bed-clear.')
    info, name, data = ready_bytes(review)
    client = client or OctoPrint.from_env()
    path = Path(review).resolve().parent / 'submission.json'
    if path.exists():
        raise ValueError('This reviewed job already has a submission record. Inspect the OctoPrint dashboard before making another run.')
    record = {'file': name, 'sha256': info['gcode_sha256'], 'state': 'submitting', 'print_requested': start}
    # Concurrent submits for the same review can claim the local record only once.
    with path.open('x', encoding='utf-8') as stream:
        json.dump(record, stream, indent=2)
    name = client.upload(name, data, start=start)
    record['state'] = 'started' if start else 'uploaded without starting'
    write_json(path, record)
    yield record
    if start and seconds:
        yield from client.follow(name, seconds)


def cli():
    args = argparse.ArgumentParser(description=__doc__)
    sub = args.add_subparsers(dest='operation', required=True)
    p = sub.add_parser('prepare')
    p.add_argument('spec'); p.add_argument('out'); p.add_argument('--pdm'); p.add_argument('--draft', action='store_true')
    s = sub.add_parser('slice')
    s.add_argument('manifest')
    for flag in ('executable', 'machine', 'process', 'filament'):
        s.add_argument(f'--{flag}', required=True)
    q = sub.add_parser('inspect')
    q.add_argument('manifest'); q.add_argument('gcode')
    r = sub.add_parser('review')
    r.add_argument('manifest'); r.add_argument('gcode'); r.add_argument('--reviewer', required=True)
    r.add_argument('--profile', required=True)
    r.add_argument('--checked-slicer-preview', action='store_true', required=True)
    l = sub.add_parser('submit')
    l.add_argument('review'); l.add_argument('--live', action='store_true', required=True)
    l.add_argument('--start', action='store_true'); l.add_argument('--bed-clear', action='store_true')
    l.add_argument('--monitor-seconds', type=int, default=30, choices=range(301), metavar='0–300')
    a = args.parse_args()
    try:
        if a.operation == 'prepare':
            print(prepare(a.spec, a.out, a.pdm, draft=a.draft))
        elif a.operation == 'slice':
            print(slice_plate(a.manifest, a.executable, a.machine, a.process, a.filament))
        elif a.operation == 'inspect':
            print(json.dumps(evaluate(a.manifest, a.gcode), indent=2))
        elif a.operation == 'review':
            print(approve(a.manifest, a.gcode, a.reviewer, a.profile))
        else:
            for event in submit(a.review, start=a.start, bed_clear=a.bed_clear, seconds=a.monitor_seconds):
                print(json.dumps(event), flush=True)
    except (ValueError, KeyError, TypeError, OSError, subprocess.SubprocessError, zipfile.BadZipFile) as exc:
        args.exit(1, f'{exc}\n')


if __name__ == '__main__':
    cli()
