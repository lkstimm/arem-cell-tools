#!/usr/bin/env python3
"""Visual QA of a sliced plate from the G-code the printer will run (Bambu / Orca ;FEATURE: tags).

gcode_preview.py plate.gcode out.png [--layers 0.3,8,20,40] [--bed 180]

Panel 1: top view of all extrusions, supports in red, brim/skirt orange, bridges blue, everything else grey.
Panel 2: side view (x-z) with supports in red - shows where support grows from and how high.
Panels 3+: single layers at the given heights (mm) - holes, bridges, first layer, support islands.
Last panel: UNSUPPORTED OVERHANG MAP - cells extruded in a layer that rest on nothing in the layer below (no part, no support,
dilated by --overhang-tol mm, bridges excluded). Hot spots there print as spaghetti. Count > --max-unsupported mm2 = exit 1.
Look at every panel before showing the plate (supports inside bores / threads / pin holes, brims into neighbours,
floating islands, support under faces that must stay clean).
"""
import argparse, math, re, sys
import numpy as np
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
from matplotlib.collections import LineCollection

COL = {'support': '#e0322b', 'brim': '#f08c00', 'skirt': '#f08c00', 'bridge': '#2f6fd6', 'other': '#555555'}


def kind(f):
    f = f.lower()
    if 'support' in f: return 'support'
    if 'brim' in f or 'skirt' in f: return 'brim'
    if 'bridge' in f: return 'bridge'
    return 'other'


def parse(path):
    """Positive XY extrusion segments from Bambu/Orca millimetre G-code.

    This is a geometric preview. Custom/start/end sections are intentionally
    excluded. It is not a firmware emulator or a safety verification of motion.
    """
    segs = []
    x = y = z = le = 0.0
    e_abs = False
    xyz_abs = True
    feat = 'custom'
    explicit_features = False
    modal = re.compile(r'^([GM])0*(\d+)(?:\s|$)', re.I)
    params = re.compile(r'([XYZEIJR])([+-]?\d*\.?\d+)', re.I)
    with open(path, encoding='utf-8', errors='replace') as stream:
        lines = list(stream)
    # Files without feature comments are supported for simple geometric fixtures.
    explicit_features = any(re.match(r'^\s*;\s*(?:FEATURE|TYPE):', line, re.I) for line in lines)
    if not explicit_features:
        feat = 'other'
    for raw in lines:
        line = raw.strip()
        if line.startswith(';'):
            match = re.match(r'^;\s*(?:FEATURE|TYPE):\s*(.*)', line, re.I)
            if match:
                value = match[1].strip()
                feat = 'custom' if value.lower() == 'custom' else kind(value)
            continue
        command = modal.match(line)
        if not command:
            continue
        family, code = command[1].upper(), int(command[2])
        if family == 'M':
            if code in (82, 83):
                e_abs = code == 82
            continue
        if code == 20:
            raise ValueError('Inch-mode G-code is outside this preview dialect.')
        if code in (90, 91):
            xyz_abs = code == 90
            continue
        d = {key.upper(): float(val) for key, val in params.findall(line.split(';', 1)[0])}
        if code == 92:
            x, y, z, le = (d.get('X', x), d.get('Y', y), d.get('Z', z), d.get('E', le))
            continue
        if code not in (0, 1, 2, 3):
            continue
        def axis(key, previous):
            return d[key] if xyz_abs else previous + d[key]
        nx = axis('X', x) if 'X' in d else x
        ny = axis('Y', y) if 'Y' in d else y
        z = axis('Z', z) if 'Z' in d else z
        e = d.get('E', le if e_abs else 0.0)
        de = e - le if e_abs else e
        if e_abs and 'E' in d:
            le = e
        if feat != 'custom' and de > 0:
            if code in (2, 3) and ('I' in d or 'J' in d):
                cx, cy = x + d.get('I', 0.0), y + d.get('J', 0.0)
                radius = math.hypot(x - cx, y - cy)
                a0 = math.atan2(y - cy, x - cx)
                a1 = math.atan2(ny - cy, nx - cx)
                if code == 2:
                    while a1 >= a0:
                        a1 -= 2 * math.pi
                else:
                    while a1 <= a0:
                        a1 += 2 * math.pi
                n = max(2, int(abs(a1 - a0) * radius / 0.5) + 1)
                if n > 20_000:
                    raise ValueError('Arc exceeds the supported preview resolution and envelope.')
                angles = np.linspace(a0, a1, n)
                px, py = cx + radius * np.cos(angles), cy + radius * np.sin(angles)
                segs.extend((px[k], py[k], px[k+1], py[k+1], z, feat) for k in range(n - 1))
            elif code in (2, 3):
                raise ValueError('The preview supports XY arcs with I/J centres only.')
            elif nx != x or ny != y:
                segs.append((x, y, nx, ny, z, feat))
        x, y = nx, ny
    return segs


def main():
    a = argparse.ArgumentParser(); a.add_argument('gcode'); a.add_argument('out')
    a.add_argument('--layers', default='0.3,5,15,30'); a.add_argument('--bed', type=float, default=180); a.add_argument('--title', default=''); a.add_argument('--overhang-tol', type=float, default=0.5); a.add_argument('--cell', type=float, default=0.4); a.add_argument('--max-unsupported', type=float, default=25.0); a.add_argument('--window', type=float, default=0.65, help='mm below a layer that count as its base (one layer + support top z-gap)')
    A = a.parse_args(); S = parse(A.gcode)
    if not S: sys.exit('no extrusion moves found')
    arr = np.array([s[:5] for s in S]); feats = np.array([s[5] for s in S])
    zs = np.unique(np.round(arr[:, 4], 2)); layers = [float(v) for v in A.layers.split(',')]
    n = 3 + len(layers); cols = 3; rows = int(np.ceil(n / cols))
    fig = plt.figure(figsize=(6 * cols, 6 * rows), facecolor='white')
    ax = fig.add_subplot(rows, cols, 1)
    for k in ('other', 'bridge', 'brim', 'support'):
        m = feats == k
        if m.any(): ax.add_collection(LineCollection(arr[m][:, [0, 1, 2, 3]].reshape(-1, 2, 2), colors=COL[k], linewidths=0.15 if k == 'other' else 0.3))
    ax.set_xlim(0, A.bed); ax.set_ylim(0, A.bed); ax.set_aspect('equal'); ax.set_title('Draufsicht (rot = Stuetzen, orange = Brim)')
    ax = fig.add_subplot(rows, cols, 2)
    for k in ('other', 'support'):
        m = feats == k
        if m.any(): ax.add_collection(LineCollection(np.stack([arr[m][:, [0, 4]], arr[m][:, [2, 4]]], 1), colors=COL[k], linewidths=0.3))
    ax.set_xlim(0, A.bed); ax.set_ylim(0, zs.max() + 2); ax.set_aspect('equal'); ax.set_title('Seitenansicht x-z (rot = Stuetzen)')
    for i, L in enumerate(layers):
        zl = zs[np.argmin(np.abs(zs - L))]; m = (arr[:, 4] > zl - 0.33) & (arr[:, 4] <= zl + 1e-3)   # slab: objects with other layer heights interleave
        ax = fig.add_subplot(rows, cols, 3 + i)
        for k in ('other', 'bridge', 'brim', 'support'):
            mm = m & (feats == k)
            if mm.any(): ax.add_collection(LineCollection(arr[mm][:, [0, 1, 2, 3]].reshape(-1, 2, 2), colors=COL[k], linewidths=0.4))
        ax.set_xlim(0, A.bed); ax.set_ylim(0, A.bed); ax.set_aspect('equal'); ax.set_title(f'Schicht z = {zl:.2f} mm (Scheibe 0.33)')
    # unsupported overhang map: rasterise each layer's extrusions, compare with the dilated layer below (part + support)
    from scipy import ndimage
    cell = A.cell; G = int(A.bed / cell) + 1; dil = max(1, int(round(A.overhang_tol / cell)))
    def raster(mask):
        g = np.zeros((G, G), bool); sg = arr[mask]
        if not len(sg): return g
        L = np.hypot(sg[:, 2] - sg[:, 0], sg[:, 3] - sg[:, 1]); k = np.maximum(1, (L / (cell * 0.7)).astype(int))
        t = np.concatenate([np.linspace(0, 1, kk + 1) for kk in k]); idx = np.repeat(np.arange(len(sg)), k + 1)
        x = sg[idx, 0] + (sg[idx, 2] - sg[idx, 0]) * t; y = sg[idx, 1] + (sg[idx, 3] - sg[idx, 1]) * t
        ix = np.clip((x / cell).astype(int), 0, G - 1); iy = np.clip((y / cell).astype(int), 0, G - 1); g[iy, ix] = True; return g
    zr = np.round(arr[:, 4], 2); heat = np.zeros((G, G)); bad_layers = []
    for zl in zs:
        if zl <= 0.5: continue
        lay = zr == zl
        cur_part = raster(lay & (feats != 'support') & (feats != 'bridge') & (feats != 'brim'))
        # everything printed in the 0.45 mm below this z (objects with other layer heights interleave), outline filled:
        below = raster((zr < zl - 1e-3) & (zr > zl - A.window))
        base_ = ndimage.binary_fill_holes(ndimage.binary_closing(below, iterations=3))
        unsup = cur_part & ~ndimage.binary_dilation(base_, iterations=dil)
        unsup = ndimage.binary_opening(unsup)          # single stray cells are noise
        a_mm2 = unsup.sum() * cell * cell
        if a_mm2 > 0:
            heat += unsup; yy, xx = np.nonzero(unsup); bad_layers.append((float(zl), round(a_mm2, 1), round(float(xx.mean() * cell), 0), round(float(yy.mean() * cell), 0)))
    tot = heat.sum() * cell * cell
    ax = fig.add_subplot(rows, cols, n)
    ax.add_collection(LineCollection(arr[feats == 'other'][::7][:, [0, 1, 2, 3]].reshape(-1, 2, 2), colors='#bbbbbb', linewidths=0.1))
    yy, xx = np.nonzero(heat)
    ax.scatter(xx * cell, yy * cell, s=4 + 3 * heat[yy, xx], c='red', marker='s', linewidths=0)
    for zl_, a_, cx_, cy_ in sorted(bad_layers, key=lambda b: -b[1])[:4]:
        ax.annotate(f'z {zl_:.1f}: {a_:.0f} mm2', (cx_, cy_), xytext=(cx_ + 8, cy_ + 12), fontsize=7, color='red', arrowprops=dict(arrowstyle='-', color='red', lw=0.5))
    ax.set_xlim(0, A.bed); ax.set_ylim(0, A.bed); ax.set_aspect('equal')
    ax.set_title(f"Ueberhang OHNE Stuetze: {tot:.0f} mm2 in {len(bad_layers)} Schichten" + ("  -> FAIL" if tot > A.max_unsupported else "  ok"), color='red' if tot > A.max_unsupported else 'black')
    sup = feats == 'support'; seglen = np.hypot(arr[:, 2] - arr[:, 0], arr[:, 3] - arr[:, 1])
    fig.suptitle(f"{A.title}  |  {len(zs)} Schichten, Hoehe {zs.max():.1f} mm, Stuetzen {seglen[sup].sum() / 1000:.1f} m Bahn ({100 * seglen[sup].sum() / seglen.sum():.1f} %)", fontsize=13)
    plt.tight_layout(); plt.savefig(A.out, dpi=80); print('ok', A.out, 'support %.1f %%' % (100 * seglen[sup].sum() / seglen.sum()), 'unsupported %.0f mm2' % tot, 'worst layers (z, mm2, x, y)', sorted(bad_layers, key=lambda b: -b[1])[:6])
    sys.exit(1 if tot > A.max_unsupported else 0)


if __name__ == '__main__':
    main()
