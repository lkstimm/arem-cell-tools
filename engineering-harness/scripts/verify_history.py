#!/usr/bin/env python3
"""Read-only audit of a pdm_baseline.py project.

Use --external "source name" once per imported parent. Relative paths in a
manifest are rooted at its frozen snapshot. Integrity is checked against the
local records, without claiming external authentication or physical release.
"""
import argparse
import hashlib
import json
from pathlib import Path


def digest(path):
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024*1024), b""):
            h.update(chunk)
    return h.hexdigest()


def read(path):
    if path.is_symlink() or not path.is_file():
        raise ValueError(f"missing or linked metadata file {path}")
    obj = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(obj, dict):
        raise ValueError(f"{path} requires a JSON object")
    return obj


def finding_map(snapshot):
    records = {}
    for item in snapshot.get("findings", []):
        key = item["id"]
        if not isinstance(key, str) or not key or key in records:
            raise ValueError(f"invalid or duplicate finding {key}")
        records[key] = item
    return records


def verify(project, external=()):
    root = Path(project).resolve()
    store = root/"baselines"
    external = set(external)
    errors, nodes = [], []
    seen, previous, closed = set(), {}, {}
    total = 0
    try:
        pdm = read(root/"pdm.json")
        entries = pdm["baselines"]
        if not isinstance(entries, list) or not entries or store.is_symlink():
            raise ValueError("empty history or linked baseline store")
        versions = [row["version"] for row in entries]
        if len(set(versions)) != len(versions):
            errors.append("duplicate version")
        if external.intersection(versions):
            errors.append("external parent shadows a local baseline")
        if pdm["baseline"] != versions[-1]:
            errors.append("active baseline is not the final history entry")
        for extra in store.glob("*/manifest.json"):
            if extra.parent.name not in versions:
                errors.append(f"unlisted baseline {extra.parent.name}")
        for i, row in enumerate(entries):
            v = row["version"]
            if not isinstance(v,str) or not v or Path(v).name != v or v in (".",".."):
                raise ValueError(f"invalid version {v!r}")
            folder = store/v
            if folder.is_symlink():
                raise ValueError(f"{v}: linked snapshot directory")
            manifest = read(folder/"manifest.json")
            frozen = read(folder/"pdm.json")
            for key in ("version","parent","summary","closes"):
                if key not in row or key not in manifest or row[key] != manifest[key]:
                    errors.append(f"{v}: manifest differs from history in {key}")
            if frozen.get("baseline") != v or frozen.get("baselines") != entries[:i+1]:
                errors.append(f"{v}: frozen history prefix or version differs")
            parent = row["parent"]
            if parent is not None and parent not in seen and parent not in external:
                errors.append(f"{v}: unknown or forward parent {parent}")
            deps = frozen.get("dependencies", {})
            if not isinstance(deps, dict):
                raise ValueError(f"{v}: dependencies must be a mapping")
            for label, name in deps.items():
                if name not in seen:
                    errors.append(f"{v}: dependency {label} does not precede this snapshot ({name})")
            files = manifest["files"]
            if not isinstance(files,dict) or "pdm.json" not in files:
                raise ValueError(f"{v}: incomplete file manifest")
            review=frozen.get("fastener_review")
            if review is not None or "fastener_review" in row or "fastener_review" in manifest:
                if not isinstance(review,dict) or review.get("plan",{}).get("revision")!=v:
                    raise ValueError(f"{v}: missing or mismatched frozen fastener review")
                raw=json.dumps(review,sort_keys=True,allow_nan=False,separators=(',',':')).encode()
                record=dict(sha256=hashlib.sha256(raw).hexdigest(),
                            status=review["status"],count=len(review["rows"]))
                if record!=row.get("fastener_review") or record!=manifest.get("fastener_review"):
                    errors.append(f"{v}: fastener review digest, count or status mismatch")
                meshes={Path(k).stem:h for k,h in files.items() if k.startswith("render_meshes/") and k.endswith(".stl")}
                if not meshes or meshes!=review["meshes"]:
                    errors.append(f"{v}: frozen mesh set differs from fastener review")
            for relative, expected in files.items():
                path = folder / relative
                if (Path(relative).is_absolute() or ".." in Path(relative).parts
                        or not path.resolve().is_relative_to(folder)
                        or path.resolve()!=path or not path.is_file()):
                    errors.append(f"{v}: missing or unsafe file {relative}")
                    continue
                total += 1
                if digest(path) != expected:
                    errors.append(f"{v}: SHA-256 mismatch for {relative}")
            now = finding_map(frozen)
            if not isinstance(row["closes"],list):
                raise ValueError(f"{v}: closes must be a list")
            for key in row["closes"]:
                if key not in previous or key in closed or previous[key]["status"].startswith(("fixed in ","resolved in ")):
                    errors.append(f"{v}: invalid closure of {key}, expected earlier unresolved finding")
                closed[key] = v
            for key in previous.keys()-now.keys():
                errors.append(f"{v}: finding {key} disappeared")
            for key, finding in now.items():
                origin = previous[key]["found"] if key in previous else v
                if finding["found"] != origin:
                    errors.append(f"{v}: incorrect origin of {key}, expected {origin}")
                status = finding["status"]
                if key in closed:
                    if status != "fixed in "+closed[key]:
                        errors.append(f"{v}: incorrect closure status for {key}")
                elif status.startswith("fixed in ") or (status.startswith("resolved in ")
                        and status != "resolved in "+origin):
                    errors.append(f"{v}: resolution of {key} has no matching closure")
            nodes.append(dict(version=v, parent=parent, dependencies=deps, closes=row["closes"],
                              files=len(files), manifest_sha256=digest(folder/"manifest.json")))
            seen.add(v)
            previous = now
        if pdm.get("fastener_review") != frozen.get("fastener_review"):
            errors.append("live fastener review differs from newest snapshot")
        current = finding_map(pdm)
        for key in current.keys() | previous.keys():
            if key not in current or key not in previous or any(
                    current[key][k] != previous[key][k] for k in ("found","status")):
                errors.append(f"live finding {key} differs from newest snapshot")
        if pdm.get("dependencies",{}) != frozen.get("dependencies",{}):
            errors.append("live dependencies differ from newest snapshot")
    except (OSError,ValueError,TypeError,KeyError,AttributeError,RuntimeError) as err:
        errors.append(str(err))
    return {"pass":not errors,"baseline_count":len(nodes),"files_checked":total,
            "findings":len(previous),"closed":closed,"external":sorted(external),
            "nodes":nodes,"errors":errors}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project",type=Path)
    parser.add_argument("--external",action="append",default=[])
    parser.add_argument("--json",type=Path)
    args = parser.parse_args()
    result = verify(args.project,args.external)
    if args.json:
        out = args.json.resolve()
        project = args.project.resolve()
        if out == project/"pdm.json" or out.is_relative_to(project/"baselines"):
            parser.error("report must be outside frozen snapshots and the PDM index")
        out.write_text(json.dumps(result,indent=2,ensure_ascii=False)+"\n")
    print("PASS" if result["pass"] else "FAIL",result["baseline_count"],"baselines,",
          result["files_checked"],"files,",result["findings"],"findings")
    for error in result["errors"]:
        print(error)
    return int(not result["pass"])


if __name__=="__main__":
    raise SystemExit(main())
