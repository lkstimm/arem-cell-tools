"""Public synthetic fastener review and end-to-end export regressions.

Run python -B scripts/test_fastener_gate.py to run the suite.
Use --fixture DIR to generate a disposable HOLD example in a new directory.
All PASS markers in the tests apply only to synthetic test data.
"""
import base64
import copy
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
import warnings
import zipfile

import manifold3d as md
import trimesh

if __package__:
    from . import fastener_gate as gate
else:
    import fastener_gate as gate

HERE = Path(__file__).resolve().parent
EXAMPLE = HERE.parent / "examples/fastener-plan.json"
SCREW = "HWS_clamp"
REV = "coupon-v1"
MARKER = "Metadata/fastener_review.sha256"


def write(path, data):
    path.write_text(json.dumps(data, indent=2, allow_nan=False) + "\n", encoding="utf-8")


def fixture(root):
    """A seated M2.5 socket screw under positive Z access. No helical threads."""
    root.mkdir()
    folder = root / "meshes"
    folder.mkdir()
    def cylinder(r, z0, z1, sides=96):
        return md.Manifold.cylinder(z1-z0, r, r, sides).translate([0, 0, z0])
    def save(name, solid):
        mesh = solid.to_mesh()
        part = trimesh.Trimesh(mesh.vert_properties[:, :3], mesh.tri_verts)
        if not part.is_volume:
            raise ValueError(f"{name} fixture has no closed volume")
        part.export(folder / (name + ".stl"))
    save("BUY_base", cylinder(8, -5, 0) - cylinder(1.30, -5.1, .1))
    save("coupon", cylinder(8, 0, 3.5) - cylinder(1.50, -.1, 3.6))
    bolt = cylinder(1.25, -2.5, 3.5) + cylinder(2.25, 3.5, 6)
    save(SCREW, bolt - cylinder(2 / (3 ** .5), 4.8, 6.1, 6))
    pdm = {"project": "Fastener coupon", "baseline": REV,
           "printed": [{"mesh": "coupon", "qty": 1}],
           "bought": [{"mesh": "BUY_base", "qty": 1}],
           "fasteners": [{"mesh": "HWS_*", "qty": 1}],
           "released": [], "gates": {"G1": "rework", "G2": "hold"}}
    job = {"printer": "a1mini", "settings": {"wall_loops": 4},
           "plates": [{"name": "Sample", "parts": [{"name": "coupon", "stl": "meshes/coupon.stl"}]}]}
    qa = {"states": {"installed": "meshes"}, "fastener_state": "installed", "pdm": "pdm.json",
          "contacts": [["BUY_base", "coupon", "clamp interface"], ["BUY_base", SCREW, "thread envelope"],
                       ["coupon", SCREW, "head seat"]]}
    for name, value in [("pdm", pdm), ("plates", job), ("qa", qa)]:
        write(root / (name + ".json"), value)
    shutil.copyfile(EXAMPLE, root / "plan.json")


class FastenerGate(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix="fastener-review-")
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name) / "fixture"
        fixture(self.root)
        self.meshes = self.root / "meshes"
        self.pdm = self.read("pdm")
        self.plan = self.read("plan")
        self.item = self.plan["items"][SCREW]
        self.job = self.read("plates")
        self.qa = self.read("qa")

    def read(self, stem):
        return gate.load_json(self.root / (stem + ".json"))

    def stage(self):
        for path, data in [("pdm", self.pdm), ("plan", self.plan), ("plates", self.job), ("qa", self.qa)]:
            write(self.root / (path + ".json"), data)

    def cli(self, name, *args, code=0, error=None):
        result = subprocess.run([sys.executable, "-B", str(HERE / (name + ".py")), *args],
                                text=True, capture_output=True, cwd=self.root, timeout=90)
        msg = result.stdout + result.stderr
        self.assertNotIn("Traceback", msg)
        self.assertEqual(result.returncode, code, msg)
        if error:
            self.assertRegex(msg, error)
        return msg

    def review(self, verified=True):
        self.item["joint"]["verified"] = verified
        review = gate.build(self.pdm, self.meshes, self.plan)
        self.assertEqual(review["status"], "PASS" if verified else "HOLD", review["findings"])
        self.pdm["fastener_review"] = review
        return review

    def approve_fixture(self, frozen=False):
        review = self.review()
        self.pdm.update(gates={"G1": "pass", "G2": "pass"}, released=["coupon"])
        if frozen:
            self.freeze()
            self.pdm = self.read("pdm")
        self.stage()
        return review

    def freeze(self, target=REV, **kwargs):
        self.stage()
        return self.cli("pdm_baseline", ".", target, "--summary", "Fixture", "--meshes", "meshes", **kwargs)

    def plate(self, draft=False, out="jobs", **kwargs):
        self.stage()
        return self.cli("bambu_3mf", "plates.json", out, "--pdm", "pdm.json", "--meshes", "meshes",
                        *(["--draft"] if draft else []), **kwargs)

    def export(self, out="site", source="jobs", **kwargs):
        self.stage()
        return self.cli("print_export", "plates.json", source, out, "--pdm", "pdm.json",
                        "--meshes", "meshes", **kwargs)

    def test_build_hold_and_pass_cli(self):
        args = ("build", "pdm.json", "plan.json", "--meshes", "meshes", "--out", "review.json")
        check = ("check", "pdm.json", "--meshes", "meshes")
        self.cli("fastener_gate", *args, code=2, error="HOLD")
        held = self.read("review")
        self.assertTrue(held["rows"][SCREW]["seat"]["contact"])
        self.assertIn("joint validation outstanding", held["findings"][SCREW])
        self.assertNotIn("fastener_review", self.read("pdm"))
        self.pdm["fastener_review"] = held
        self.stage()
        self.cli("fastener_gate", *check, code=2, error="HOLD")
        self.item["joint"]["verified"] = True
        self.stage()
        self.cli("fastener_gate", *args, error="PASS")
        self.pdm.update(fastener_review=self.read("review"), gates={"G1": "pass", "G2": "pass"})
        self.freeze()
        self.cli("fastener_gate", *check, "--release", error="PASS")

    def test_edited_results_stale_inputs_and_incomplete_hardware(self):
        review = self.approve_fixture()
        for row, key, value in [(review, "status", "HOLD"), (review, "findings", {"wrong": ["edited"]}),
                                (review["rows"][SCREW]["seat"], "samples", -1),
                                (review["engine"], "fastener_gate.py", "0"*64)]:
            original = row[key]
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, "edited|stale"):
                row[key] = value
                gate.enforce(self.pdm, self.meshes)
            row[key] = original
        self.pdm["printed"][0]["qty"] = 2
        with self.assertRaisesRegex(ValueError, "stale BOM"):
            gate.enforce(self.pdm, self.meshes)
        self.pdm["printed"][0]["qty"] = 1
        path = self.meshes / "BUY_base.stl"
        raw = path.read_bytes()
        path.write_bytes(b"edited" + raw[6:])
        with self.assertRaisesRegex(ValueError, "stale installed"):
            gate.enforce(self.pdm, self.meshes)
        path.write_bytes(raw)
        shutil.copyfile(path, self.meshes / "BUY_oem_screw.stl")
        with self.assertRaisesRegex(ValueError, "mesh set"):
            gate.enforce(self.pdm, self.meshes)
        with self.assertRaisesRegex(ValueError, "omitted hardware"):
            gate.build(self.pdm, self.meshes, self.plan)

    def test_hidden_and_misclassified_fasteners(self):
        self.assertIsNone(gate.enforce({"project": "solid"}, None))
        for pdm in [{}, {"bought": [{"title": "OEM screw", "mesh": "BUY_base"}]}]:
            with self.subTest(pdm=pdm), self.assertRaisesRegex(ValueError, "missing fastener_review"):
                gate.enforce(pdm, self.meshes)
        self.pdm["fasteners"][0]["qty"] = 2
        with self.assertRaisesRegex(ValueError, "quantity"):
            gate.build(self.pdm, self.meshes, self.plan)
        self.pdm["fasteners"][0]["qty"] = 1
        self.pdm["bought"].append({"mesh": SCREW, "fastener": True})
        with self.assertRaisesRegex(ValueError, "duplicate hardware"):
            gate.build(self.pdm, self.meshes, self.plan)
        self.pdm["bought"].pop()
        shutil.copyfile(self.meshes / "BUY_base.stl", self.meshes / "HWS_other.stl")
        self.pdm["fasteners"][0]["qty"] = 2
        for collection in (self.plan["stages"][0], self.plan["service"]):
            collection["present"].append("HWS_other")
        self.plan["supports"] = {"HWS_other": {"owner": SCREW, "role": "washer"}}
        with self.assertRaisesRegex(ValueError, "cannot omit"):
            gate.build(self.pdm, self.meshes, self.plan)

    def test_duplicate_inputs_and_unregistered_uppercase_file(self):
        plan = self.root / "plan.json"
        plan.write_text('{"revision": "old", "revision": "new"}', encoding="utf-8")
        self.cli("fastener_gate", "build", "pdm.json", "plan.json", "--meshes", "meshes",
                 "--out", "review.json", code=1, error="duplicate JSON key")
        self.assertFalse((self.root / "review.json").exists())
        self.stage()
        self.cli("fastener_gate", "build", "pdm.json", "plan.json", "--meshes", "meshes",
                 "--out", "pdm.json", code=1, error="separate review file")
        self.assertEqual(self.pdm, self.read("pdm"))
        shutil.copyfile(self.meshes / "BUY_base.stl", self.meshes / "BUY_oem_screw.STL")
        with self.assertRaisesRegex(ValueError, "lowercase|omitted hardware"):
            gate.build(self.pdm, self.meshes, self.plan)

    def test_cannot_remove_installed_obstacles_or_leave_a_branch_unjoined(self):
        earlier = {"id": "prepare", "pose": "Upright", "present": ["BUY_base", "coupon"]}
        self.plan["stages"].insert(0, earlier)
        step = self.plan["stages"][1]
        step["present"].remove("coupon")
        with self.assertRaisesRegex(ValueError, "obstacles removed"):
            gate.build(self.pdm, self.meshes, self.plan)
        step["present"].append("coupon")
        step.update(after=[], bench="Separate assembly jig")
        with self.assertRaisesRegex(ValueError, "branches must be joined"):
            gate.build(self.pdm, self.meshes, self.plan)

    def test_incomplete_joint_or_special_head_never_releases(self):
        self.item["joint"]["verified"] = True
        self.item["special_head"] = True
        report = gate.build(self.pdm, self.meshes, self.plan)
        self.assertIn("special head", " ".join(report["findings"][SCREW]))
        self.item["joint"].update(stock_bearing_mm2=10, bearing_review="Fixture-only test, load held constant")
        self.item["joint"]["tip_gap_mm"] = 0.1
        report = gate.build(self.pdm, self.meshes, self.plan)
        self.assertIn("insufficient tip_gap_mm", report["findings"][SCREW])
        self.assertEqual(report["status"], "HOLD")

    def test_obstruction_timing_and_service_sequence(self):
        cover = trimesh.creation.box(extents=[6, 6, 2]).apply_translation([0, 0, 15])
        cover.export(self.meshes / "cover.stl")
        self.plan["service"]["present"].append("cover")
        self.item["joint"]["verified"] = True
        with self.assertRaisesRegex(ValueError, "unaccounted"):
            gate.build(self.pdm, self.meshes, self.plan)
        self.plan["after_last"] = {"cover": "Fit protective cap after tightening"}
        blocked = gate.build(self.pdm, self.meshes, self.plan)
        self.assertEqual(blocked["status"], "HOLD")
        self.assertIn("cover", blocked["rows"][SCREW]["service"]["tool"])
        self.assertFalse(any(blocked["rows"][SCREW]["assembly"].values()))
        self.item.update(service_policy="reverse", removal_sequence="Remove the snap-on cap first")
        self.assertEqual(gate.build(self.pdm, self.meshes, self.plan)["status"], "HOLD")
        self.item["remove_before"] = ["cover"]
        self.assertEqual(gate.build(self.pdm, self.meshes, self.plan)["status"], "PASS")
        self.item["service_policy"] = "direct"
        self.item.pop("remove_before")
        self.item.pop("removal_sequence")
        self.plan.pop("after_last")
        self.plan["stages"][0]["present"].append("cover")
        report = gate.build(self.pdm, self.meshes, self.plan)
        self.assertIn("assembly blocked", " ".join(report["findings"][SCREW]))

    def test_hold_baseline_but_no_plate_or_waiver(self):
        held = self.review(verified=False)
        self.pdm["baseline"] = "previous"
        self.freeze()
        frozen = self.read(f"baselines/{REV}/pdm")
        self.assertEqual(frozen["baseline"], REV)
        self.assertEqual(frozen["fastener_review"], held)
        self.pdm = frozen
        for draft in (False, True):
            with self.subTest(draft=draft):
                self.plate(draft=draft, code=1, error="unresolved")
                self.assertFalse((self.root / "jobs").exists())
        self.export(code=1, error="unresolved")
        self.assertFalse((self.root / "site").exists())
        for changes in ({"released": ["coupon"]}, {"gates": {"G1": "pass", "G2": "pass with waivers"}}):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                gate.enforce({**self.pdm, **changes}, self.meshes)

    def test_baseline_requires_review_for_requested_revision_and_exact_bytes(self):
        self.pdm["baseline"] = "previous"
        self.freeze(code=1, error="missing fastener_review")
        self.assertFalse((self.root / "baselines").exists())
        review = self.approve_fixture()
        self.freeze("unreviewed", code=1, error="revision mismatch")
        self.assertFalse((self.root / "baselines").exists())
        self.cli("pdm_baseline", ".", REV, "--summary", "No mesh set", code=1, error="meshes")
        self.freeze()
        folder = self.root / "baselines" / REV
        archived = gate.load_json(folder / "pdm.json")
        manifest = gate.load_json(folder / "manifest.json")
        self.assertEqual(manifest["fastener_review"]["sha256"], gate.digest(review))
        self.assertEqual(manifest["fastener_review"]["count"], 1)
        self.assertEqual(archived["baselines"][-1]["fastener_review"], manifest["fastener_review"])
        for n, value in review["meshes"].items():
            self.assertEqual(manifest["files"][f"render_meshes/{n}.stl"], value)
        self.assertEqual(gate.enforce(archived, folder / "render_meshes", release=True), review)
        self.cli("pdm_baseline", ".", REV, "--summary", "Repeat", "--meshes", "meshes",
                 code=1, error="exists")
        self.assertEqual(gate.load_json(folder / "manifest.json"), manifest)

    def test_history_checks_live_and_archived_review(self):
        self.approve_fixture(frozen=True)
        self.cli("verify_history",".")
        self.pdm["fastener_review"]["plan"]["items"][SCREW]["tool_length"] += 1
        self.stage()
        self.cli("verify_history",".",code=1,error="live fastener review")
        folder = self.root / "baselines" / REV
        modified = gate.load_json(folder / "manifest.json")
        modified["fastener_review"]["count"] += 1
        write(folder / "manifest.json",modified)
        self.cli("verify_history",".",code=1,error="fastener review digest")

    def test_legacy_pairing_agrees_with_bought_base(self):
        self.cli("fastener_check","meshes",error="PASS")

    def test_ordered_service_restores_the_installed_stage(self):
        self.item["joint"]["verified"] = True
        self.item.update(service_policy="reverse",removal_sequence="Remove guard then cap")
        for i,k in enumerate(["cover", "guard"]):
            mesh = trimesh.creation.box(extents=[6, 6, 2]).apply_translation([0, 0, 15+8*i])
            mesh.export(self.meshes / (k+".stl"))
            self.plan["service"]["present"].append(k)
            self.plan["stages"].append(dict(id=k,pose="Upright",present=self.plan["service"]["present"].copy()))
        for order, expected in [(["guard","cover"],"PASS"),(["cover","guard"],"HOLD"),(["guard"],"HOLD")]:
            self.item["remove_before"] = order
            self.assertEqual(gate.build(self.pdm,self.meshes,self.plan)["status"], expected)

    def test_forged_active_record_does_not_change_frozen_approval(self):
        self.approve_fixture(frozen=True)
        self.item["joint"]["engagement_mm"] += 0.1
        new = self.review()
        self.pdm["baselines"][-1]["fastener_review"]["sha256"] = gate.digest(new)
        with self.assertRaisesRegex(ValueError, "frozen"):
            gate.enforce(self.pdm,self.meshes,release=True)
        self.plate(code=1,error="frozen")

    def test_edited_joint_inputs_and_bought_mesh_swaps(self):
        review = self.approve_fixture()
        for name in (SCREW,"BUY_base"):
            pl=copy.deepcopy(self.job["plates"][0])
            pl["parts"][0].update(mesh=name,stl=str(self.meshes / (name+".stl")))
            with self.assertRaisesRegex(ValueError, "non-printable"):
                gate.plate_proof(self.pdm,review,self.job,pl)
        review["plan"]["items"][SCREW]["joint"]["bearing_mm2"] += 1
        with self.assertRaisesRegex(ValueError, "edited"):
            gate.enforce(self.pdm,self.meshes)

    def test_revision_and_gate_approval_are_required_for_release(self):
        self.approve_fixture(frozen=True)
        self.pdm["baseline"] = "changed"
        with self.assertRaisesRegex(ValueError, "revision mismatch"):
            gate.enforce(self.pdm, self.meshes, release=True)
        self.pdm["baseline"] = REV
        for g1, g2 in [("pass", "pass with waivers"), ("rework", "pass"), ("pass", "hold")]:
            self.pdm["gates"] = [{"id": "G1", "status": g1}, {"id": "G2", "status": g2}]
            with self.subTest(g1=g1, g2=g2), self.assertRaisesRegex(ValueError, "approval"):
                gate.enforce(self.pdm, self.meshes, release=True)

    def test_missing_review_stops_both_plate_modes_and_export(self):
        self.pdm.pop("fasteners")  # The hardware mesh must still trigger the gate.
        self.pdm.update(gates={"G1": "pass", "G2": "pass"}, released=["coupon"])
        for draft in (False, True):
            with self.subTest(draft=draft):
                self.plate(draft=draft, code=1, error="missing fastener_review")
                self.assertFalse((self.root / "jobs").exists())
        self.export(code=1, error="missing fastener_review")
        self.assertFalse((self.root / "site").exists())

    def test_final_qa_requires_a_review_and_checks_the_chosen_state(self):
        self.cli("final_qa", "qa.json", "--json", "missing.json", code=1, error="missing fastener_review")
        self.assertEqual(self.read("missing")["fastener_review"]["status"], "FAIL")
        review = self.approve_fixture()
        self.cli("final_qa", "qa.json", "--json", "pass.json")
        self.assertEqual(self.read("pass")["fastener_review"]["sha256"], gate.digest(review))
        self.qa.pop("pdm")
        self.qa["fastener_state"] = "nonexistent"
        self.stage()
        self.cli("final_qa", "qa.json", "--pdm", "pdm.json", code=1, error="fastener_state")
        self.qa["fastener_state"] = "installed"
        self.qa["states"]["incomplete"] = "other"
        (self.root / "other").mkdir()
        shutil.copyfile(self.meshes / "BUY_base.stl", self.root / "other/BUY_base.stl")
        self.stage()
        self.cli("final_qa", "qa.json", "--pdm", "pdm.json", code=1, error="changes between states")

    def test_release_binds_to_the_last_matching_baseline(self):
        self.approve_fixture()
        self.plate(code=1, error="frozen")
        self.assertFalse((self.root / "jobs").exists())
        self.plate(draft=True, out="draft")
        self.export(source="draft", out="preview")
        self.assertTrue(self.read("preview/print/manifest")["release"]["status"].startswith("DRAFT"))
        self.freeze()
        self.pdm = self.read("pdm")
        self.plate()
        good = self.pdm["baselines"][-1]
        for edit in [{"sha256": "f"*64}, {"count": 2}, {"status": "HOLD"}]:
            last = copy.deepcopy(good)
            last["fastener_review"].update(edit)
            self.pdm["baselines"] = [last]
            with self.subTest(edit=edit), self.assertRaisesRegex(ValueError, "frozen"):
                gate.enforce(self.pdm, self.meshes, release=True)
        self.pdm["baselines"] = [good, {**good, "version": "another-revision"}]
        self.export(code=1, error="frozen")
        self.assertFalse((self.root / "site").exists())

    def test_plate_and_site_round_trip_both_modes(self):
        review = self.approve_fixture(frozen=True)
        for draft in (False, True):
            name = "draft" if draft else "production"
            with self.subTest(draft=draft):
                self.plate(draft=draft, out=name)
                self.export(source=name, out=name+"-site")
                manifest = self.read(name+"-site/print/manifest")
                release = manifest["release"]
                self.assertEqual(release["fastener_review_sha256"], gate.digest(review))
                self.assertEqual(release["status"].split()[0], "DRAFT" if draft else "RELEASED")
                record, = manifest["plates"]
                self.assertIs(record["draft"], draft)
                package = self.root / name / record["decoded_name"]
                with zipfile.ZipFile(package) as archive:
                    self.assertEqual(archive.namelist().count(MARKER), 1)
                encoded = (self.root / (name+"-site") / record["file"]).read_bytes()
                self.assertEqual(base64.b64decode(encoded), package.read_bytes())
                self.assertEqual(record["sha256"], hashlib.sha256(package.read_bytes()).hexdigest())

    def test_changed_job_and_unreviewed_print_source_block_export(self):
        self.approve_fixture(frozen=True)
        self.plate()
        self.job["settings"]["wall_loops"] = 6
        self.export(code=1, error="proof|package")
        self.assertFalse((self.root / "site").exists())
        self.job["plates"][0]["parts"][0]["stl"] = "meshes/BUY_base.stl"
        self.plate(draft=True, out="bad", code=1, error="source changed|not reviewed")
        self.assertFalse((self.root / "bad").exists())

    def test_renamed_draft_cannot_be_released(self):
        self.approve_fixture(frozen=True)
        self.plate(draft=True)
        f, = (self.root / "jobs").glob("*.3mf")
        self.assertTrue(f.name.startswith("DRAFT_NOT_RELEASED_"))
        f.rename(f.with_name(f.name[len("DRAFT_NOT_RELEASED_"):]))
        self.export(code=1, error="proof|package|draft")
        self.assertFalse((self.root / "site").exists())

    def test_duplicate_and_orphaned_3mf_proof_are_rejected(self):
        review = self.approve_fixture()
        self.plate(draft=True)
        f, = (self.root / "jobs").glob("*.3mf")
        with self.assertRaisesRegex(ValueError, "missing from PDM"):
            gate.verify_package(f.read_bytes(), None, draft=True)
        # A duplicate archive entry is ambiguous even when it contains identical bytes.
        with warnings.catch_warnings():
            warnings.filterwarnings("ignore", message="Duplicate name.*", category=UserWarning)
            with zipfile.ZipFile(f, "a") as z:
                name = "3D/3dmodel.model"
                z.writestr(name, z.read(name))
        self.assertEqual(review["status"], "PASS")
        self.export(code=1, error="duplicate 3MF member")
        self.assertFalse((self.root / "site").exists())

    def test_edited_or_missing_package_members_block_site_generation(self):
        self.approve_fixture(frozen=True)
        self.plate()
        f, = (self.root / "jobs").glob("*.3mf")
        with zipfile.ZipFile(f) as z:
            members = {n: z.read(n) for n in z.namelist()}
        for name in ("3D/3dmodel.model", "Metadata/model_settings.config", MARKER):
            with self.subTest(member=name):
                edited = dict(members)
                if name == MARKER:
                    del edited[name]
                else:
                    edited[name] += b"\n<!-- stale content -->"
                with zipfile.ZipFile(f, "w") as archive:
                    for member, data in edited.items():
                        archive.writestr(member, data)
                self.export(code=1, error="proof|package|3MF")
                self.assertFalse((self.root / "site").exists())


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "--fixture":
        fixture(Path(sys.argv[2]))
    else:
        unittest.main()
