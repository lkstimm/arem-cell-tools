#!/usr/bin/env python3
"""Print export interface for the PDM artifact: a print operator can follow print/HOW_TO_PRINT.md and print/manifest.json to check the release, retrieve the 3MF, and review it in Bambu Studio.

print_export.py plates.json BAMBU_DIR SITE_DIR --pdm pdm.json [--skill templates/HOW_TO_PRINT.template.md] [--preview plates.png]
- every plate .3mf from bambu_3mf.py -> SITE/print/<name>.3mf.b64.txt (artifacts cannot serve .3mf) + sha256
- manifest.json: baseline, printer, material, defaults, per-object settings, release status (DRAFT unless G2 passed
  and the parts are released in pdm.json), after-print reporting (as-built register), links to manual + parts list
- the skill file is copied as SITE/print/HOW_TO_PRINT.md; edit project names in it, never the release rule
Run it after every bambu_3mf.py export and republish the artifact (always, also for drafts)."""
import argparse, json, os, base64, hashlib, shutil
if __package__:
    from . import structure_gate, fastener_gate
    from .pdm_baseline import gate_statuses, print_gate_passed
else:
    import structure_gate, fastener_gate
    from pdm_baseline import gate_statuses, print_gate_passed

def main():
    a = argparse.ArgumentParser(); a.add_argument('plates'); a.add_argument('bambu'); a.add_argument('site'); a.add_argument('--pdm', required=True)
    a.add_argument('--meshes', help='installed structural review STL directory')
    a.add_argument('--skill', default=os.path.join(os.path.dirname(__file__), '..', 'templates', 'HOW_TO_PRINT.template.md')); a.add_argument('--preview'); A = a.parse_args()
    with open(A.plates) as stream:
        P = json.load(stream)
    pdm = fastener_gate.load_json(A.pdm)
    try:
        root = structure_gate.mesh_directory(pdm, A.pdm, A.meshes)
        check = structure_gate.enforce(pdm, root)
        hardware = fastener_gate.enforce(pdm, root, plate=True,pdm_file=A.pdm)
    except (ValueError, OSError) as exc:
        raise SystemExit(f'FAIL print export: {exc}')
    g2 = gate_statuses(pdm).get('G2', 'open')
    files = []
    for pl in P['plates']:
        base = pl['name'].replace(' ', '_') + f"_{pl.get('printer', P.get('printer', 'a1mini'))}.3mf"
        candidates = [os.path.join(A.bambu, name) for name in (base, 'DRAFT_NOT_RELEASED_' + base)]
        matches = [path for path in candidates if os.path.isfile(path)]
        if len(matches) != 1:
            raise SystemExit(f'expected exactly one draft or released 3MF for {pl["name"]} in {A.bambu}')
        fn = os.path.basename(matches[0])
        with open(matches[0], 'rb') as stream:
            raw = stream.read()
        try:
            hardware_proof = fastener_gate.plate_proof(pdm,hardware,P,pl)
            fastener_gate.verify_package(raw,hardware_proof,draft=fn.startswith('DRAFT_NOT_RELEASED_'))
            if hardware and not fn.startswith('DRAFT_NOT_RELEASED_'):
                fastener_gate.enforce(pdm,root,release=True,plate=True,pdm_file=A.pdm)
                if gate_statuses(pdm).get('G1') != 'pass' or g2 != 'pass':
                    raise ValueError('unapproved fastener release')
                if not {q['name'] for q in pl['parts']} <= set(pdm.get('released', [])):
                    raise ValueError('unreleased part in package')
        except (ValueError, OSError) as exc:
            raise SystemExit(f'FAIL print export: {exc}')
        if not fn.startswith('DRAFT_NOT_RELEASED_'):
            try:
                proof = structure_gate.plate_proof(pdm, check, P, pl)
                structure_gate.verify_3mf(raw, proof)
            except (ValueError, OSError) as exc:
                raise SystemExit(f'FAIL print export: {exc}')
        files.append(dict(plate=pl['name'], file=f'print/{fn}.b64.txt', decoded_name=fn, sha256=hashlib.sha256(raw).hexdigest(), bytes=len(raw),
                          draft=fn.startswith('DRAFT_NOT_RELEASED_'), printer=pl.get('printer', P.get('printer')), settings=pl.get('settings', {}), parts=[dict(name=q['name'], qty=q.get('qty', 1), per_object_settings=q.get('settings', {})) for q in pl['parts']]))
    part_names = {part['name'] for plate in files for part in plate['parts']}
    released_parts = set(pdm.get('released', []))
    released = bool(part_names) and print_gate_passed(g2) and part_names <= released_parts and all(not plate['draft'] for plate in files)
    man = dict(project=pdm.get('project', ''), baseline=pdm.get('baseline'), printer=P.get('printer'), defaults=P.get('settings', {}),
               release=dict(status='RELEASED' if released else 'DRAFT - nicht freigegeben', gate_G2=g2,
                            rule='Only print when status starts with RELEASED, or the owner explicitly releases this plate for a test print.'),
               plates=files, after_print='Report part number + revision, qty, date, printer, material and issues to the owner: printed parts go into the as-built register and are frozen.',
               skill='print/HOW_TO_PRINT.md', parts_list='pdm.json', assembly=(pdm.get('assembly_doc') or {}).get('file'))
    if hardware:
        man["release"]["fastener_review_sha256"] = fastener_gate.digest(hardware)
    if check["status"] != "N/A":
        man["release"]["rule"] = "Druck nur bei RELEASED und bestandener Struktur- und Druckprüfung."
    os.makedirs(os.path.join(A.site, 'print'), exist_ok=True)
    for plate in files:
        with open(os.path.join(A.bambu, plate["decoded_name"]), 'rb') as stream:
            raw = stream.read()
        if hashlib.sha256(raw).hexdigest() != plate["sha256"]:
            raise SystemExit("3MF changed during print export")
        with open(os.path.join(A.site, plate["file"]), "w") as stream:
            stream.write(base64.b64encode(raw).decode())
    json.dump(man, open(os.path.join(A.site, 'print', 'manifest.json'), 'w'), indent=1, ensure_ascii=False)
    shutil.copy(A.skill, os.path.join(A.site, 'print', 'HOW_TO_PRINT.md'))
    if A.preview: shutil.copy(A.preview, os.path.join(A.site, 'print', os.path.basename(A.preview)))
    print(f"print export: {len(files)} plates, status {man['release']['status']}")
if __name__ == '__main__': main()
