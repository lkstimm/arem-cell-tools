"""Run from the harness directory with python -B scripts/test_stereo_workspace.py."""
import contextlib
import io
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import trimesh

from stereo_workspace import evaluate, main, HAVE_VTK

ENGINES = ["trimesh"] + (["vtk"] if HAVE_VTK else [])


def box(x, y, z, width=0.5):
    return trimesh.creation.box(extents=[width]*3).apply_translation([x,y,z])


class Visibility(unittest.TestCase):
    def setUp(self):
        self.cams = {name: dict(origin=[x,0,0], axis=[0,0,2], half_deg=40)
                     for name,x in (("left",-5), ("right",5), ("rgb",0))}
        self.clear = {"behind": box(0,0,20)}
        self.points = [[0,0,10], [0,4,10]]

    def test_simultaneous_and_per_pose(self):
        poses = {"open": self.clear,
                 "closed": {"jaw_left": box(-2.5,0,5), "jaw_right": box(2.5,2,5)}}
        for engine in ENGINES:
            r = evaluate(poses, self.cams, {k:self.points for k in poses}, engine=engine)
            self.assertEqual(r["baseline_mm"], 10)
            self.assertEqual(r["poses"]["open"]["percent"]["triple"], 100)
            blocked = r["poses"]["closed"]
            self.assertEqual(blocked["counts"], dict(left=1,right=1,rgb=2,stereo=0,triple=0))
            self.assertEqual(blocked["first_hit"]["left"], ["jaw_left",None])
            self.assertEqual(blocked["blockers"]["right"], {"jaw_right":1})

    def test_first_hit_finite_segments_and_ignore(self):
        poses = {"p": {"far": box(0,0,8), "near": box(0,0,2), "beyond": box(0,0,10.25),
                       "behind_origin": box(0,0,-1)}}
        for engine in ENGINES:
            for skip, expected in (([],{"near":1}), (["near"],{"far":1}), (["near","far"],{})):
                self.cams["rgb"]["ignore"] = skip
                row = evaluate(poses,self.cams,self.points,engine=engine)["poses"]["p"]
                self.assertEqual(row["blockers"]["rgb"], expected)
                self.assertEqual(row["counts"]["stereo"], 2)
                self.assertEqual(row["counts"]["triple"], 2-len(expected))

    def test_angular_miss_not_counted_as_blocker(self):
        self.cams["rgb"]["half_deg"] = 10
        points = self.points + [[0,0,-10]]
        row = evaluate({"p": self.clear}, self.cams, points, details=False)["poses"]["p"]
        self.assertEqual(row["outside_cone"], dict(left=1,right=1,rgb=2))
        self.assertEqual(row["blockers"]["rgb"], {})
        self.assertEqual(row["counts"]["triple"], 1)
        self.assertNotIn("visible", row)

    def test_fail_closed_on_invalid_data(self):
        poses = {"p": self.clear}
        for change in (dict(axis=[0,0,0]), dict(ignore=["typo"]), dict(ignore=["behind"]),
                       dict(half_deg=94), dict(origin=[-5,0,0])):
            cams = dict(self.cams, right={**self.cams["right"], **change})
            with self.assertRaises(ValueError):
                evaluate(poses,cams,self.points)
        for points in ([], [[0,0,0]], [[0,0,float("nan")]], {"wrong":self.points}):
            with self.assertRaises(ValueError):
                evaluate(poses,self.cams,points)
        with self.assertRaises(ValueError):
            evaluate({"p":{}},self.cams,self.points)

    def test_cli_json_and_threshold(self):
        with TemporaryDirectory(dir=Path(__file__).resolve().parents[1]) as folder:
            spec = Path(folder)/"job.json"
            box(0,0,4).export(str(spec.parent/"center.STL"), file_type="stl")
            spec.write_text(json.dumps(dict(poses={"p":"."}, cameras=self.cams, targets=self.points)))
            for threshold, exit_code in [(50,0),(51,1)]:
                out = io.StringIO()
                with patch.object(sys, "argv", ["check",str(spec),"--min-triple",str(threshold)]), \
                     contextlib.redirect_stdout(out):
                    self.assertEqual(main(), exit_code)
                self.assertEqual(json.loads(out.getvalue())["poses"]["p"]["percent"]["triple"],50)


if __name__ == "__main__":
    unittest.main()
