#!/usr/bin/env python3
"""IKEA-style assembly instructions (PDF) from the world-frame meshes, the part-number registry and the GENERATED
parts list (bom_from_model.py). Parts list, hardware sheet and callouts all read the same pdm.json lines.

Use: write a steps script like templates/assembly_steps.example.py:
    import assembly_pdf as A; from matplotlib.backends.backend_pdf import PdfPages
    P = json.load(open('pdm.json')); A.use_bom(P)
    with PdfPages(DOC) as pdf:
        A.parts_list(pdf, P); A.hardware_sheet(pdf, P)
        A.page(pdf, 1, "title", new, context, insert_direction_or_dict, off=25, view=(25,-60), tools=[...], note="...",
               per=5, variants={'mono_L': ['color', ...]}, focus=25)
    A.write_manifest('ikea/manifest.json', P['baseline'], DOC)   # sync_check.py needs it
Every mesh of the baseline must be NEW on some page (repeated steps list their variants); sync_check.py fails otherwise.
focus=<mm> crops the context to the new parts (use for small parts on a big plate); new parts are always drawn on top.
Standard parts are magenta. Review every page visually (rasterise with pdftoppm) before handing it out.
"""
import glob, os, fnmatch, json, collections
import numpy as np, trimesh, matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages
from mpl_toolkits.mplot3d.art3d import Poly3DCollection
import part_ids as PI
M = {}
for f in glob.glob('mesh/*.stl'):
    n = os.path.basename(f)[:-4]
    if '@' in n: continue
    m = trimesh.load(f)
    # NEVER decimate own parts or hardware (decimation twists faces, closes holes and makes parts look broken);
    # only very heavy vendor meshes are reduced, and only for the picture
    if n.startswith('BUY_') and len(m.faces) > 40000: m = m.simplify_quadric_decimation(face_count=40000)
    M[n] = m
sel = lambda pats: [n for n in M if any(fnmatch.fnmatch(n, p) for p in pats)]
COL = dict(P=(0.96, 0.78, 0.55), B=(0.62, 0.64, 0.68), N=(0.90, 0.0, 0.49))
def kind(n): d = PI.lookup(n); return d['kind'] if d else 'P'
DOC = os.environ.get("ASSEMBLY_DOC_FOOTER", "assembly instructions")
A4 = (8.27, 11.69)
def render(ax, new, ctx, d, off, view, pad=25, focus=None):
    def dir_of(n):
        v = d
        if isinstance(d, dict):
            v = next((vv for p, vv in d.items() if fnmatch.fnmatch(n, p)), d.get('*', (0, 0, -1)))
        v = np.array(v, float); return v / np.linalg.norm(v)
    shown = []
    # new parts are drawn after the context and never depth-sorted behind it: the reader must always see what is added
    ax.computed_zorder = False
    if focus is not None:  # crop the context to a box around the new parts so small parts are not lost on a big plate
        NB = np.array([M[n].bounds for n in new]); flo = NB[:, 0].min(0) - focus; fhi = NB[:, 1].max(0) + focus
    for n in ctx:
        m = M[n]
        if focus is not None:
            for ax_i in range(3):
                for sgn, val in ((1, flo[ax_i]), (-1, fhi[ax_i])):
                    nrm = np.zeros(3); nrm[ax_i] = sgn; o = np.zeros(3); o[ax_i] = val
                    m = m.slice_plane(o, nrm) if len(m.faces) else m
            if not len(m.faces): continue
        sh = 0.55 + 0.45 * np.clip(m.face_normals @ np.array([.35, -.45, .82]), 0, 1)
        ax.add_collection3d(Poly3DCollection(m.triangles, facecolors=np.outer(sh, (0.86, 0.86, 0.86)), edgecolor=(0.55, 0.55, 0.55, 0.25), linewidths=0.08))
        shown.append(m.bounds)
    for n in new:
        dv = dir_of(n); m = M[n].copy(); c0 = m.bounds.mean(0); m.apply_translation(-dv * off)
        col = COL[kind(n)]; sh = 0.5 + 0.5 * np.clip(m.face_normals @ np.array([.35, -.45, .82]), 0, 1)
        ax.add_collection3d(Poly3DCollection(m.triangles, facecolors=np.outer(sh, col), edgecolor=(0.15, 0.15, 0.15, 0.35), linewidths=0.1))
        c1 = c0 - dv * off
        if off > 0: ax.plot(*np.c_[c1, c0], ls=(0, (3, 3)), c='k', lw=0.7)
        shown += [m.bounds, M[n].bounds]
    B = np.array(shown); lo = B[:, 0].min(0) - pad; hi = B[:, 1].max(0) + pad
    c = (lo + hi) / 2; r = (hi - lo).max() / 2
    ax.set_xlim(c[0] - r, c[0] + r); ax.set_ylim(c[1] - r, c[1] + r); ax.set_zlim(c[2] - r, c[2] + r)
    ax.set_box_aspect((1, 1, 1), zoom=1.75); ax.view_init(*view); ax.axis('off')
BOMLINE = {}  # mesh -> its generated parts-list line (designation incl. measured size); set by use_bom()
def use_bom(P):
    for sec, k in (('printed', 'P'), ('bought', 'B'), ('fasteners', 'N')):
        for r in P[sec]:
            for n in r['mesh'].split(','): BOMLINE[n] = (r['id'], r['name'].split(' ', 1)[1], r.get('rev', '–'), r.get('alias', ''), k)
def callouts(fig, new, per=1):
    cnt = collections.Counter()
    for n in new:
        if n in BOMLINE: cnt[BOMLINE[n]] += 1; continue
        dd = PI.lookup(n); cnt[(dd['id'], dd['name'], dd['rev'], dd['alias'], dd['kind'])] += 1
    x = 0.04; y = 0.86
    for (i, name, rev, alias, k), q in sorted(cnt.items(), key=lambda t: (t[0][4] != 'N', t[0][0])):
        q = q * per
        ax = fig.add_axes([x, y, 0.29, 0.06]); ax.axis('off')
        ax.add_patch(plt.Rectangle((0, 0), 1, 1, fc='white', ec='black', lw=0.8, transform=ax.transAxes))
        ax.add_patch(plt.Rectangle((0.02, 0.15), 0.12, 0.7, fc=COL[k], ec='k', lw=0.5, transform=ax.transAxes))
        ax.text(0.17, 0.62, f"{q}×", fontsize=13, weight='bold', transform=ax.transAxes, va='center')
        ax.text(0.33, 0.68, i + (f"  Rev {rev}" if rev != '–' else ""), fontsize=7.5, weight='bold', transform=ax.transAxes, va='center')
        ax.text(0.33, 0.32, name[:34], fontsize=6.3, transform=ax.transAxes, va='center')
        x += 0.31
        if x > 0.9: x = 0.04; y -= 0.07
    return y
MANIFEST = []  # every step: which meshes are NEW on that page (sync_check.py reads ikea/manifest.json)
def write_manifest(path, baseline, doc_file):
    import json, hashlib, os
    h = hashlib.sha256(open(doc_file, 'rb').read()).hexdigest() if os.path.exists(doc_file) else None
    json.dump(dict(baseline=baseline, doc=os.path.basename(doc_file), sha256=h, steps=MANIFEST), open(path, 'w'), indent=1)
def page(pdf, num, title, new_pats, ctx_pats, d, off=30, view=(25, -60), tools=(), note="", per=1, pad=25, variants=None, focus=None):
    new = sel(new_pats); ctx = [n for n in sel(ctx_pats) if n not in new]
    # a repeated step ('5x wiederholen') covers the same parts at every variant position: record them all
    cov = set(new)
    for frm, tos in (variants or {}).items():
        for to in tos: cov |= {n.replace(frm, to) for n in new if n.replace(frm, to) in M}
    # explode vector per part = against its insertion direction x offset (the explorer sums them over all steps,
    # so a module moves with its cradle, the cradle with its pod: exploded along the assembly directions)
    def _dir(n):
        v = d
        if isinstance(d, dict): v = next((vv for p, vv in d.items() if fnmatch.fnmatch(n, p)), d.get('*', (0, 0, -1)))
        v = np.array(v, float); return (v / np.linalg.norm(v)) if np.linalg.norm(v) else v
    vec = {n: [round(float(x), 2) for x in -_dir(n) * off] for n in new}
    for frm, tos in (variants or {}).items():
        for to in tos:
            for n in new:
                if n.replace(frm, to) in M: vec[n.replace(frm, to)] = vec[n]
    MANIFEST.append(dict(step=num, title=title, new=sorted(cov), per=per, vec=vec))
    fig = plt.figure(figsize=A4)
    fig.text(0.04, 0.955, str(num), fontsize=38, weight='bold', va='center')
    fig.text(0.16, 0.962, title, fontsize=11, weight='bold', va='center')
    if per > 1: fig.text(0.16, 0.94, f"{per}× wiederholen", fontsize=9, va='center')
    ybot = callouts(fig, new, per)
    # render the 3D view into its own PNG first and place it as a plain image: every PDF viewer (iOS Files/Preview
    # included) shows embedded raster images, but not always raster patches inside matplotlib's 3D vector output
    import io
    w, h = 0.96 * A4[0], (ybot - 0.12) * A4[1]
    f3 = plt.figure(figsize=(w, h)); ax3 = f3.add_axes([0, 0, 1, 1], projection='3d')
    render(ax3, new, ctx, d, off, view, pad, focus)
    buf = io.BytesIO(); f3.savefig(buf, format='png', dpi=200, facecolor='white'); plt.close(f3); buf.seek(0)
    img = plt.imread(buf)
    axi = fig.add_axes([0.02, 0.1, 0.96, ybot - 0.12]); axi.imshow(img, interpolation='lanczos'); axi.axis('off')
    x = 0.04
    for t in tools:
        fig.text(x, 0.065, t, fontsize=9, bbox=dict(boxstyle='round', fc='white', ec='k')); x += 0.2
    if note: fig.text(0.04, 0.035, note, fontsize=8)
    fig.text(0.04, 0.012, DOC, fontsize=6.5, color='0.4'); fig.text(0.92, 0.012, f"{pdf.get_pagecount() + 1}", fontsize=7)
    pdf.savefig(fig, dpi=200); plt.close(fig)
def hardware_sheet(pdf, P):
    """1:1 silhouettes of every hardware line, projected from the first mesh of that line (print at 100 %)."""
    lines = P['fasteners']; per_page = 11
    for k in range(0, len(lines), per_page):
        fig = plt.figure(figsize=A4); fig.text(0.04, 0.96, "Normteile 1:1 aus dem Modell (in Originalgröße drucken, 10-mm-Balken prüfen)", fontsize=11, weight='bold')
        ax = fig.add_axes([0, 0, 1, 0.93]); W, H = A4[0] * 25.4, A4[1] * 0.93 * 25.4
        ax.set_xlim(0, W); ax.set_ylim(0, H); ax.set_aspect('equal'); ax.axis('off'); y = H - 18
        for r in lines[k:k + per_page]:
            m = M[r['mesh'].split(',')[0]]; v = m.vertices - m.vertices.mean(0)
            ax_len = np.argmax(m.extents); u = v[:, ax_len]; w = np.linalg.norm(np.delete(v, ax_len, 1), axis=1)
            # side silhouette: radius over length (exact profile of the modelled part, both sides)
            bins = np.linspace(u.min(), u.max(), 60); idx = np.digitize(u, bins)
            rad = np.array([w[idx == i].max() if np.any(idx == i) else 0 for i in range(1, len(bins))])
            xs = 20 + (bins[1:] - u.min()); ax.fill_between(xs, y - rad, y + rad, color=COL['N'], ec='k', lw=0.3)
            ax.text(20 + m.extents.max() + 6, y + 1.5, r['id'], fontsize=8, weight='bold', va='center')
            ax.text(20 + m.extents.max() + 6, y - 3, f"{r['name'].split(' ', 1)[1]}  ·  {r['qty']}×", fontsize=7, va='center')
            y -= max(20, 2 * rad.max() + 9)
        ax.add_patch(plt.Rectangle((20, 10), 10, 2, fc='k')); ax.text(33, 11, "10 mm", fontsize=7, va='center')
        fig.text(0.04, 0.012, DOC, fontsize=6.5, color='0.4'); pdf.savefig(fig); plt.close(fig)
def parts_list(pdf, P):
    """Parts list = the generated pdm parts list (bom_from_model.py), never counted separately."""
    rows = [(r, 'P') for r in P['printed']] + [(r, 'B') for r in P['bought']] + [(r, 'N') for r in P['fasteners']]
    per_page = 48
    for k in range(0, len(rows), per_page):
        fig = plt.figure(figsize=A4); fig.text(0.04, 0.96, f"Teileliste (aus dem 3D-Modell erzeugt) {k // per_page + 1}/{-(-len(rows) // per_page)}", fontsize=11, weight='bold')
        y = 0.92
        for r, kd in rows[k:k + per_page]:
            fig.text(0.04, y, r['id'], fontsize=8, weight='bold'); fig.text(0.17, y, f"Rev {r['rev']}" if r.get('rev', '–') != '–' else "", fontsize=8)
            fig.text(0.25, y, (r.get('alias') or '')[:26], fontsize=7); fig.text(0.46, y, r['name'].split(' ', 1)[1][:62], fontsize=8); fig.text(0.95, y, f"{r['qty']}×", fontsize=8, ha='right')
            fig.patches.append(plt.Rectangle((0.015, y - 0.004), 0.012, 0.012, fc=COL[kd], ec='k', lw=0.3, transform=fig.transFigure, figure=fig))
            y -= 0.0175
        fig.text(0.04, 0.03, "Farben: orange = Druckteil · grau = Kaufteil · magenta = Normteil", fontsize=8)
        fig.text(0.04, 0.012, DOC, fontsize=6.5, color='0.4'); pdf.savefig(fig); plt.close(fig)
