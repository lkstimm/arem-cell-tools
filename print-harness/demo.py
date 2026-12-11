"""One-command offline plate and toolpath walkthrough with an optional loopback adapter test."""
import argparse
import json
from pathlib import Path
import subprocess
import sys
import unittest

import trimesh

from harness import FIXTURE_MARK, evaluate
from plate import prepare, write_json


SAMPLE = b'''G21
G90
M83
; FEATURE: Outer wall
G0 X82 Y82 Z0.20
G1 X98 Y82 E0.3
G1 X98 Y98 E0.3
G1 X82 Y98 E0.3
G1 X82 Y82 E0.3
G0 Z0.40
G1 X98 Y82 E0.3
G1 X98 Y98 E0.3
G1 X82 Y98 E0.3
G1 X82 Y82 E0.3
G0 Z0.60
G1 X98 Y82 E0.3
G1 X98 Y98 E0.3
G1 X82 Y98 E0.3
G1 X82 Y82 E0.3
'''


def fixture_spec(root):
    root.mkdir(parents=True, exist_ok=True)
    trimesh.creation.box(extents=[16, 16, 3]).export(root/'fit-coupon.stl')
    spec = root/'plate-spec.json'
    write_json(spec, {'printer':'a1mini','plate':'fit-coupon',
              'settings':{'wall_loops': 4, 'sparse_infill_density': '25%'},
              'parts':[{'name':'fit-coupon', 'stl':'fit-coupon.stl', 'qty':1, 'rotation':[0,0,0]}]})
    return spec


def walkthrough(destination):
    spec = fixture_spec(destination/'input')
    plate = prepare(spec, destination, draft=True)
    gcode = destination/'DRAFT_NOT_RELEASED_preview.gcode'
    gcode.write_bytes(FIXTURE_MARK + b'\n' + SAMPLE)
    report = evaluate(plate, gcode)
    write_json(destination/'dry-run.json', report)
    image = destination/'toolpath-preview.png'
    preview = Path(__file__).with_name('gcode_preview.py')
    subprocess.run([sys.executable, '-B', str(preview), str(gcode), str(image), '--bed', '180',
                    '--layers', '0.2,0.4,0.6', '--title', 'Offline fixture · draft'], check=True)
    print(json.dumps(report, indent=2))
    print(f'Artifacts saved under {destination}. This fixture is explicitly marked as a draft.')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('out', type=Path)
    parser.add_argument('--verify-adapter', action='store_true', help='also test submission and polling through a loopback-only fake OctoPrint server')
    args = parser.parse_args()
    walkthrough(args.out.resolve())
    if args.verify_adapter:
        tests = unittest.defaultTestLoader.discover(str(Path(__file__).resolve().parent/'tests'))
        if not unittest.TextTestRunner(verbosity=2).run(tests).wasSuccessful():
            sys.exit(1)
