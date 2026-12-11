import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
import unittest
import zipfile
import xml.etree.ElementTree as ET

from demo import SAMPLE, fixture_spec
from gcode_preview import parse
from harness import FIXTURE_MARK, approve, evaluate, ready_bytes, slice_plate, submit
from octoprint import OctoPrint
from plate import CORE, prepare, read_json, write_json


class WorkflowTest(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.spec = fixture_spec(self.root/'input')

    def released(self):
        pdm = self.root/'pdm.json'
        write_json(pdm, {'baseline':'fixture-v1', 'gates':{'G2':'pass'}, 'released':['fit-coupon']})
        plate = prepare(self.spec, self.root/'job', pdm)
        sliced = plate.parent/'stub-only.gcode'
        # Used only by the loopback client. The walkthrough's exported fixture is separately marked as non-submittable.
        sliced.write_bytes(SAMPLE)
        return plate, sliced

    def test_release_and_draft(self):
        with self.assertRaisesRegex(ValueError, 'G2'):
            prepare(self.spec, self.root/'job')
        plate = prepare(self.spec, self.root/'job', draft=True)
        record = read_json(plate)
        self.assertEqual(record['status'], 'DRAFT')
        self.assertTrue(record['plate'].startswith('DRAFT_NOT_RELEASED_'))
        art = plate.parent/record['plate']
        with zipfile.ZipFile(art) as archive:
            self.assertIsNone(archive.testzip())
            root = ET.fromstring(archive.read('3D/3dmodel.model'))
            self.assertEqual(root.attrib['unit'], 'millimeter')
            self.assertEqual(len(root.findall(f'{{{CORE}}}build/{{{CORE}}}item')), 1)
        sliced = plate.parent/'test.gcode'
        sliced.write_bytes(FIXTURE_MARK + b'\n' + SAMPLE)
        self.assertEqual(evaluate(plate, sliced)['layers'], 3)
        with self.assertRaisesRegex(ValueError, 'Draft plates and offline fixtures'):
            approve(plate, sliced, 'Test', 'Model')

    def test_overlap_and_bounds(self):
        spec = read_json(self.spec)
        spec['parts'][0]['qty'] = 3
        write_json(self.spec, spec)
        plate = prepare(self.spec, self.root/'job', draft=True)
        boxes = [x['bounds_mm'] for x in read_json(plate)['placed']]
        for i, (low, high) in enumerate(boxes):
            self.assertTrue(all(0 <= low[k] <= high[k] <= 180 for k in range(3)))
            for lo, hi in boxes[:i]:
                self.assertTrue(any(low[k] - hi[k] >= 5.999 or lo[k] - high[k] >= 5.999 for k in (0,1)))
        with self.assertRaisesRegex(ValueError, 'inside'):
            spec['parts'][0]['stl'] = '../other.stl'
            write_json(self.spec, spec)
            prepare(self.spec, self.root/'bad', draft=True)

    def test_gcode_modal_state(self):
        file = self.root/'modal.gcode'
        file.write_text('G90\nM82\n; FEATURE: Custom\nG1 X10 Y10 E1\nG92 E0\n; FEATURE: Outer wall\n'
                        'G91\nG1 X5 E1\nG1 Y2\nG3 X-2 Y2 I-2 J0 E2\n', encoding='utf-8')
        lines = parse(file)
        self.assertEqual(lines[0][:4], (10,10,15,10))
        self.assertEqual(tuple(round(x) for x in lines[-1][2:4]), (13,14))
        self.assertGreater(len(lines), 3)

    def test_offline_slicer_contract(self):
        import sys
        plate = prepare(self.spec, self.root/'job', draft=True)
        profiles = []
        for name in ('machine','process','filament'):
            p = self.root/f'{name}.json'
            write_json(p, {'example': name})
            profiles.append(p)
        stub = self.root/'orca-stub'
        stub.write_text(f'#!{sys.executable}\nimport sys\nfrom pathlib import Path\n'
                        'assert sys.argv[sys.argv.index("--slice")+1] == "0"\n'
                        'assert ";" in sys.argv[sys.argv.index("--load-settings")+1]\n'
                        f'Path(sys.argv[sys.argv.index("--outputdir")+1],"plate_1.gcode").write_bytes({SAMPLE!r})\n',encoding='utf-8')
        stub.chmod(0o700)
        output = slice_plate(plate, stub, *profiles)
        self.assertEqual(output.read_bytes(), SAMPLE)
        self.assertTrue(output.name.startswith('DRAFT_NOT_RELEASED_'))
        self.assertEqual(evaluate(plate, output)['layers'], 3)
        self.assertIn('profile_sha256',read_json(plate.parent/'slice.json'))

    def test_changed_file_blocks_submission(self):
        plate, gcode = self.released()
        review = approve(plate, gcode, 'Fixture operator', 'Fixture printer/material')
        ready_bytes(review)
        gcode.write_bytes(gcode.read_bytes() + b'; changed\n')
        with self.assertRaisesRegex(ValueError, 'changed'):
            ready_bytes(review)
        gcode.write_bytes(SAMPLE.replace(b'X98', b'X198'))
        with self.assertRaisesRegex(ValueError, 'envelope'):
            approve(plate, gcode, 'Fixture operator', 'Fixture printer/material')

    def test_octoprint_loopback(self):
        plate, gcode = self.released()
        review = approve(plate, gcode, 'Test operator', 'Test profile')
        _, expected, data = ready_bytes(review)
        calls = []
        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass
            def send(self, value):
                body = json.dumps(value).encode()
                self.send_response(200)
                self.send_header('Content-Type','application/json')
                self.send_header('Content-Length',str(len(body)))
                self.end_headers()
                self.wfile.write(body)
            def do_GET(self):
                calls.append((self.path, self.headers.get('X-Api-Key'), None))
                states = sum(1 for path,_,_ in calls if path == '/api/job')
                current = 'Operational' if states != 2 else 'Printing'
                self.send({'state':current,'job':{'file':{'path':expected}},'progress':{'completion':42}})
            def do_POST(self):
                body = self.rfile.read(int(self.headers['content-length']))
                calls.append((self.path,self.headers.get('X-Api-Key'),body))
                self.send({'file':{'name':expected,'path':expected},'done':True,'effectivePrint':True})
        with ThreadingHTTPServer(('127.0.0.1',0),Handler) as server:
            runner=Thread(target=server.serve_forever,daemon=True)
            runner.start()
            try:
                client=OctoPrint(f'http://127.0.0.1:{server.server_port}','loopback-fixture-key')
                with self.assertRaisesRegex(ValueError,'bed is clear'):
                    list(submit(review,start=True,bed_clear=False,seconds=0,client=client))
                self.assertEqual(calls, [])
                posted=list(submit(review,start=True,bed_clear=True,seconds=5,client=client))
                self.assertEqual([x['state'] for x in posted], ['started','Printing','Stopped or finished'])
                self.assertIn(data,calls[1][2])
                self.assertIn(b'name="print"\r\n\r\ntrue', calls[1][2])
                self.assertEqual([x[0] for x in calls], ['/api/job','/api/files/local','/api/job','/api/job'])
                self.assertTrue(all(x[1]=='loopback-fixture-key' for x in calls))
                with self.assertRaisesRegex(ValueError,'already has a submission'):
                    list(submit(review,start=True,bed_clear=True,seconds=0,client=client))
            finally:
                server.shutdown()
                runner.join()
