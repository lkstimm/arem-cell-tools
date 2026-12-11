#!/usr/bin/env python3
"""Stage a frozen PDM baseline and write its exact source-file checksums."""

import argparse
import base64
from datetime import date
import hashlib
import json
from pathlib import Path
import re
import shutil
import struct
import tempfile

VERSION = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,63}")


def put_json(path, value):
    data = json.dumps(value, ensure_ascii=False, indent=2) + "\n"
    with tempfile.TemporaryDirectory(prefix=".json-", dir=path.parent) as directory:
        staged = Path(directory) / path.name
        staged.write_text(data, encoding="utf-8")
        staged.replace(path)


def checksum(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def freeze(project, document, entry, model, checks=None):
    """Build the immutable folder from a PDM snapshot and its matching binary model."""
    version = entry["version"]
    if not VERSION.fullmatch(version):
        raise ValueError(f"Invalid baseline name: {version}")
    target = project / "baselines" / version
    if target.exists():
        raise FileExistsError(f"Baseline {version} already exists. Choose a new version.")
    if document.get("baseline") != version:
        raise ValueError("The document must name the baseline being frozen.")
    if not model.is_file() or model.suffix.lower() != ".glb":
        raise ValueError("Provide the binary .glb for this baseline.")
    with model.open("rb") as stream:
        header = stream.read(12)
    if len(header) != 12 or struct.unpack("<4sII", header) != (b"glTF", 2, model.stat().st_size):
        raise ValueError("The model must be a complete binary glTF 2.0 file.")
    target.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".staged-", dir=target.parent) as temp:
        stage = Path(temp) / version
        stage.mkdir()
        shutil.copyfile(model, stage / "model.glb")
        (stage / "model_glb_b64.txt").write_text(base64.b64encode(model.read_bytes()).decode("ascii"), encoding="ascii")
        put_json(stage / "pdm.json", document)
        if checks is not None:
            shutil.copyfile(checks, stage / "checks.json")
        put_json(stage / "manifest.json", {**entry, "files": {
            path.name: checksum(path) for path in sorted(stage.iterdir())
        }})
        stage.rename(target)
    return target


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project", type=Path)
    parser.add_argument("version")
    parser.add_argument("--model", type=Path, required=True)
    parser.add_argument("--checks", type=Path)
    parser.add_argument("--summary", required=True)
    parser.add_argument("--parent")
    parser.add_argument("--closes", default="")
    args = parser.parse_args()
    root = args.project.resolve()
    data_file = root / "pdm.json"
    document = json.loads(data_file.read_text(encoding="utf-8"))
    history = document.setdefault("baselines", [])
    if args.parent and args.parent not in {record["version"] for record in history}:
        parser.error("--parent must name an existing baseline")
    entry = {
        "version": args.version, "date": date.today().isoformat(), "parent": args.parent,
        "summary": args.summary, "closes": [token for token in args.closes.split(",") if token],
        "harness_version": document.get("harness_version"),
        "gates": {gate["id"]: gate.get("status", "open") for gate in document.get("gates", [])},
    }
    history.append(entry)
    document["baseline"] = args.version
    for finding in document.get("findings", []):
        if finding.get("id") in entry["closes"]:
            finding["status"] = f"fixed in {args.version}"
    target = freeze(root, document, entry, args.model, args.checks)
    put_json(data_file, document)
    print(f"Frozen {target}")


if __name__ == "__main__":
    main()
