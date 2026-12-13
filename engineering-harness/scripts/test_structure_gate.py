"""Synthetic gate regressions. Run python -B scripts/test_structure_gate.py.

All generated files live in disposable fixture directories beside this test.
No project snapshots or real plates are required.
"""
import copy
import hashlib
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

if __package__:
    from . import structure_gate as gate
else:
    import structure_gate as gate

HERE = Path(__file__).resolve().parent


class StructuralGate(unittest.TestCase):
    def setUp(self):
        fixture = tempfile.TemporaryDirectory(dir=HERE)
        self.addCleanup(fixture.cleanup)
        self.root = Path(fixture.name)
        self.meshes = self.root / "meshes"
        self.meshes.mkdir()
        self.stl = self.meshes / "frame.stl"
        self.stl.write_bytes(b"fixture frame")
        digest = hashlib.sha256(self.stl.read_bytes()).hexdigest()
        self.frame = dict(sha256=digest, all_connected=True,
                          paths={"brace": dict(connected=True, gap_mm=0)})
        self.stiff = dict(sha256=digest, validated=True,
                          cases=[dict(name="cantilever", ok=True, load_N=2, deflection_mm=.1)],
                          fea=[dict(pitch_mm=2, load_cases={"grip": dict(deflection_mm=.1)})])
        self.trial = dict(watertight=True, bodies=1, bed_contact_mm2=8, support_mm2=0,
                          fits={"a1mini": True})
        self.part = dict(sha256=digest, trials={"-Z": self.trial}, lowest_support_candidate="-Z",
                         support_removal={"validated": True}, print_in_place={"validated": True})
        self.fdm = dict(gate="PASS", parts={"frame": self.part})
        self.review = dict(mesh="frame", structure=self.frame, stiffness=self.stiff, fdm=self.fdm)
        self.pdm = dict(project="Arm", load_bearing=True, structural_review=self.review,
                        gates={"G1":"pass", "G2":"pass"}, released=["frame"], printed=[dict(mesh="frame")])
        self.job = dict(plates=[dict(name="Test", parts=[dict(name="frame", stl=str(self.stl))])])

    def hold(self):
        self.pdm.update(gates={"G1":"rework", "G2":"hold"}, released=[])

    def verify(self, release=False):
        return gate.enforce(self.pdm, self.meshes, release=release)

    def command(self, name, *args, ok=False):
        (self.root / "pdm.json").write_text(json.dumps(self.pdm))
        (self.root / "plates.json").write_text(json.dumps(self.job))
        result = subprocess.run([sys.executable, "-B", str(HERE / name), *args],
                                text=True, capture_output=True, cwd=self.root)
        if ok:
            self.assertEqual(result.returncode, 0, result.stderr)
        else:
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("structural review", result.stderr)
        return result

    def test_explicit_and_implicit_scope(self):
        self.assertEqual(gate.enforce({"project":"Nonstructural"}, None)["status"], "N/A")
        for marker in ({"structural_profile":"redundant"}, {"load_bearing": True},
                       {"printed":[{"load_bearing":True}]}, {"structural_review":None}):
            with self.subTest(marker=marker), self.assertRaisesRegex(ValueError, "structural_review"):
                gate.enforce(marker, self.meshes)

    def test_complete_project_and_gate_record_forms(self):
        self.assertEqual(self.verify(True)["status"], "PASS")
        self.pdm["gates"] = [{"id":k,"status":"pass"} for k in ("G1","G2")]
        self.assertEqual(self.verify(True)["status"], "PASS")
        self.pdm["gates"].append({"id":"G1"})
        with self.assertRaisesRegex(ValueError, "duplicate gate"):
            self.verify()

    def test_missing_stale_or_invalid_not_even_archivable(self):
        self.hold()
        for key in ("structure","stiffness","fdm"):
            with self.subTest(key=key):
                original = self.review.pop(key)
                with self.assertRaises(ValueError):
                    self.verify()
                self.review[key] = original
                row = original if key != "fdm" else self.part
                digest = row["sha256"]
                row["sha256"] = "0"*64
                with self.assertRaisesRegex(ValueError, "stale"):
                    self.verify()
                row["sha256"] = digest
        self.stl.write_bytes(b"revised")
        with self.assertRaisesRegex(ValueError, "stale"):
            self.verify()

    def test_hold_archive_but_no_pass_or_waiver(self):
        self.frame["paths"]["brace"].update(connected=False, gap_mm=.4)
        self.frame["all_connected"] = False
        for g1,g2 in [("pass","hold"), ("rework","pass"), ("pass","pass"),
                      ("pass with waivers","hold"), ("rework","pass with waivers")]:
            self.pdm.update(gates={"G1":g1, "G2":g2}, released=[])
            with self.subTest(gates=self.pdm["gates"]), self.assertRaises(ValueError):
                self.verify()
        self.hold()
        self.assertEqual(self.verify()["status"], "HOLD")
        with self.assertRaises(ValueError):
            self.verify(True)
        self.pdm["released"] = ["frame"]
        with self.assertRaises(ValueError):
            self.verify()

    def test_single_defect_blocks_release(self):
        for row,key,value in [
            (self.stiff,"validated",False), (self.stiff["cases"][0],"ok",False),
            (self.stiff["fea"][0],"load_cases",{}), (self.stiff["fea"][0],"pitch_mm",0),
            (self.frame["paths"]["brace"],"gap_mm",.4), (self.frame,"all_connected",False),
            (self.frame["paths"]["brace"],"connected","true"), (self.fdm,"gate","HOLD"),
            (self.part,"lowest_support_candidate","+Y"), (self.trial,"watertight",False),
            (self.trial,"bed_contact_mm2",0), (self.trial,"support_mm2",float("nan")),
            (self.part["support_removal"],"validated",False),
            (self.part["print_in_place"],"validated",False), (self.trial,"fits",{"a1mini":False}),
            (self.pdm["gates"],"G2","pass with waivers")]:
            with self.subTest(field=key):
                before = row[key]
                row[key] = value
                with self.assertRaises(ValueError):
                    self.verify(True)
                row[key] = before

    def test_engineer_defined_coverage_and_duplicate_entries(self):
        for req in (dict(min_loads=2), dict(loads=["twist"]), dict(min_cases=2), dict(min_pitches=2),
                    dict(min_paths=2), dict(paths=["missing"]), dict(orientations=["+Y"])):
            self.review["requirements"] = req
            with self.subTest(req=req), self.assertRaises(ValueError):
                self.verify()
        self.review.pop("requirements")
        for group in ("cases","fea"):
            self.stiff[group] *= 2
            with self.assertRaises(ValueError):
                self.verify()
            self.stiff[group].pop()

    def test_grouped_bom_and_print_master_hash(self):
        self.pdm["printed"][0]["mesh"] = "frame, pin"
        with self.assertRaisesRegex(ValueError, "BOM"):
            self.verify()
        (self.meshes / "pin.stl").write_bytes(self.stl.read_bytes())
        self.fdm["parts"]["pin"] = copy.deepcopy(self.part)
        (self.root / "masters").mkdir()
        assembly = self.root / "masters" / "set.stl"
        assembly.write_bytes(self.stl.read_bytes())
        master = copy.deepcopy(self.part)
        master["trials"]["-Z"]["bodies"] = 2
        master.update(min_interbody_gap_mm=.4)
        self.fdm["masters"] = {"set":master}
        self.assertEqual(len(self.verify()["verified_stl"]), 3)
        assembly.write_bytes(b"changed")
        with self.assertRaisesRegex(ValueError, "stale"):
            self.verify()

    def test_stale_individual_simulation_or_inconsistent_release_summary(self):
        grid = self.stiff["fea"][0]
        grid["sha256"] = "0"*64
        with self.assertRaisesRegex(ValueError, "stale FEA grid"):
            self.verify()
        grid["sha256"] = self.stiff["sha256"]
        self.stiff["engineering_status"] = "HOLD"
        with self.assertRaises(ValueError):
            self.verify()
        self.stiff["engineering_status"] = "PASS"
        self.fdm["support_removal"] = {"validated": False}
        with self.assertRaises(ValueError):
            self.verify()

    def test_redundant_profile_requires_explicit_paths(self):
        self.pdm["structural_profile"] = "redundant"
        with self.assertRaisesRegex(ValueError, "load paths"):
            self.verify()

    def test_sites_and_baselines_reject_before_writing(self):
        self.stiff["validated"] = False
        self.command("pdm_baseline.py", ".", "test", "--summary", "invalid", "--meshes", "meshes")
        self.assertFalse((self.root / "baselines").exists())
        self.command("print_export.py", "plates.json", "jobs", "site", "--pdm", "pdm.json")
        self.assertFalse((self.root / "site").exists())

    @unittest.skipUnless(importlib.util.find_spec("trimesh"), "CAD interpreter required")
    def test_3mf_and_print_release(self):
        import trimesh
        self.stiff["validated"] = False
        self.command("bambu_3mf.py", "plates.json", "jobs", "--pdm", "pdm.json")
        self.assertFalse((self.root / "jobs").exists())
        trimesh.creation.box(extents=[10,10,10]).export(self.stl)
        self.stiff["validated"] = True
        for row in (self.stiff, self.frame, self.part):
            row["sha256"] = hashlib.sha256(self.stl.read_bytes()).hexdigest()
        self.command("bambu_3mf.py", "plates.json", "jobs", "--pdm", "pdm.json", ok=True)
        args = ("print_export.py", "plates.json", "jobs", "site", "--pdm", "pdm.json")
        self.command(*args, ok=True)
        manifest = json.loads((self.root / "site/print/manifest.json").read_text())
        self.assertEqual(manifest["release"]["status"], "RELEASED")
        self.job["plates"][0]["parts"][0]["qty"] = 2
        self.command(*args)
        self.job["plates"][0]["parts"][0].update(rx=90)
        self.command("bambu_3mf.py", "plates.json", "other", "--pdm", "pdm.json")


if __name__ == "__main__":
    unittest.main()
