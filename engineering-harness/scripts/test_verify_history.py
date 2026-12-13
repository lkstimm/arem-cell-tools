"""Synthetic, disposable PDM snapshots. Run with python -B scripts/test_verify_history.py."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from verify_history import verify, digest


class Audit(unittest.TestCase):
    def setUp(self):
        fixture=TemporaryDirectory(dir=Path(__file__).resolve().parents[1])
        self.addCleanup(fixture.cleanup)
        self.root=Path(fixture.name)
        self.build()

    def build(self, *, closure="F", status="fixed in B", dependency="A", corrupt_prefix=False):
        entries=[]
        for version,parent in (("A","outside"),("B","A")):
            folder=self.root/"baselines"/version
            folder.mkdir(parents=True,exist_ok=True)
            row=dict(version=version,parent=parent,summary=version,closes=[] if version=="A" else [closure])
            entries.append(row)
            pdm=dict(baseline=version,baselines=entries,findings=[
                dict(id="F",found="A",status="open" if version=="A" else status)])
            if version=="B":
                pdm["dependencies"]={"source":dependency}
            (self.root/"pdm.json").write_text(json.dumps(pdm))
            if version=="B" and corrupt_prefix:
                pdm["baselines"][0]["summary"]="tampered"
            path=folder/"pdm.json"
            path.write_text(json.dumps(pdm))
            (folder/"manifest.json").write_text(json.dumps(dict(row,files={"pdm.json":digest(path)})))

    def check(self,word=None):
        report=verify(self.root,["outside"])
        self.assertEqual(report["pass"],word is None,report)
        if word:
            self.assertIn(word," ".join(report["errors"]))

    def test_valid(self):
        self.check()

    def test_damaged_payload(self):
        with (self.root/"baselines/A/pdm.json").open("a") as out:
            out.write(" ")
        self.check("SHA-256")

    def test_orphan(self):
        self.assertIn("parent"," ".join(verify(self.root)["errors"]))

    def test_bad_close(self):
        self.build(closure="unknown")
        self.check("invalid closure")

    def test_bad_status(self):
        self.build(status="open")
        self.check("incorrect closure status")

    def test_forward_dependency(self):
        self.build(dependency="B")
        self.check("dependency")

    def test_rewritten_history(self):
        self.build(corrupt_prefix=True)
        self.check("history prefix")


if __name__=="__main__":
    unittest.main()
