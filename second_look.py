#!/usr/bin/env python3
# Copyright (c) 2026 Matthew Gonzalez. MIT License, see LICENSE.
"""Second Look: places worth reading on papyrus that the normal suggestion list passed over.

  second_look.py herculex LEVEL_FOLDER --out DIR        a finished HerculeX scan: .../unwrapping/level/SCROLL/SCAN
  second_look.py herculex LEVEL_FOLDER --out DIR --reader studio     what HerculeX left out, in another reader's saved ink
  second_look.py surface --prediction P.tif --tifxyz DIR --um 2.401 --out DIR [--other-side Q.tif]
                                                     any ink prediction on a tifxyz surface
                                                     (TIFF or .npy; with ink-sdk give probability.npy, not preview.tif)

The normal list is rebuilt first and never changed. Extra places follow, ranked the same way, each with the reason
its piece was passed over and, where one applies, a warning to check before trusting it. A warning never removes a
place. No ink reader is run and nothing in the input folder is written.

The window, ranking, spacing and orientation rules are ported from HerculeX (viewer/window_proposals.c,
viewer/sheet_tiles.c, ink/ink.h), Copyright (c) 2026 Adam Betka, MIT License. See THIRD-PARTY.md.
"""
import argparse, csv, json, re, sys
from pathlib import Path
import numpy as np
from PIL import Image

Image.MAX_IMAGE_PIXELS = None
CELL, SIDE, JUMP, MOST = .15, 133, 33, 40        # mm per cell, cells per window (19.95 mm), cells per move (4.95 mm), places
STRONG, HEAVY = 235, .25                         # grey level of strong ink; windows with more than this share are dropped
RIM = (2, 4, 5, 5, 6, 6, 6, 6, 6, 5, 5, 4, 2)    # 1 mm disc, in cells
OWN = 'reader-v3'                                # HerculeX's default ink reader, the only one its suggestion list reads


def total(a):
    return np.pad(a.astype(np.float64), ((1, 0), (1, 0))).cumsum(0).cumsum(1)


def box(t, y, x, h, w):
    return t[y + h, x + w] - t[y, x + w] - t[y + h, x] + t[y, x]


def windows(strong, held, um, heavy=None, other=None):
    """Every allowed window on one piece: (share, row, column) in cells, plus (other_share, here_px, other_px) when `other`
    is given. `strong`, `held` and `other` are true/false pictures. Windows dropped for too much strong ink go into `heavy`."""
    step = int(np.rint(CELL / um)) if um > 0 else 0
    if step < 1: raise SystemExit(f'pixel size {um} mm is too large for this method')
    h, w = held.shape[0] // step, held.shape[1] // step
    if h < SIDE or w < SIDE: return [], step
    cells = lambda a: a[:h * step, :w * step].reshape(h, step, w, step).sum((1, 3))
    empty = cells(held) * 2 <= step * step; here_cells = cells(strong); ink = here_cells / (step * step)
    if empty.any():
        t = total(empty); near = np.zeros((h, w), bool); col = np.arange(w)
        for dy, r in zip(range(-6, 7), RIM):
            y = np.arange(h); y = y[(y + dy >= 0) & (y + dy < h)]; q = y + dy
            a, b = np.maximum(col - r, 0), np.minimum(col + r + 1, w)
            near[y] |= (t[q + 1][:, b] - t[q][:, b] - t[q + 1][:, a] + t[q][:, a]) > 0
        inner = ~near
    else:                                        # HerculeX's own rule for a piece with no gaps
        yy, xx = np.ogrid[:h, :w]; inner = (xx * xx + (yy + 1) ** 2) * CELL * CELL > 1
    cover, mass = total(inner), total(np.where(inner, ink, 0)); out = []
    if other is not None: here_px, other_px = total(np.where(inner, here_cells, 0)), total(np.where(inner, cells(other), 0))
    for y in range(0, h - SIDE + 1, JUMP):
        for x in range(0, w - SIDE + 1, JUMP):
            n = box(cover, y, x, SIDE, SIDE)
            if n * 2 >= SIDE * SIDE:
                share = box(mass, y, x, SIDE, SIDE) / n
                if share <= HEAVY:
                    if other is not None:
                        hp, op = int(box(here_px, y, x, SIDE, SIDE)), int(box(other_px, y, x, SIDE, SIDE))
                        out.append((float(share), y, x, float(op / (n * step * step)), hp, op))
                    else: out.append((float(share), y, x))
                elif heavy is not None: heavy.append((float(share), y, x))
    return out, step


def choose(rows, taken=(), most=MOST, kind=lambda r: 0):
    """Best first, each at least 20 mm from every other on one axis, as HerculeX does. Up to `most` of each kind, so one kind cannot crowd out another."""
    rows = sorted(rows, key=lambda r: (-r['agreed'], -r['share'], -r['x_mm'], -r['y_mm'])); kept = []; seen = [(t['x_mm'], t['y_mm']) for t in taken]; left = {kind(r): most or len(rows) for r in rows}
    for r in rows:
        if not any(left.values()): break
        if not left[kind(r)]: continue
        if all(abs(x - r['x_mm']) >= 20 or abs(y - r['y_mm']) >= 20 for x, y in seen):
            r = dict(r, x_mm=round(r['x_mm'], 2), y_mm=round(r['y_mm'], 2)); kept.append(r); seen.append((r['x_mm'], r['y_mm'])); left[kind(r)] -= 1
    return kept


def verdict(side):
    """HerculeX's own yes or no for a piece, and in plain words why it said no."""
    written = side.get('written'); far = written == 'far'; here = float(side.get('far' if far else 'near') or 0); other = float(side.get('near' if far else 'far') or 0)
    noise = float(side.get('scrambled') or 0)
    if not written: return False, 'no side record', here, other
    if noise > .01: return False, 'the reader also marked scrambled papyrus', here, other
    if here == 0 and other == 0: return False, 'never sampled, or both samples blank', here, other
    if here < .1: return False, 'other side sampled stronger, check the side' if other > here else 'two sample squares were quiet', here, other
    if other > .4 * here: return False, 'both sides sampled strongly, check the side', here, other
    return True, '', here, other


def caution(side):
    """What to check before trusting ink on this piece. A caution only: it never changes the list or the order."""
    if not side.get('written'): return 'no side record, so the side and scrambled checks were not possible'
    _, _, here, other = verdict(side); noise = float(side.get('scrambled') or 0); say = []
    if noise > .01: say.append(f'the reader also marked scrambled papyrus ({noise:.3f}, limit 0.010)')
    if side.get('near' if side['written'] == 'far' else 'far') is None: say.append('no score saved for the other side')
    if other > here: say.append('the other side scored higher than this side, check which side the ink is on')
    elif other > .4 * here: say.append(f'the other side scored {other / here:.0%} of this side (limit 40%), check which side the ink is on')
    return '; '.join(say)


def orient(pieces, folder):
    """Port of hx_sheet_orient: decides which pieces are shown mirrored and where they sit on the strip."""
    group, sides = {}, []
    for p in pieces:
        f = folder / p['unit'] / f"piece-{int(p['piece']):04d}-taught-side.json"; s = json.loads(f.read_text()) if f.exists() else {}
        moved = float(np.rint(float(p.get('moved_from_joint_mm') or 0))); key = (json.dumps(p.get('group')), moved)
        g = group.setdefault(key, dict(left=p['x_mm'], right=p['x_mm'] + p['width_mm'], area=0., far=0.)); sides.append((s, g))
        g['left'] = min(g['left'], p['x_mm']); g['right'] = max(g['right'], p['x_mm'] + p['width_mm']); g['area'] += p['area']
        if s.get('written') == 'far': g['far'] += p['area']
    for p, (s, g) in zip(pieces, sides):
        turn = g['far'] * 2 > g['area']
        if turn: p['x_mm'] = g['left'] + g['right'] - p['x_mm'] - p['width_mm']
        if turn or s.get('written') == 'far': p['flip_cols'] = not p.get('flip_cols')
    return [s for s, _ in sides]


def too_heavy(spots, notes):
    """Count the separate 20 mm places that were dropped for more than a quarter strong ink."""
    n = len(choose([dict(agreed=0, share=s, x_mm=x, y_mm=y) for s, x, y in spots], most=None))
    return notes | dict(too_heavy=n) if n else notes


def grey(path): return np.asarray(Image.open(path).convert('L'))


def prediction(path):
    """One flat ink map exactly as saved, and the stored value that means certain ink. Refuses what it would have to guess."""
    path = Path(path); array = path.suffix.lower() == '.npy'
    if path.name == 'preview.tif' and (path.parent / 'probability.npy').exists(): raise SystemExit(f'{path} is a picture for looking at. Give probability.npy from the same folder instead')
    try:
        if array:
            p = np.load(path, allow_pickle=False); assert isinstance(p, np.ndarray)
        else:
            import tifffile
            p = tifffile.imread(path)
    except Exception as e: raise SystemExit(f'cannot read {path} as a {".npy file" if array else "TIFF"}: {e}')
    shape = p.shape; p = p.squeeze() if p.ndim > 2 else p
    if p.ndim != 2 or not p.size: raise SystemExit(f'{path} has shape {shape}. Give one flat ink map, rows by columns; a layer or channel is never picked for you')
    kind = p.dtype.kind
    if array and kind == 'f':                    # ink readers mark pixels off the papyrus as NaN, and may save float16
        p = p.astype(np.float32)
        if np.isnan(p).all(): raise SystemExit(f'{path} holds no values at all, only NaN')
        low, top = np.nanmin(p), np.nanmax(p)
    else: low, top = p.min(), p.max()
    if kind == 'f':
        if not (np.isfinite(low) and np.isfinite(top)): raise SystemExit(f'{path} holds infinity. Use 0 to 1, with NaN only off the papyrus' if array else f'{path} holds NaN or infinity. Save those pixels as 0')
        if low < 0 or top > 1: raise SystemExit(f'{path} holds {low:g} to {top:g}. A decimal ink map must run from 0 to 1')
        return p, 1.
    if kind != 'u' or p.dtype.itemsize > 2: raise SystemExit(f'{path} is {p.dtype}. Use uint8 (0 to 255), uint16 (0 to 65535) or float (0 to 1)')
    if 0 < top < (256 if p.dtype.itemsize == 2 else 2): raise SystemExit(f'{path} is {p.dtype} but never goes above {top}, so its scale is unclear. Save it full range, 0 to {np.iinfo(p.dtype).max}')
    return p, float(np.iinfo(p.dtype).max)


def shown(path):
    """The same ink map as an 8-bit picture: 0 stays black, certain ink is white, nothing is stretched."""
    p, peak = prediction(path); return p if p.dtype == np.uint8 else np.rint(np.nan_to_num(p.astype(np.float32)) * (255 / peak)).astype(np.uint8)


def faces(level, reader):
    """HerculeX's folder of saved pictures for one ink reader."""
    return level / 'faces' / ('level-0' if reader == OWN else f'level-0-{reader}')


def herculex(level, reader=OWN):
    if not (level / 'sheet/layout.json').exists(): raise SystemExit(f'no sheet/layout.json in {level}. Give the scan folder: .../unwrapping/level/SCROLL/SCAN')
    folder, mine = faces(level, OWN), faces(level, reader)
    if reader != OWN and (not re.fullmatch(r'[A-Za-z0-9._-]+', reader) or not mine.is_dir()):
        have = sorted(d.name.removeprefix('level-0-').replace('level-0', OWN) for d in level.glob('faces/level-0*') if d.is_dir())
        raise SystemExit(f'no saved results for reader "{reader}" in {level}. Readers saved here: {", ".join(have) or "none"}')
    none = f"No {'Reader v3' if reader == OWN else f'Reader v3 or {reader}'} ink pictures found in this scan, so nothing was checked. Run HerculeX's ink reader first."
    if not any(any(d.glob('*/piece-*-taught.png')) for d in (folder, mine)): raise SystemExit(none)
    if not any(mine.glob('*/piece-*-taught.png')): raise SystemExit(f'the folder for {reader} holds no ink pictures: {mine}')
    pieces = json.loads((level / 'sheet/layout.json').read_text())['pieces']; rows = []; spots = []; notes = dict(pieces=0, passed=0, skipped=0, too_small=0, missing=0)
    own_sides = folder.is_dir(); sides = orient(pieces, folder if own_sides else mine)   # turned as HerculeX turns its own strip
    for p, side in zip(pieces, sides):
        name = Path(p['unit']) / f"piece-{int(p['piece']):04d}"; stem = folder / name; notes['pieces'] += 1
        if p['width_mm'] < 10 or p['height_mm'] < 10: notes['too_small'] += 1; continue
        if not own_sides: side = {}                 # HerculeX's own list never reads another reader's records
        ok, why, here, other = verdict(side); warning = caution(side)
        listed = ok and Path(f'{stem}-taught.png').exists() and Path(f'{stem}.png').exists()
        if reader != OWN and not listed:            # left out by HerculeX: look in the chosen reader's pictures
            stem = mine / name; f = Path(f'{stem}-taught-side.json'); seen = json.loads(f.read_text()) if f.exists() else {}
            if not side: why = 'HerculeX has no Reader v3 result for this piece'
            warning = caution(seen)
            if side.get('written') and seen.get('written') and side['written'] != seen['written']:
                warning = '; '.join(filter(None, [warning, 'this reader chose the other side from Reader v3, check the position']))
            if warning: warning = f'{reader}: {warning}'
        ink, scan = Path(f'{stem}-taught.png'), Path(f'{stem}.png')
        if not ink.exists() or not scan.exists(): notes['missing'] += 1; continue
        notes['passed' if listed else 'skipped'] += 1
        a, b = grey(ink), grey(scan)
        if a.shape != b.shape: raise SystemExit(f'{ink} and {scan.name} are different sizes, {a.shape} and {b.shape}. The scan may be half written')
        H, W = a.shape; fr, fc = bool(p.get('flip_rows')), bool(p.get('flip_cols'))
        a, b = [(q[::-1] if fr else q)[:, ::-1] if fc else (q[::-1] if fr else q) for q in (a, b)]
        over = []; found, step = windows(a >= STRONG, b != 0, p['um'], over); margin = 2 * p['um'] * p['stride']; size = SIDE * step
        spots += [(s, p['x_mm'] - margin + x * CELL, p['y_mm'] - margin + y * CELL) for s, y, x in over]
        fibre = (side.get('fibres') or {}).get('face')
        for share, y, x in found:
            r0, c0 = y * step, x * step   # back to the saved picture's own pixels
            rows.append(dict(share=share, agreed=int(listed and fibre is not None and fibre == side.get('written')), normal=listed, why=why, warning=warning, here=here, other=other, written=side.get('written') or '', scrambled=float(side.get('scrambled') or 0), unit=p['unit'], piece=int(p['piece']),
                             x_mm=p['x_mm'] - margin + x * CELL, y_mm=p['y_mm'] - margin + y * CELL,
                             picture_x=W - c0 - size if fc else c0, picture_y=H - r0 - size if fr else r0, picture_side=size, mirrored=fc, upside_down=fr, um=p['um'] * 1000, ink=str(ink), scan=str(scan)))
    if not notes['passed'] + notes['skipped'] and notes['missing']: raise SystemExit(none)
    return rows, too_heavy(spots, notes if reader == OWN else notes | dict(reader=reader))


def surface(a):
    import tifffile
    if not a.um > 0: raise SystemExit('--um must be the size of one prediction pixel in microns')
    p, peak = prediction(a.prediction); f = max(1, int(round(9.4 / a.um)))   # near HerculeX's pixel size
    if a.other_side is not None:
        p2, peak2 = prediction(a.other_side)
        if p2.shape != p.shape: raise SystemExit(f'other-side map {p2.shape} and prediction {p.shape} must have the same shape')
    try: x, y, z = [tifffile.imread(Path(a.tifxyz) / f'{n}.tif') for n in 'xyz']
    except Exception as e: raise SystemExit(f'cannot read x.tif, y.tif and z.tif in {a.tifxyz}: {e}')
    if x.ndim != 2 or not x.shape == y.shape == z.shape: raise SystemExit(f'x, y and z must be flat and the same shape, not {x.shape}, {y.shape}, {z.shape}')
    ok = (x > 0) & (y > 0) & (z > 0); H, W = p.shape[0] // f, p.shape[1] // f
    if abs(p.shape[0] / p.shape[1] - ok.shape[0] / ok.shape[1]) > .01 * p.shape[0] / p.shape[1]: raise SystemExit(f'prediction {p.shape} and tifxyz {ok.shape} have different shapes; not stretched to fit')
    blocks = lambda q: q[:H * f, :W * f].reshape(H, f, W, f)
    def shrink(q, qpeak):
        if q.dtype.kind == 'f' and np.isnan(q).any():   # NaN is off the papyrus: left out of the average and of the papyrus
            count = blocks(~np.isnan(q)).sum((1, 3)); written = count * 2 > f * f
            return blocks(np.nan_to_num(q)).sum((1, 3), dtype=np.float32) / np.maximum(count, 1) / qpeak, written
        return blocks(q).mean((1, 3), dtype=np.float32) / qpeak, True
    small, written = shrink(p, peak); cut = .25 + .5 * STRONG / 255
    gy = np.minimum(((np.arange(H) + .5) * f * ok.shape[0] / p.shape[0]).astype(int), ok.shape[0] - 1); gx = np.minimum(((np.arange(W) + .5) * f * ok.shape[1] / p.shape[1]).astype(int), ok.shape[1] - 1)
    held = ok[np.ix_(gy, gx)] & written; strong = held & (small >= cut); um = a.um * f / 1000; over = []; other_strong = None
    notes = dict(pieces=1, width_mm=round(p.shape[1] * a.um / 1000, 1), height_mm=round(p.shape[0] * a.um / 1000, 1))
    if a.other_side is not None:
        small2, written2 = shrink(p2, peak2); held2 = ok[np.ix_(gy, gx)] & written2; strong2 = held2 & (small2 >= cut); other_strong = held & strong2
        notes['this_side'] = round(float(strong.sum() / held.sum()) if held.any() else 0., 4)
        notes['other_side'] = round(float(strong2.sum() / held2.sum()) if held2.any() else 0., 4)
    found, step = windows(strong, held, um, over, other_strong); rows = []
    for item in found:
        share, r, c = item[:3]
        q = slice(r * step, (r + SIDE) * step), slice(c * step, (c + SIDE) * step); g = np.zeros_like(ok); ys, xs = np.unique(gy[q[0]]), np.unique(gx[q[1]]); g[np.ix_(ys, xs)] = True; g &= ok
        mid = np.argwhere(g); mid = mid[np.abs(mid - mid.mean(0)).sum(1).argmin()]
        row = dict(share=share, agreed=0, normal=False, why='plain surface, no HerculeX piece record', warning='no side or scrambled check on a plain surface', x_mm=c * CELL, y_mm=r * CELL, picture_x=c * step * f, picture_y=r * step * f, picture_side=SIDE * step * f, mirrored=False, upside_down=False, um=a.um,
                   scroll_xyz=[round(float(v[tuple(mid)]), 1) for v in (x, y, z)], ink=str(a.prediction), scan='')
        if a.other_side is not None:
            other_share, hp, op = item[3:]
            warn = ['no scrambled check on a plain surface']
            if op > hp: warn.append('the other side scored higher than this side, check which side the ink is on')
            elif op * 5 > hp * 2: warn.append(f'the other side scored {op / hp:.0%} of this side (limit 40%), check which side the ink is on')
            row |= dict(warning='; '.join(warn), here=round(share, 4), other=round(other_share, 4))
        rows.append(row)
    return rows, too_heavy([(s, c * CELL, r * CELL) for s, r, c in over], notes)


def pictures(rows, out, count, around=5):
    """Ink picture and papyrus side by side, unedited, with 5 mm of surroundings and the place outlined."""
    kept = {}
    for i, r in enumerate(rows[:count], 1):
        pad = round(around * 1000 / r['um']); s = r['picture_side']; tiles = []
        for path in filter(None, (r['ink'], r['scan'])):
            if not r['scan'] and path not in kept: kept[path] = Image.fromarray(shown(path))   # surface mode: the same reading as the ranking
            im = kept[path] if path in kept else Image.open(path).convert('L')
            b = [r['picture_x'] - pad, r['picture_y'] - pad, r['picture_x'] + s + pad, r['picture_y'] + s + pad]; c = im.crop(b)   # outside the picture stays black
            if r.get('mirrored'): c = c.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
            if r.get('upside_down'): c = c.transpose(Image.Transpose.FLIP_TOP_BOTTOM)
            v = np.asarray(c.convert('RGB')).copy(); t = max(2, s // 300)
            for q in (slice(pad - t, pad), slice(pad + s, pad + s + t)): v[q, pad - t:pad + s + t] = (255, 170, 0); v[pad - t:pad + s + t, q] = (255, 170, 0)
            tiles.append(v)
        Image.fromarray(np.concatenate(tiles, 1)).save(out / f"place-{i:02d}.png")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); sub = ap.add_subparsers(dest='mode', required=True)
    h = sub.add_parser('herculex'); h.add_argument('level', type=Path); h.add_argument('--reader', default=OWN, help='whose saved ink to look through on the pieces left out: reader-v3 (default), reader-pu-bhand or studio'); s = sub.add_parser('surface'); s.add_argument('--prediction', type=Path, required=True); s.add_argument('--other-side', type=Path, help='ink map read from the opposite direction on the same surface'); s.add_argument('--tifxyz', type=Path, required=True); s.add_argument('--um', type=float, required=True, help='microns per prediction pixel')
    for q in (h, s): q.add_argument('--out', type=Path, required=True); q.add_argument('--pictures', type=int, default=0, help='save this many close views')
    a = ap.parse_args()
    if a.pictures < 0: raise SystemExit('--pictures must be 0 or more')
    if a.out.exists() and not a.out.is_dir(): raise SystemExit(f'{a.out} is a file. Give a folder for the results')
    rows, notes = herculex(a.level, a.reader) if a.mode == 'herculex' else surface(a)
    try: a.out.mkdir(parents=True, exist_ok=True)
    except OSError as e: raise SystemExit(f'cannot make the folder {a.out}: {e.strerror}')
    normal = choose([r for r in rows if r['normal']]); extra = choose([r for r in rows if not r['normal']], normal, kind=lambda r: bool(r['warning']))   # up to 40 without a warning and 40 with one
    found = len(extra); extra = [r for r in extra if round(r['share'], 4) > 0]   # HerculeX's own list above is left as it is
    if found > len(extra): notes['no_strong_ink'] = found - len(extra)
    clean = lambda r: {k: (round(v, 4) if k == 'share' else v) for k, v in r.items() if k not in ('ink', 'scan', 'agreed')} | dict(width_mm=20, height_mm=20)
    (a.out / 'second-look.json').write_text(json.dumps(dict(tool='second-look', version=2, mode=a.mode, summary=notes | dict(normal=len(normal), second_look=len(extra)), normal=[clean(r) for r in normal], second_look=[clean(r) for r in extra]), indent=1) + '\n')
    keys = ['share', 'why', 'warning', 'here', 'other', 'written', 'scrambled', 'unit', 'piece', 'x_mm', 'y_mm', 'picture_x', 'picture_y', 'picture_side', 'mirrored', 'upside_down', 'scroll_xyz']   # the same columns every time, blank where one does not apply
    with open(a.out / 'second-look.csv', 'w', newline='') as f:
        w = csv.DictWriter(f, ['rank'] + keys, extrasaction='ignore'); w.writeheader(); w.writerows(dict(clean(r), rank=i) for i, r in enumerate(extra, 1))
    if a.pictures: pictures(extra, a.out, a.pictures)
    print(f"normal list {len(normal)} places, second look {len(extra)} more. {notes}")
    count = lambda n: f"{n} place{'' if n == 1 else 's'}"
    if notes.get('missing'): print(f"Not checked: {notes['missing']} of {notes['pieces'] - notes['too_small']} pieces have no saved ink pictures.")
    if notes.get('too_heavy'): print(f"Left out, more than 25 percent strong ink: {count(notes['too_heavy'])}. That cutoff was set for Reader v3.")
    if notes.get('no_strong_ink'):
        print(f"Left out, no strong ink: {count(notes['no_strong_ink'])}.")
        if not extra: print('No strong ink found on the pieces left out. Nothing more to suggest.' if normal else 'No strong ink found. Nothing to suggest.')
    if 'reader' in notes: print(f"ink on the pieces left out: {notes['reader']}. The cutoffs were set for Reader v3 and are not tuned for this reader, so do not compare its shares with Reader v3's.")
    if 'other_side' in notes:
        stronger = ' The other side is stronger overall, check which side the ink is on.' if notes['other_side'] > notes['this_side'] else ''
        print(f"Whole-map strong ink: this side {notes['this_side']:.4f}, other side {notes['other_side']:.4f}.{stronger}")
    for i, r in enumerate(extra[:10], 1): print(f"  {i:2d}. {('piece %d' % r['piece']) if 'piece' in r else 'surface'}, share {r['share']:.3f}: {r['why']}" + (f". WARNING: {r['warning']}" if r['warning'] else ''))
    if len(extra) > 10: print(f"  {len(extra) - 10} more in {a.out / 'second-look.csv'}")


if __name__ == '__main__':
    main()
