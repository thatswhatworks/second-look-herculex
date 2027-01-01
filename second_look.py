#!/usr/bin/env python3
# Copyright (c) 2026 Matthew Gonzalez. MIT License, see LICENSE.
"""Second Look: places worth reading on papyrus that the normal suggestion list passed over.

  second_look.py herculex LEVEL_FOLDER --out DIR        a finished HerculeX scan: .../unwrapping/level/SCROLL/SCAN
  second_look.py herculex LEVEL_FOLDER --out DIR --reader studio     what HerculeX left out, in another reader's saved ink
  second_look.py surface --prediction P.tif --tifxyz DIR --um 2.401 --out DIR [--other-side Q.tif]
                                                     any ink prediction on a tifxyz surface
                                                     (TIFF or .npy; with ink-sdk give probability.npy, not preview.tif)

The normal list is rebuilt first and never changed. Extra places follow, ranked the same way by default, each with the reason
its piece was passed over and, where one applies, a warning to check before trusting it. A warning never removes a
place. No ink reader is run and nothing in the input folder is written.

The window, ranking, spacing and orientation rules are ported from HerculeX (viewer/window_proposals.c,
viewer/sheet_tiles.c, ink/ink.h), Copyright (c) 2026 Adam Betka, MIT License. See THIRD-PARTY.md.
"""
import argparse, csv, datetime, hashlib, json, math, os, re, shutil, sys, tempfile
from decimal import Decimal, InvalidOperation
from fractions import Fraction
from pathlib import Path
import numpy as np
from PIL import Image

Image.MAX_IMAGE_PIXELS = None
CELL, SIDE, JUMP, MOST = .15, 133, 33, 40        # mm per cell, cells per window (19.95 mm), cells per move (4.95 mm), places
STRIP_H, STRIP_W = 67, 133                       # ~10.05 mm high x 19.95 mm wide horizontal strip
SMALL_SIDE = 67                                  # ~10.05 mm x 10.05 mm small square
SHAPES = {
    'square': (SIDE, SIDE, 20, 20),
    'strip': (STRIP_H, STRIP_W, 10, 20),
    'small-square': (SMALL_SIDE, SMALL_SIDE, 10, 10),
}
STRONG, HEAVY = 235, .25                         # grey level of strong ink; windows with more than this share are dropped
MIN_OVERLAP = .5                                 # minimum shared valid support fraction to compare --other-side in a window
RIM = (2, 4, 5, 5, 6, 6, 6, 6, 6, 5, 5, 4, 2)    # 1 mm disc, in cells
OWN = 'reader-v3'                                # HerculeX's default ink reader, the only one its suggestion list reads


def total(a, dtype=np.float64):
    return np.pad(a.astype(dtype), ((1, 0), (1, 0))).cumsum(0).cumsum(1)


def box(t, y, x, h, w):
    return t[y + h, x + w] - t[y, x + w] - t[y + h, x] + t[y, x]


def interior(empty):
    """Remove the rim of gaps in this region, or the original sheet corner if gap-free."""
    h, w = empty.shape
    if not empty.any():
        yy, xx = np.ogrid[:h, :w]
        return (xx * xx + (yy + 1) ** 2) * CELL * CELL > 1
    # A row prefix sum tests each horizontal span of the 1 mm disc.
    prefix = np.pad(empty, ((0, 0), (1, 0))).cumsum(axis=1)
    near = np.zeros_like(empty)
    col = np.arange(w)
    for dy, radius in zip(range(-6, 7), RIM):
        start, stop = max(0, -dy), min(h, h - dy)
        if stop <= start:
            continue
        rows = prefix[start + dy:stop + dy]
        left, right = np.maximum(col - radius, 0), np.minimum(col + radius + 1, w)
        near[start:stop] |= rows[:, right] != rows[:, left]
    return ~near


def window_sums(empty, layers, side_h, side_w, jy, jx, surface):
    """Yield interior cell count and layer sums. HerculeX uses piece-wide margins."""
    h, w = empty.shape
    # Only HerculeX sums fractional cell scores. Surface prefixes and
    # window-local reductions contain integer counts, including at gaps.
    dtype = np.int64 if surface else np.float64
    inner = interior(np.zeros_like(empty) if surface else empty)
    cover = total(inner, dtype)
    tables = [total(np.where(inner, layer, 0), dtype) for layer in layers]
    holes = total(empty, np.int64) if surface else None
    for y in range(0, h - side_h + 1, jy):
        for x in range(0, w - side_w + 1, jx):
            if surface and box(holes, y, x, side_h, side_w):
                # A hole outside this window cannot switch its corner rule or cast a rim into it.
                region = np.s_[y:y+side_h, x:x+side_w]
                inner = interior(empty[region])
                n = int(inner.sum())
                sums = [layer[region].sum(where=inner, dtype=np.int64) for layer in layers]
            else:
                n = int(box(cover, y, x, side_h, side_w))
                sums = [box(t, y, x, side_h, side_w) for t in tables]
            yield y, x, n, sums


def windows(strong, held, um, heavy=None, other=None, other_held=None, side_h=SIDE, side_w=SIDE, jump_y=None, jump_x=None, with_metrics=False, support=None):
    """Every allowed window on one piece: (share, row, column) in cells, plus
    (other_share, here_shared_share, here_px, other_px, shared_px, here_valid_px) when `other` is given,
    and optionally a trailing metrics dict when `with_metrics=True`.
    `strong`, `held`, `other` and `other_held` are true/false pictures. Windows dropped for too much strong ink go into `heavy`."""
    step = int(np.rint(CELL / um)) if um > 0 else 0
    if step < 1: raise SystemExit(f'pixel size {um} mm is too large for this method')
    h, w = held.shape[0] // step, held.shape[1] // step
    if h < side_h or w < side_w: return [], step
    jy = (JUMP if side_h == SIDE else max(1, side_h // 4)) if jump_y is None else jump_y
    jx = (JUMP if side_w == SIDE else max(1, side_w // 4)) if jump_x is None else jump_x
    cells = lambda a: a[:h * step, :w * step].reshape(h, step, w, step).sum((1, 3))
    held_cells = cells(held)
    empty = held_cells * 2 <= step * step
    factor = support[4] if support is not None else 1
    # A strong pooled block contributes only its supported source pixels.
    here_cells = cells(strong if support is None or factor == 1 else strong * support[0])
    surface = support is not None
    if surface:
        usable = cells(support[0])
        layers = [here_cells, usable]
        if with_metrics:
            held_px_all_t = total(usable, np.int64)  # includes the rim for area budgets
        if other is not None:
            layers.extend(cells(values) for values in support[1:4])
    else:
        layers = [here_cells / (step * step)]
        if with_metrics:
            held_px_all_t = total(held_cells)
            layers.append(here_cells)
        if other is not None:
            shared = held if other_held is None else (held & other_held)
            layers.extend(cells(values) for values in (held, shared, strong & shared, other & shared))
    out = []
    cell_area_cm2 = (CELL * CELL) / 100.0
    px_area_cm2 = (um / factor) ** 2 / 100.0
    win_cells = side_h * side_w
    for y, x, n, sums in window_sums(empty, layers, side_h, side_w, jy, jx, surface):
        if n * 2 < win_cells:
            continue
        if surface:
            ink_px, area_px = map(int, sums[:2])
            if not area_px:
                continue
            allowed = 4 * ink_px <= area_px
            share = ink_px / area_px
        else:
            mass_sum = sums[0]
            share = mass_sum / n
            allowed = share <= HEAVY
        if allowed:
            extra_m = None
            if with_metrics:
                valid_px = int(box(held_px_all_t, y, x, side_h, side_w))
                strong_in_px = ink_px if surface else int(sums[1])
                win_px = side_h * side_w * step * step * factor * factor
                extra_m = dict(
                    valid_px=valid_px,
                    valid_area_cm2=round(valid_px * px_area_cm2, 4),
                    valid_area_cm2_exact=float(valid_px * px_area_cm2),
                    inner_area_cm2=round(float(n) * cell_area_cm2, 4),
                    strong_interior_px=strong_in_px,
                    strong_interior_mm2=round(strong_in_px * (um / factor) ** 2 if surface
                                              else float(mass_sum) * CELL * CELL, 4),
                    papyrus_gap_fraction=round(1.0 - (valid_px / win_px), 4) if win_px else 0.0,
                    center_dist_cells=float(np.hypot((y + side_h / 2.0) - h / 2.0, (x + side_w / 2.0) - w / 2.0)),
                )
                if surface:
                    extra_m['usable_interior_px'] = area_px
            if other is not None:
                hv, sv, hp, op = map(int, sums[-4:])
                if sv > 0 and sv * 2 >= hv:
                    os_val = float(op / sv)
                    hs_val = float(hp / sv)
                else:
                    os_val = None
                    hs_val = None
                rec = (float(share), y, x, os_val, hs_val, hp, op, sv, hv)
                out.append(rec + (extra_m,) if with_metrics else rec)
            else:
                rec = (float(share), y, x)
                out.append(rec + (extra_m,) if with_metrics else rec)
        elif heavy is not None: heavy.append((float(share), y, x))
    return out, step


def _same_piece(a, b):
    return 'piece' in a and 'piece' in b and a.get('unit') == b.get('unit') and a.get('piece') == b.get('piece')


def overlaps(a, b, tol=0.02):
    """True if two candidate windows overlap physically on the same piece or in a shared coordinate frame.
    Never assumes two unrelated pieces without a shared coordinate frame share an origin."""
    same_p = _same_piece(a, b)
    fa, fb = a.get('coord_frame'), b.get('coord_frame')
    same_frame = fa is not None and fb is not None and fa == fb
    if not same_p and not same_frame:
        return False
    ax, ay = float(a['x_mm']), float(a['y_mm'])
    aw, ah = float(a.get('width_mm', 20)), float(a.get('height_mm', 20))
    bx, by = float(b['x_mm']), float(b['y_mm'])
    bw, bh = float(b.get('width_mm', 20)), float(b.get('height_mm', 20))
    return (ax < bx + bw - tol and bx < ax + aw - tol and
            ay < by + bh - tol and by < ay + ah - tol)


def _tie_key(r):
    return (-round(float(r['x_mm']), 4), -round(float(r['y_mm']), 4),
            str(r.get('unit', '')), int(r.get('piece', -1)), str(r.get('shape', 'square')))


def rank_share(row):
    if 'usable_interior_px' in row:
        return Fraction(row['strong_interior_px'], row['usable_interior_px'])
    return row['share']


def has_ink(row):
    # Preserve the historical HerculeX filter, including for enhanced pieces.
    if 'piece' in row:
        return round(float(row['share']), 4) > 0
    return row.get('strong_interior_px', row['share']) > 0


def choose(rows, taken=(), most=MOST, kind=lambda r: 0):
    """Best first, each at least 20 mm from every other on one axis, as HerculeX does. Up to `most` of each kind, so one kind cannot crowd out another."""
    rows = sorted(rows, key=lambda r: (-r['agreed'], -rank_share(r), -r['x_mm'], -r['y_mm'])); kept = []; seen = [(t['x_mm'], t['y_mm']) for t in taken]; left = {kind(r): most or len(rows) for r in rows}
    for r in rows:
        if not any(left.values()): break
        if not left[kind(r)]: continue
        if all(abs(x - r['x_mm']) >= 20 or abs(y - r['y_mm']) >= 20 for x, y in seen):
            r = dict(r, x_mm=round(r['x_mm'], 2), y_mm=round(r['y_mm'], 2)); kept.append(r); seen.append((r['x_mm'], r['y_mm'])); left[kind(r)] -= 1
    return kept


def _area_exact(r):
    # Preserve historical reporting arithmetic. Only _budget_area controls eligibility.
    if 'valid_area_cm2_exact' in r:
        return float(r['valid_area_cm2_exact'])
    if 'valid_area_cm2' in r:
        return float(r['valid_area_cm2'])
    return float(r.get('width_mm', 20)) * float(r.get('height_mm', 20)) / 100.0


def _area_limit(value):
    if value is None:
        return None
    if not math.isfinite(value) or value <= 0:
        raise ValueError('max_area_cm2 must be a finite positive number')
    return value if isinstance(value, Fraction) else Fraction(str(value))


def _budget_area(row):
    # Use the supported count including the rim. Python callers may instead
    # provide an explicit unrounded area, or just dimensions as before.
    if 'valid_px' in row and 'pixel_um' in row:
        return row['valid_px'] * (Fraction(str(row['pixel_um'])) / 10000) ** 2
    for field in ('valid_area_cm2_exact', 'valid_area_cm2'):
        if field in row:
            return Fraction(str(row[field]))
    return Fraction(str(row.get('width_mm', 20))) * Fraction(str(row.get('height_mm', 20))) / 100


def choose_rect(rows, taken=(), most=MOST, kind=lambda r: 0, score_fn=None, max_area_cm2=None):
    """Greedy non-overlapping selection for arbitrary rectangular windows using actual dimensions and shared coordinates.
    When `max_area_cm2` is given, enforces cumulative valid papyrus area <= `max_area_cm2` (avoiding rounding excess)."""
    limit = _area_limit(max_area_cm2)
    sfn = score_fn or rank_share
    ordered = sorted(rows, key=lambda r: (int(r.get('agreed', 0)), sfn(r), _tie_key(r)), reverse=True)
    kept = []; seen = list(taken); left = {kind(r): most or len(ordered) for r in ordered}
    used = 0
    for r in ordered:
        if not any(left.values()): break
        if not left[kind(r)]: continue
        if max_area_cm2 is not None and not has_ink(r):
            continue
        area = _budget_area(r) if limit is not None else 0
        if limit is not None and used + area > limit:
            continue
        if all(not overlaps(t, r) for t in seen):
            rc = dict(r, x_mm=round(float(r['x_mm']), 2), y_mm=round(float(r['y_mm']), 2))
            kept.append(rc); seen.append(rc); left[kind(r)] -= 1
            used += area
    return kept


def view_score(row):
    # All views of one surface have the same pixel size.
    if row.get('coord_frame') == 'surface' and 'strong_interior_px' in row:
        return int(row['strong_interior_px'])
    if 'strong_interior_mm2' in row:
        return float(row['strong_interior_mm2'])
    return float(row['share']) * float(row.get('width_mm', 20)) * float(row.get('height_mm', 20))


def choose_views(rows, views, taken=(), max_area_cm2=None, score_fn=None, require_exact_views=False):
    """Exact optimal 1-view or 2-view selection with O(N) memory and deterministic tie-breaking.
    Default objective: total strong interior area/pixels (strong_interior_mm2).
    Excludes duplicate physical coverage (including `taken`), enforces cumulative `max_area_cm2`,
    and allows fewer views if appropriate (unless `require_exact_views=True` and a compatible pair exists)."""
    if views not in (1, 2): raise ValueError('views must be 1 or 2')
    limit = _area_limit(max_area_cm2)
    sfn = score_fn or view_score
    eligible = []
    for r in rows:
        if not has_ink(r): continue
        area = _budget_area(r) if limit is not None else 0
        if limit is not None and area > limit: continue
        if any(overlaps(t, r) for t in taken): continue
        eligible.append((sfn(r), _tie_key(r), area, r))
    if not eligible: return []
    eligible.sort(key=lambda item: (item[0], item[1]), reverse=True)
    best_single_score, _, _, best_single = eligible[0]
    if views == 1 or len(eligible) == 1:
        return [dict(best_single, x_mm=round(float(best_single['x_mm']), 2), y_mm=round(float(best_single['y_mm']), 2))]
    n = len(eligible)
    scores = [e[0] for e in eligible]
    ties = [e[1] for e in eligible]
    areas = [e[2] for e in eligible]
    cands = [e[3] for e in eligible]
    best_score = -float('inf') if require_exact_views else best_single_score
    best_sel = [best_single]
    best_pair_tie = None
    found_pair = False
    eps = 0 if all(isinstance(score, int) for score in scores) else 1e-12
    for i in range(n - 1):
        if scores[i] + scores[i + 1] < best_score - eps:
            break
        si, ci, ti = scores[i], cands[i], ties[i]
        for j in range(i + 1, n):
            ps = si + scores[j]
            if ps < best_score - eps:
                break
            if limit is not None and areas[i] + areas[j] > limit:
                continue
            if overlaps(ci, cands[j]):
                continue
            pt = (ti, ties[j])
            if (not found_pair and require_exact_views) or ps > best_score + eps or (abs(ps - best_score) <= eps and (len(best_sel) < 2 or best_pair_tie is None or pt > best_pair_tie)):
                best_score = ps
                best_sel = [ci, cands[j]]
                best_pair_tie = pt
                found_pair = True
            if j + 1 < n and scores[j + 1] < scores[j] - eps:
                break
    return [dict(r, x_mm=round(float(r['x_mm']), 2), y_mm=round(float(r['y_mm']), 2)) for r in best_sel]


def location_checks_herculex(side, gap_frac=None):
    """Per-location provenance for HerculeX mode: piece-wide samples cannot clear a particular location."""
    written = side.get('written')
    if written:
        far = written == 'far'
        here = float(side.get('far' if far else 'near') or 0)
        other = side.get('near' if far else 'far')
        rev = dict(
            status='piece_sample_only',
            detail='HerculeX only saves piece-wide sample scores, not a reverse reading at this exact window; piece-wide samples cannot clear this location',
            piece_here=round(here, 4),
            piece_other=None if other is None else round(float(other), 4),
        )
        scr = dict(
            status='piece_sample_only',
            detail='HerculeX only saves a piece-wide scrambled score, not a check at this exact window; piece-wide samples cannot clear this location',
            piece_scrambled=round(float(side.get('scrambled') or 0), 4),
        )
        if side.get('scrambled') is None:
            scr = dict(status='not_checked',detail='the scrambled check is missing',piece_scrambled=None)
        if other is None or side.get('far' if far else 'near') is None:
            rev = dict(status='not_checked',detail='missing side score')
    else:
        rev = dict(status='not_checked', detail='no side record saved for this piece')
        scr = dict(status='not_checked', detail='no scrambled-depth record saved for this piece')
    crack = dict(status='not_checked', detail='no aligned 3D CT crop provided for this location')
    if gap_frac is not None:
        crack['papyrus_gap_fraction'] = round(float(gap_frac), 4)
    return dict(reverse_reading=rev, crack_check=crack, scrambled_depth=scr)


def location_checks_surface(other_info=None, ct_info=None, gap_frac=None):
    """Per-location provenance for surface mode: distinguishes local reverse reading, aligned CT crack check, and scrambled-depth check."""
    if other_info is None:
        rev = dict(status='not_checked', detail='no --other-side map provided')
    elif other_info['other'] is None:
        rev = dict(
            status='could_not_check',
            detail=other_info['detail'],
            comparable=other_info['comparable'],
            alignment=other_info['alignment'],
        )
    else:
        rev = dict(
            status='checked',
            detail=other_info['detail'],
            here=other_info['here'],
            other=other_info['other'],
            comparable=other_info['comparable'],
            alignment=other_info['alignment'],
        )
    if ct_info is None:
        crack = dict(status='not_checked', detail='no aligned CT crop provided (--ct-crop not given)')
    else:
        crack = dict(
            status='checked',
            detail=ct_info['detail'],
            void_fraction=ct_info['void_fraction'],
            dark_crack_fraction=ct_info['dark_crack_fraction'],
            alignment=ct_info['alignment'],
        )
    if gap_frac is not None:
        crack['papyrus_gap_fraction'] = round(float(gap_frac), 4)
    scr = dict(status='not_checked', detail='no scrambled-depth check on a plain surface')
    return dict(reverse_reading=rev, crack_check=crack, scrambled_depth=scr)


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
    if side.get('scrambled') is None: say.append('the scrambled check is missing')
    if side.get('far' if side['written']=='far' else 'near') is None: say.append("this side's score is missing")
    if noise > .01: say.append(f'the reader also marked scrambled papyrus ({noise:.3f}, limit 0.010)')
    if side.get('near' if side['written'] == 'far' else 'far') is None: say.append('no score saved for the other side')
    if side.get('far' if side['written']=='far' else 'near') is None: return '; '.join(say)
    if other > here: say.append('the other side scored higher than this side, check which side the ink is on')
    elif other > .4 * here: say.append(f'the other side scored {other / here:.0%} of this side (limit 40%), check which side the ink is on')
    return '; '.join(say)


def read_record(path, data=None):
    """Reject nonstandard constants and numbers outside the finite float range."""
    def finite(token):
        number = float(token)
        if not np.isfinite(number):
            raise ValueError('non-finite number')
        return number

    try:
        raw = path.read_bytes() if data is None else data
        return json.loads(raw.decode('utf-8'),
                          parse_float=finite, parse_constant=finite)
    except ValueError as exc:
        raise SystemExit(f'Invalid JSON in {path}: {exc}') from exc


def result_json(record, indent):
    try:
        return json.dumps(record, indent=indent, allow_nan=False) + '\n'
    except ValueError as exc:
        raise SystemExit(f'Cannot save invalid JSON: {exc}') from exc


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
    if kind == 'f' and p.dtype.itemsize > 8:
        p = p.astype(np.float64)
    if array and kind == 'f':                    # ink readers mark pixels off the papyrus as NaN
        if np.isnan(p).all(): raise SystemExit(f'{path} holds no values at all, only NaN')
        low, top = np.nanmin(p), np.nanmax(p)
    else: low, top = p.min(), p.max()
    if kind == 'f':
        if not (np.isfinite(low) and np.isfinite(top)): raise SystemExit(f'{path} holds infinity. Use 0 to 1, with NaN only off the papyrus' if array else f'{path} holds NaN or infinity. Save those pixels as 0')
        if low < 0 or top > 1: raise SystemExit(f'{path} holds {low:g} to {top:g}. A decimal ink map must run from 0 to 1')
        if top == 1 and not np.any((p > 0) & (p < 1)):
            raise SystemExit(f'{path} looks like a binary mask. Supply probabilities before thresholding.')
        return p, 1.
    if kind != 'u' or p.dtype.itemsize > 2: raise SystemExit(f'{path} is {p.dtype}. Use uint8 (0 to 255), uint16 (0 to 65535) or float (0 to 1)')
    if 0 < top < (256 if p.dtype.itemsize == 2 else 2): raise SystemExit(f'{path} is {p.dtype} but never goes above {top}, so its scale is unclear. Save it full range, 0 to {np.iinfo(p.dtype).max}')
    if top == np.iinfo(p.dtype).max and not np.any((p > 0) & (p < top)):
        raise SystemExit(f'{path} looks like a binary mask. Supply the original confidence map.')
    return p, float(np.iinfo(p.dtype).max)


def preview_grey(values, peak):
    return np.rint(np.nan_to_num(values.astype(np.float32)) * (255 / peak)).astype(np.uint8)


def shown(path):
    """Compatibility view of the original prediction, without a surface mask."""
    return preview_grey(*prediction(path))


def faces(level, reader):
    """HerculeX's folder of saved pictures for one ink reader."""
    return level / 'faces' / ('level-0' if reader == OWN else f'level-0-{reader}')


def _shape_spec(name):
    if name not in SHAPES: raise SystemExit(f'unknown shape "{name}"; choose square, strip, small-square or auto')
    return SHAPES[name]


def _load_ct_crop(path, target_shape, pred_path):
    """Load an aligned 2D CT crop (TIFF or .npy) for local crack checking. Refuses mismatched shapes or alignment conflicts."""
    path = Path(path); array = path.suffix.lower() == '.npy'
    try:
        if array:
            ct = np.load(path, allow_pickle=False); assert isinstance(ct, np.ndarray)
        else:
            import tifffile
            ct = tifffile.imread(path)
    except Exception as e:
        raise SystemExit(f'cannot read CT crop {path}: {e}')
    ct = ct.squeeze() if ct.ndim > 2 else ct
    if ct.ndim != 2 or ct.shape != target_shape:
        raise SystemExit(f'CT crop {ct.shape} and prediction {target_shape} must have the same 2D shape')
    _check_other_alignment(pred_path, path, 'CT crop')
    return ct.astype(np.float32)


def grid(strong,held,um,shape,enhanced,other=None,other_held=None,support=None):
    for use in (('square','strip') if shape=='auto' else (shape,)):
        sh,sw,_,_=_shape_spec(use)
        over=[]
        found,step=windows(strong,held,um,over,other,other_held,side_h=sh,side_w=sw,
                           with_metrics=enhanced,support=support)
        if found or over: break
    return use,found,step,over


def herculex(level, reader=OWN, shape='square', enhanced=False, layout_bytes=None):
    if layout_bytes is None:
        if not (level / 'sheet/layout.json').exists(): raise SystemExit(f'no sheet/layout.json in {level}. Give the scan folder: .../unwrapping/level/SCROLL/SCAN')
        layout_bytes = (level / 'sheet/layout.json').read_bytes()
    folder, mine = faces(level, OWN), faces(level, reader)
    if reader != OWN and (not re.fullmatch(r'[A-Za-z0-9._-]+', reader) or not mine.is_dir()):
        have = sorted(d.name.removeprefix('level-0-').replace('level-0', OWN) for d in level.glob('faces/level-0*') if d.is_dir())
        raise SystemExit(f'no saved results for reader "{reader}" in {level}. Readers saved here: {", ".join(have) or "none"}')
    none = f"No {'Reader v3' if reader == OWN else f'Reader v3 or {reader}'} ink pictures found in this scan, so nothing was checked. Run HerculeX's ink reader first."
    if any(folder.glob('*/piece-*-ink.png')) and not any(folder.glob('*/piece-*-taught.png')):
        raise SystemExit("This scan has HerculeX's plain ink pictures only. The Reader v3 sample filter does not apply, so Second Look has nothing to add.")
    if not any(any(d.glob('*/piece-*-taught.png')) for d in (folder, mine)): raise SystemExit(none)
    if not any(mine.glob('*/piece-*-taught.png')): raise SystemExit(f'the folder for {reader} holds no ink pictures: {mine}')
    layout = read_record(level / 'sheet/layout.json', layout_bytes)
    pieces = layout.get('pieces') if isinstance(layout, dict) else None
    if not isinstance(pieces, list) or not pieces:
        raise SystemExit('layout.json needs a nonempty pieces list')
    exact_pieces = None
    for index, piece in enumerate(pieces):
        if (not isinstance(piece, dict) or not isinstance(piece.get('unit'), str)
                or not piece['unit'].strip() or 'piece' not in piece
                or isinstance(piece['piece'], bool)):
            raise SystemExit('layout.json needs a unit and a non-Boolean piece identifier for each piece')
        try:
            if isinstance(piece['piece'], float):
                # Recover the original numeric token before choosing a filename.
                # Leave the ordinary float parsing of geometry and metadata alone.
                if exact_pieces is None:
                    exact_pieces = json.loads(layout_bytes.decode('utf-8'), parse_float=str)['pieces']
                value = Decimal(exact_pieces[index]['piece'])
                if value != value.to_integral_value():
                    raise ValueError
                piece['piece'] = int(value)
            else:
                int(piece['piece'])
        except (ValueError, TypeError, OverflowError, InvalidOperation):
            raise SystemExit('layout.json contains an invalid piece identifier') from None
    rows = []; spots = []; notes = dict(pieces=0, passed=0, skipped=0, too_small=0, missing=0)
    too_short = 0
    own_sides = folder.is_dir(); sides = orient(pieces, folder if own_sides else mine)   # turned as HerculeX turns its own strip
    for p, side in zip(pieces, sides):
        name = Path(p['unit']) / f"piece-{int(p['piece']):04d}"; stem = folder / name; notes['pieces'] += 1
        if p['width_mm'] < 10 or p['height_mm'] < 10:
            notes['too_small'] += 1
            too_short += 1
            continue
        if not own_sides: side = {}                 # HerculeX's own list never reads another reader's records
        ok, why, here, other = verdict(side); warning = caution(side)
        listed = ok and Path(f'{stem}-taught.png').exists() and Path(f'{stem}.png').exists()
        seen_side = side
        if reader != OWN and not listed:            # left out by HerculeX: look in the chosen reader's pictures
            stem = mine / name; f = Path(f'{stem}-taught-side.json'); seen_side = json.loads(f.read_text()) if f.exists() else {}
            if not side: why = 'HerculeX has no Reader v3 result for this piece'
            warning = caution(seen_side)
            if side.get('written') and seen_side.get('written') and side['written'] != seen_side['written']:
                warning = '; '.join(filter(None, [warning, 'this reader chose the other side from Reader v3, check the position']))
            if warning: warning = f'{reader}: {warning}'
        ink, scan = Path(f'{stem}-taught.png'), Path(f'{stem}.png')
        if not ink.exists() or not scan.exists(): notes['missing'] += 1; continue
        notes['passed' if listed else 'skipped'] += 1
        a, b = grey(ink), grey(scan)
        if a.shape != b.shape: raise SystemExit(f'{ink} and {scan.name} are different sizes, {a.shape} and {b.shape}. The scan may be half written')
        H, W = a.shape; fr, fc = bool(p.get('flip_rows')), bool(p.get('flip_cols'))
        a, b = [(q[::-1] if fr else q)[:, ::-1] if fc else (q[::-1] if fr else q) for q in (a, b)]
        margin = 2 * p['um'] * p['stride']
        fibre = (side.get('fibres') or {}).get('face')
        if listed:
            use_shape = 'square'
            sh, sw, hmm, wmm = SHAPES['square']
            over = []; found, step = windows(a >= STRONG, b != 0, p['um'], over, with_metrics=True)
        else:
            use_shape,found,step,over = grid(a>=STRONG,b!=0,p['um'],shape,True)
            sh,sw,hmm,wmm=SHAPES[use_shape]
        if not found and not over:
            step_check = max(1,round(CELL/p['um']))
            if H < sh * step_check or W < sw * step_check:
                too_short += 1
        spots += [(s, p['x_mm'] - margin + x * CELL, p['y_mm'] - margin + y * CELL) for s, y, x in over]
        size_h, size_w = sh * step, sw * step
        for item in found:
            share, y, x = item[:3]
            r0, c0 = y * step, x * step   # back to the saved picture's own pixels
            row = dict(share=share, agreed=int(listed and fibre is not None and fibre == side.get('written')), normal=listed, why=why, warning=warning, here=here, other=other, written=side.get('written') or '', scrambled=float(side.get('scrambled') or 0), unit=p['unit'], piece=int(p['piece']),
                       x_mm=p['x_mm'] - margin + x * CELL, y_mm=p['y_mm'] - margin + y * CELL,
                       picture_x=W - c0 - size_w if fc else c0, picture_y=H - r0 - size_h if fr else r0, picture_side=size_w, mirrored=fc, upside_down=fr, um=p['um'] * 1000, ink=str(ink), scan=str(scan))
            if side.get('scrambled') is None: row['scrambled'] = None
            if side.get('far' if side.get('written')=='far' else 'near') is None:
                row['here'] = None
                if side.get('written') and not listed: row['why'] = "this side's score is missing"
            if side.get('near' if side.get('written')=='far' else 'far') is None: row['other'] = None
            # Python selectors also consume rows from calls without enhanced output.
            m = item[-1]
            row |= dict(coord_frame='sheet', valid_px=m['valid_px'],
                        pixel_um=str(Fraction(str(p['um'])) * 1000))
            if enhanced or use_shape != 'square':
                row |= dict(width_mm=wmm, height_mm=hmm, picture_w=size_w, picture_h=size_h, shape=use_shape, piece_area_mm2=round(float(p.get('area', 0.)), 2))
            if enhanced:
                row |= dict(valid_area_cm2=m['valid_area_cm2'], valid_area_cm2_exact=m['valid_area_cm2_exact'],
                            strong_interior_px=m['strong_interior_px'])
            row['strong_interior_mm2'] = m['strong_interior_mm2']
            if enhanced:
                row['center_dist_cells'] = m['center_dist_cells']
                row['checks'] = location_checks_herculex(seen_side if reader != OWN and not listed else side, gap_frac=m['papyrus_gap_fraction'])
            rows.append(row)
    if not notes['passed'] + notes['skipped'] and notes['missing']: raise SystemExit(none)
    if too_short > notes['too_small']: notes['too_short_including_small'] = too_short
    return rows, too_heavy(spots, notes if reader == OWN else notes | dict(reader=reader))


def _tiff_meta(path):
    """Return basic orientation/resolution tags from a TIFF if present, else {}."""
    path = Path(path)
    if path.suffix.lower() == '.npy': return {}
    try:
        import tifffile
        with tifffile.TiffFile(path) as tf:
            tags = tf.pages[0].tags
            meta = {}
            for k in ('Orientation', 'XResolution', 'YResolution', 'ResolutionUnit'):
                if k in tags:
                    v = tags[k].value
                    if isinstance(v, tuple) and len(v) == 2 and v[1]: v = v[0] / v[1]
                    meta[k] = v
            return meta
    except Exception:
        return {}


def _check_other_alignment(p_path, q_path, what='other-side'):
    """Detect known alignment conflicts between --prediction and a second picture of the same surface."""
    if Path(p_path).resolve() == Path(q_path).resolve():
        raise SystemExit(f'{what} is the same file as prediction; give ' + ('the opposite-direction map' if what == 'other-side' else 'the CT picture'))
    m1, m2 = _tiff_meta(p_path), _tiff_meta(q_path)
    if m1 and m2:
        if 'Orientation' in m1 and 'Orientation' in m2 and m1['Orientation'] != m2['Orientation']:
            raise SystemExit(f'alignment conflict: prediction has TIFF Orientation {m1["Orientation"]} but {what} has {m2["Orientation"]}')
        per_cm = [{2: 1 / 2.54, 3: 1.}.get(int(m.get('ResolutionUnit', 1))) for m in (m1, m2)]   # no unit means no claim about size
        for k in ('XResolution', 'YResolution'):
            if all(per_cm) and m1.get(k) and m2.get(k):
                a, b = float(m1[k]) * per_cm[0], float(m2[k]) * per_cm[1]
                if abs(a - b) > 0.01 * max(abs(a), abs(b)):
                    raise SystemExit(f'alignment conflict: prediction and {what} TIFF {k} differ ({a:g} vs {b:g} pixels per cm)')


def surface_grid(folder, maps):
    """A mask can exclude a vertex, never reinstate a missing coordinate."""
    import tifffile
    paths = [folder / f'{axis}.tif' for axis in 'xyz']
    try:
        xyz = [tifffile.imread(path) for path in paths]
    except Exception as exc:
        raise SystemExit(f'cannot read x.tif, y.tif and z.tif in {folder}: {exc}') from exc
    shape = xyz[0].shape
    if len(shape) != 2 or not xyz[0].size or any(v.shape != shape for v in xyz):
        raise SystemExit('x, y and z must be flat and the same shape')
    ok = np.ones(shape, bool)
    for path, v in zip(paths, xyz):
        if v.dtype.kind not in 'uif' or not np.isfinite(v).all():
            raise SystemExit(f'{path} contains non-finite or non-real coordinates')
        ok &= v > 0

    mask_path = folder / 'mask.tif'
    masked = mask_path.exists() or mask_path.is_symlink()
    if masked:
        try:
            with tifffile.TiffFile(mask_path) as tif:
                if len(tif.pages) != 1:
                    raise ValueError('expected one mask plane')
                mask = tif.asarray()
        except Exception as exc:
            raise SystemExit(f'cannot read mask.tif: {exc}') from exc
        if mask.shape != shape or mask.dtype.kind not in 'buif' or not np.isfinite(mask).all():
            raise SystemExit(f'mask.tif must be one finite 2D grid matching XYZ {shape}, got {mask.shape}')
        ok &= mask > 0
        paths.append(mask_path)
    # The grid may be coarser. Only compare orientation, never its pixel size.
    orientations = {_tiff_meta(path).get('Orientation') for path in (*maps, *paths) if path is not None}
    if len(orientations - {None}) > 1:
        raise SystemExit('alignment conflict: TIFF orientations differ across prediction, XYZ or mask.tif')
    return xyz, ok, masked


def grid_index(pixel, size, vertices):
    """Map an original pixel center to the assumed full-extent grid."""
    return ((2 * pixel + 1) * vertices) // (2 * size)


# Exactly 1/4 + (1/2) * 235/255. Its nearest binary64 value is the
# first representable probability above the rational threshold.
SURFACE_CUT = Fraction(255 + 2 * STRONG, 4 * 255)


def strong_pixels(values, peak, cut):
    if values.dtype.kind == 'u':
        threshold = SURFACE_CUT if cut == float(SURFACE_CUT) else Fraction(str(cut))
        return values >= math.ceil(int(peak) * threshold)
    return values.astype(np.float64, copy=False) >= peak * cut


def strong_blocks(blocks, count, peak, cut):
    """Compare supported sums without letting reduction order decide a tie."""
    if cut != float(SURFACE_CUT):  # custom thresholds supplied by Python callers
        if blocks.dtype.kind == 'u':
            # Compare integer sums against the same decimal cutoff as single
            # pixels. Only distinct support counts need an exact ceiling.
            sizes, index = np.unique(count, return_inverse=True)
            target = int(peak) * Fraction(str(cut))
            minimum = np.array([math.ceil(int(n) * target) for n in sizes])
            return blocks.sum((1, 3), dtype=np.int64) >= minimum[index].reshape(count.shape)
        return blocks.sum((1, 3), dtype=np.float64) >= count * (peak * cut)
    num, den = SURFACE_CUT.numerator, SURFACE_CUT.denominator
    if blocks.dtype.kind == 'u':
        return blocks.sum((1, 3), dtype=np.int64) * den >= count * (num * int(peak))

    # Bound the true sum between two integer sums. Scaling by a power of
    # two is exact. Each truncation loses less than one unit. Keep enough
    # headroom for the block size and the denominator in signed int64.
    size = blocks.shape[1] * blocks.shape[3]
    scale = 1 << (54 - size.bit_length())
    lower = (blocks.astype(np.float64, copy=False) * scale).astype(np.int64).sum((1, 3))
    target = count * (num * scale)
    passed = lower * den >= target
    uncertain = ~passed & ((lower + count) * den > target)
    # Only borderline blocks need the exact binary fractions stored on disk.
    if uncertain.any():
        # Constant near-threshold predictions can fill an entire large map.
        low = blocks.min((1, 3))
        high = blocks.max((1, 3))
        passed[uncertain & (low >= cut)] = True
        uncertain &= (low < cut) & (high >= cut)
    for y, x in zip(*np.nonzero(uncertain)):
        mass = sum(Fraction(float(v)) for v in blocks[y, :, x, :].flat)
        passed[y, x] = mass >= int(count[y, x]) * SURFACE_CUT
    return passed


def source_counts(p, peak, other, other_peak, ok, factor, cut):
    """Compatibility wrapper for callers requesting counts without the maps."""
    _, _, support, totals = surface_pixels(p, peak, other, other_peak, ok, factor, cut)
    if factor == 1 and other is None:
        support = (support[0].astype(np.uint16), *support[1:])
    return support, totals


def surface_pixels(p, peak, other, other_peak, ok, factor, cut):
    """Pool only supported pixels. Retain original counts for area and paired comparisons."""
    h, w = p.shape
    H, W = h // factor, w // factor
    gx = grid_index(np.arange(w), w, ok.shape[1])
    held = np.empty((H, W), bool)
    strong = np.empty_like(held)
    dtype = np.uint16 if factor <= 255 else np.uint32
    n = 4 if other is not None else (1 if factor > 1 else 0)
    arrays = [np.empty((H, W), dtype=dtype) for _ in range(n)]
    totals = [0]*5
    for first in range(0, h, 128*factor):
        stop = min(first + 128*factor, h)
        gy = grid_index(np.arange(first, stop), h, ok.shape[0])
        a = p[first:stop]
        valid = ok[np.ix_(gy, gx)] & np.isfinite(a)
        masks = [valid]
        if other is not None or factor == 1:
            front = strong_pixels(a, peak, cut)
        if other is not None:
            b = other[first:stop]
            same = valid & np.isfinite(b)
            masks.extend([same, front & same, strong_pixels(b, other_peak, cut) & same])
            totals[4] += int((front & valid).sum())
        for i, mask in enumerate(masks):
            totals[i] += int(mask.sum())

        rows = (stop-first)//factor
        if not rows:
            continue
        dest = slice(first//factor, first//factor + rows)

        def blocks(values):
            return values[:rows*factor, :W*factor].reshape(rows, factor, W, factor)

        if factor == 1:
            held[dest] = valid
            strong[dest] = valid & front
            for array, mask in zip(arrays, masks):
                array[dest] = mask
            continue

        count = blocks(valid).sum((1, 3))
        held[dest] = count * 2 > factor * factor
        values = blocks(np.where(valid, a, 0))
        strong[dest] = held[dest] & strong_blocks(values, count, peak, cut)
        arrays[0][dest] = count
        for array, mask in zip(arrays[1:], masks[1:]):
            array[dest] = blocks(mask).sum((1, 3))
    arrays.extend([None] * (4-n))
    if not n:
        arrays[0] = held
    support = (*arrays, factor)
    return strong, held, support, totals


def window_center(p, xyz, ok, held, factor, cy, cx):
    """Use the central source pixel, never snap across a gap to another point."""
    mid = grid_index(cy, p.shape[0], ok.shape[0]), grid_index(cx, p.shape[1], ok.shape[1])
    if not (ok[mid] and np.isfinite(p[cy, cx]) and held[cy // factor, cx // factor]):
        return None
    position = [round(float(v[mid]), 1) for v in xyz]
    return position if min(position) > 0 else None


def surface(a, shape='square', enhanced=False, preview=None, pixel_um=None):
    if not np.isfinite(a.um) or not a.um > 0: raise SystemExit('--um must be the size of one prediction pixel in microns')
    p, peak = prediction(a.prediction); f = max(1, int(round(9.4 / a.um)))   # near HerculeX's pixel size
    p2, peak2 = None, None
    if a.other_side is not None:
        p2, peak2 = prediction(a.other_side)
        if p2.shape != p.shape: raise SystemExit(f'other-side map {p2.shape} and prediction {p.shape} must have the same shape')
        _check_other_alignment(a.prediction, a.other_side)
    ct_crop = None
    ct_med = 0.0
    if getattr(a, 'ct_crop', None) is not None:
        ct_crop = _load_ct_crop(a.ct_crop, p.shape, a.prediction)
        finite_pos = ct_crop[np.isfinite(ct_crop) & (ct_crop > 0)]
        ct_med = float(np.median(finite_pos)) if finite_pos.size else 0.0
    xyz, ok, masked = surface_grid(Path(a.tifxyz), (a.prediction, a.other_side, getattr(a, 'ct_crop', None)))
    if abs(p.shape[0] / p.shape[1] - ok.shape[0] / ok.shape[1]) > .01 * p.shape[0] / p.shape[1]: raise SystemExit(f'prediction {p.shape} and tifxyz {ok.shape} have different shapes; not stretched to fit')
    cut = float(SURFACE_CUT)
    strong, held, support, counts = surface_pixels(p, peak, p2, peak2, ok, f, cut)
    if preview is not None:
        # Keep precisely the map and vertex validity used for ranking.
        preview.update(p=p, peak=peak, ok=ok)
    um = a.um * f / 1000
    other_strong = None
    notes = dict(pieces=1, width_mm=round(p.shape[1] * a.um / 1000, 1), height_mm=round(p.shape[0] * a.um / 1000, 1),
                 usable_source_px=counts[0], surface_status='usable' if counts[0] else 'no_usable_papyrus',
                 corner_rule='gap_free_windows_only',
                 coordinate_rule='any zero or negative XYZ component means missing',
                 surface_mask='mask.tif (positive values only)' if masked else 'none',
                 surface_alignment='unverified (full extent and matching orientation assumed)')
    if p2 is not None:
        other_strong = True  # paired measurements come from original shared pixels
        held_n, shared_n, hp_all, op_all, front_all = counts
        notes['this_side_all'] = round(front_all/held_n,4) if held_n else None
        notes['other_side_comparable'] = round(shared_n/held_n,4) if held_n else 0.
        comparable = shared_n > 0 and shared_n*2 >= held_n
        notes['this_side'] = round(hp_all/shared_n,4) if comparable else None
        notes['other_side'] = round(op_all/shared_n,4) if comparable else None
        notes.update(here_strong_px=hp_all if comparable else None,
                     other_strong_px=op_all if comparable else None, shared_px=shared_n)
        notes['other_side_alignment'] = 'unverified (same shape only)'
    if ct_crop is not None:
        notes['ct_crop_alignment'] = 'unverified (same shape only)'
    # Even the plain square needs both counts for eligibility and exact ranking.
    use_shape, found, step, over = grid(strong, held, um, shape, True, other_strong, support=support)
    sh,sw,hmm,wmm=SHAPES[use_shape]
    if held.shape[0] // step < sh or held.shape[1] // step < sw: notes['too_small'] = 1
    rows = []
    for item in found:
        share, r, c = item[:3]
        pw, ph = sw * step * f, sh * step * f
        row = dict(share=share, usable_interior_px=item[-1]['usable_interior_px'],
                   strong_interior_px=item[-1]['strong_interior_px'], agreed=0, normal=False, why='plain surface, no HerculeX piece record', warning='no side or scrambled check on a plain surface', x_mm=c * CELL, y_mm=r * CELL, picture_x=c * step * f, picture_y=r * step * f, picture_side=pw, mirrored=False, upside_down=False, um=a.um,
                   scroll_xyz=window_center(p, xyz, ok, held, f, r * step * f + ph // 2, c * step * f + pw // 2), ink=str(a.prediction), scan='')
        other_info = None
        if a.other_side is not None:
            other_share, here_shared_share, hp, op, sv, hv = item[3:9]
            row.update(here_strong_px=hp if other_share is not None else None,
                       other_strong_px=op if other_share is not None else None, shared_px=sv)
            comp = float(sv / hv) if hv > 0 else 0.
            warn = ['no scrambled check on a plain surface', 'reverse alignment unverified (same shape only)']
            if other_share is None:
                if sv == 0:
                    detail = 'could not check the other side here (no valid reverse coverage in this window)'
                else:
                    detail = f'could not check the other side here (only {comp:.0%} shared valid coverage, need at least {MIN_OVERLAP:.0%})'
                warn.append(detail)
                row |= dict(warning='; '.join(warn), here=round(share, 4), other=None, comparable=round(comp, 4), other_alignment='unverified (same shape only)')
                other_info = dict(other=None, here=round(share, 4), comparable=round(comp, 4), alignment='unverified (same shape only)', detail=detail)
            else:
                detail = f'compared on {comp:.0%} shared valid papyrus'
                if sv < hv:
                    warn.append(f'partial reverse coverage ({comp:.0%} shared valid papyrus compared)')
                if op > hp:
                    msg = 'the other side scored higher than this side, check which side the ink is on'
                    warn.append(msg); detail += f'; {msg}'
                elif op * 5 > hp * 2:
                    msg = f'the other side scored {op / hp:.0%} of this side (limit 40%), check which side the ink is on'
                    warn.append(msg); detail += f'; {msg}'
                row |= dict(warning='; '.join(warn), here=round(here_shared_share, 4), other=round(other_share, 4), comparable=round(comp, 4), other_alignment='unverified (same shape only)')
                other_info = dict(other=round(other_share, 4), here=round(here_shared_share, 4), comparable=round(comp, 4), alignment='unverified (same shape only)', detail=detail)
        if row['scroll_xyz'] is None:
            row['scroll_xyz_status'] = 'withheld'
            position = 'window center withheld (no usable position)'
        else:
            row['scroll_xyz_status'] = 'unverified'
            position = 'approximate window center'
        row['warning'] += f'; {position}, surface alignment unverified, no ink localization'
        ct_info = None
        if ct_crop is not None:
            sub_ct = ct_crop[row['picture_y']:row['picture_y'] + ph, row['picture_x']:row['picture_x'] + pw]
            void_mask = (~np.isfinite(sub_ct)) | (sub_ct <= 0)
            void_frac = float(void_mask.mean()) if sub_ct.size else 1.0
            dark_mask = (~void_mask) & (sub_ct < 0.15 * ct_med) if ct_med > 0 else np.zeros_like(void_mask)
            dark_frac = float(dark_mask.mean()) if sub_ct.size else 0.0
            ct_detail = f'local aligned CT crop checked (void {void_frac:.1%}, dark crack {dark_frac:.1%}; alignment unverified, same shape only)'
            ct_info = dict(void_fraction=round(void_frac, 4), dark_crack_fraction=round(dark_frac, 4), alignment='unverified (same shape only)', detail=ct_detail)
            if void_frac > 0.15 or dark_frac > 0.15:
                row['warning'] = '; '.join(filter(None, [row['warning'], f'aligned CT crop shows possible crack or void here (void {void_frac:.0%}, dark {dark_frac:.0%})']))
        m = item[-1]
        row |= dict(coord_frame='surface', valid_px=m['valid_px'], pixel_um=pixel_um or str(a.um))
        if enhanced or use_shape != 'square' or ct_crop is not None:
            row |= dict(width_mm=wmm, height_mm=hmm, picture_w=pw, picture_h=ph, shape=use_shape, piece_area_mm2=round(float(p.shape[0] * p.shape[1] * (a.um / 1000.0) ** 2), 2))
            if enhanced:
                row |= dict(valid_area_cm2=m['valid_area_cm2'], valid_area_cm2_exact=m['valid_area_cm2_exact'], strong_interior_mm2=m['strong_interior_mm2'], center_dist_cells=m['center_dist_cells'])
            if enhanced or ct_crop is not None:
                row['checks'] = location_checks_surface(other_info, ct_info, gap_frac=m['papyrus_gap_fraction'] if enhanced else None)
        rows.append(row)
    return rows, too_heavy([(s, c * CELL, r * CELL) for s, r, c in over], notes)


def surface_crop(bounds, p, peak, ok):
    """Mark missing input in magenta. Keep off-image padding black."""
    left, top, right, bottom = bounds
    h, w = p.shape
    y0, y1 = max(0, top), min(h, bottom)
    x0, x1 = max(0, left), min(w, right)
    gy = grid_index(np.arange(y0, y1), h, ok.shape[0])
    gx = grid_index(np.arange(x0, x1), w, ok.shape[1])
    values = p[y0:y1, x0:x1]
    valid = ok[np.ix_(gy, gx)] & np.isfinite(values)
    image = np.zeros((bottom-top, right-left, 3), 'u1')
    tile = image[y0-top:y1-top, x0-left:x1-left]
    tile[:] = preview_grey(values, peak)[..., None]
    tile[~valid] = (255, 0, 255)
    return image


def pictures(rows, out, count, around=5, preview=None):
    """Close views with 5 mm of surroundings and the place outlined."""
    kept = {}
    for i, r in enumerate(rows[:count], 1):
        pad = round(around * 1000 / r['um'])
        pw = int(r.get('picture_w', r['picture_side']))
        ph = int(r.get('picture_h', r['picture_side']))
        tiles = []
        for path in filter(None, (r['ink'], r['scan'])):
            x, y = r['picture_x'], r['picture_y']
            bounds = (x - pad, y - pad, x + pw + pad, y + ph + pad)
            if preview is not None:
                v = surface_crop(bounds, **preview)
            else:
                if not r['scan']:
                    # Legacy surface callers have the prediction path only.
                    if path not in kept:
                        kept[path] = Image.fromarray(shown(path))
                    c = kept[path].crop(bounds)
                else:
                    c = Image.open(path).convert('L').crop(bounds)
                if r.get('mirrored'): c = c.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
                if r.get('upside_down'): c = c.transpose(Image.Transpose.FLIP_TOP_BOTTOM)
                v = np.asarray(c.convert('RGB')).copy()
            t = max(2, min(pw, ph) // 300)
            v[pad - t:pad, pad - t:pad + pw + t] = (255, 170, 0)
            v[pad + ph:pad + ph + t, pad - t:pad + pw + t] = (255, 170, 0)
            v[pad - t:pad + ph + t, pad - t:pad] = (255, 170, 0)
            v[pad - t:pad + ph + t, pad + pw:pad + pw + t] = (255, 170, 0)
            tiles.append(v)
        Image.fromarray(np.concatenate(tiles, 1)).save(out / f"place-{i:02d}.png")


VERSION = '0.2.0'


def is_result(name):
    return name in ('second-look.json', 'second-look.csv', 'run.json') or bool(re.fullmatch(r'place-[0-9]{2,}\.png', name))


def put(src, dest):
    """Save one finished file and never overwrite. A hard link where the drive allows one, else a copy (exFAT, some network drives)."""
    try: return os.link(src, dest)
    except FileExistsError: raise
    except OSError: pass
    with open(dest, 'xb') as out:
        try:
            with open(src, 'rb') as f: shutil.copyfileobj(f, out)
        except BaseException:
            out.close(); dest.unlink(); raise


def existing_outputs(folder):
    if folder.is_symlink(): raise SystemExit('Use a real output folder, not a link.')
    if not folder.exists(): return []
    manifest = folder/'run.json'
    named = [x for x in folder.iterdir() if is_result(x.name)]
    for x in named:
        if x.is_symlink() or not x.is_file():
            raise SystemExit(f'Refusing link or non-file in results: {x.name}')
    if manifest.exists():
        try: own = read_record(manifest).get('tool') == 'second-look'
        except (OSError,ValueError,AttributeError): own = False
        if not own: raise SystemExit('Unrelated run.json found. Choose another folder.')
    return named


def check_previous(folder,previous):
    if not previous: return
    manifest=folder/'run.json'
    if not manifest.exists():
        raise SystemExit('The results or other files here have no run.json. Choose a new folder to keep them safe.')
    info=read_record(manifest)
    actual={x.name:hashlib.sha256(x.read_bytes()).hexdigest() for x in previous if x!=manifest}
    if not actual or info.get('files')!=actual:
        raise SystemExit('Unrecognized or changed results. Choose a new folder to preserve those files.')


def commit_outputs(args, dest, previous, layout_sha256=None, mask=None):
    """Stage the whole run first. Back up affected files and restore on a failed move."""
    temp = args.out
    identifier = dict(tool='second-look',version=VERSION,mode=args.mode,
                      time_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),
                      reader=getattr(args,'reader','supplied prediction'),
                      options={k:v for k,v in vars(args).items() if k!='out' and not isinstance(v,Path)})
    if args.mode == 'herculex':
        path=args.level.resolve()
        layout_path=path/'sheet/layout.json'
        try:
            current_sha=hashlib.sha256(layout_path.read_bytes()).hexdigest()
        except OSError:
            raise SystemExit('sheet/layout.json is missing or unreadable before commit; refusing to commit inconsistent results.')
        if layout_sha256 is not None and current_sha != layout_sha256:
            raise SystemExit('sheet/layout.json changed while Second Look was running; refusing to commit inconsistent results.')
        identifier.update(scroll=path.parent.name,scan=path.name,
                          layout_sha256=layout_sha256 or current_sha)
    else:
        identifier.update(surface_calculation='supported-counts-v3', mask=mask,
                          surface=args.tifxyz.resolve().name,prediction=args.prediction.name,
                          reverse=args.other_side.name if args.other_side else None,
                          ct=args.ct_crop.name if args.ct_crop else None)
    identifier['files']={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in temp.iterdir() if is_result(p.name)}
    (temp/'run.json').write_text(result_json(identifier, 2))
    if set(existing_outputs(dest))!=set(previous): raise SystemExit('Output folder changed. Choose a new folder.')
    check_previous(dest,previous)
    moved=[]; published=[]
    with tempfile.TemporaryDirectory(dir=dest) as backup:
        try:
            for x in previous:
                x.rename(Path(backup)/x.name)
                moved.append(x)
            for p in filter(lambda p: is_result(p.name), list(temp.iterdir())):
                put(p,dest/p.name)
                published.append(dest/p.name)
        except BaseException:
            for x in published: x.unlink()
            for x in moved: (Path(backup)/x.name).rename(x)
            raise


def measured_number(text):
    # Let argparse validate the number, but retain its decimal spelling
    # until the budget comparison. Geometry and reports still use floats.
    float(text)
    return text


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); sub = ap.add_subparsers(dest='mode', required=True)
    h = sub.add_parser('herculex'); h.add_argument('level', type=Path); h.add_argument('--reader', default=OWN, help='whose saved ink to look through on the pieces left out: reader-v3 (default), reader-pu-bhand or studio')
    s = sub.add_parser('surface'); s.add_argument('--prediction', type=Path, required=True); s.add_argument('--other-side', type=Path, help='ink map read from the opposite direction on the same surface'); s.add_argument('--ct-crop', type=Path, help='aligned 2D CT crop (same shape as prediction) for local crack check'); s.add_argument('--tifxyz', type=Path, required=True); s.add_argument('--um', type=measured_number, required=True, help='microns per prediction pixel')
    for q in (h, s):
        q.add_argument('--replace', action='store_true', help='replace only prior Second Look results in the output folder')
        q.add_argument('--out', type=Path, required=True)
        q.add_argument('--pictures', type=int, default=0, help='save this many close views')
        q.add_argument('--shape', choices=['square', 'strip', 'small-square', 'auto'], default='square', help='extra window shape: square (20x20 mm, default), strip (20x10 mm), small-square (10x10 mm), or auto (square, else strip when a square cannot fit)')
        q.add_argument('--views', type=int, choices=[1, 2], default=None, help='optional budget mode: choose the best 1 or 2 compatible extra views by total strong interior ink')
        q.add_argument('--max-area-cm2', type=measured_number, default=None, help='optional maximum total valid papyrus area in cm^2 for chosen extra views')
        q.add_argument('--checks', action='store_true', help='include explicit per-location check status (reverse reading, CT crack check, scrambled depth) in output')
    a = ap.parse_args()
    if a.mode == 'surface':
        pixel_um, a.um = a.um, float(a.um)
    limit = a.max_area_cm2
    if limit is not None:
        a.max_area_cm2 = float(limit)
    if a.pictures < 0: raise SystemExit('--pictures must be 0 or more')
    if a.max_area_cm2 is not None and not (np.isfinite(a.max_area_cm2) and a.max_area_cm2 > 0):
        raise SystemExit('--max-area-cm2 must be a finite positive number')
    if limit is not None:
        limit = Fraction(limit)
    if a.out.exists() and not a.out.is_dir(): raise SystemExit(f'{a.out} is a file. Give a folder for the results')
    enhanced = (a.shape != 'square') or (a.views is not None) or (a.max_area_cm2 is not None) or a.checks or (getattr(a, 'ct_crop', None) is not None)
    preview = {} if a.mode == 'surface' and a.pictures else None
    layout_bytes = None
    layout_sha256 = None
    if a.mode == 'herculex':
        layout_path = a.level / 'sheet/layout.json'
        if not layout_path.exists():
            raise SystemExit(f'no sheet/layout.json in {a.level}. Give the scan folder: .../unwrapping/level/SCROLL/SCAN')
        layout_bytes = layout_path.read_bytes()
        layout_sha256 = hashlib.sha256(layout_bytes).hexdigest()
        rows, notes = herculex(a.level, a.reader, shape=a.shape, enhanced=enhanced, layout_bytes=layout_bytes)
    else:
        rows, notes = surface(a, shape=a.shape, enhanced=enhanced, preview=preview, pixel_um=pixel_um)
    try: a.out.mkdir(parents=True, exist_ok=True)
    except OSError as e: raise SystemExit(f'cannot make the folder {a.out}: {e.strerror}')
    dest = a.out
    previous = existing_outputs(dest)
    if previous and not a.replace:
        raise SystemExit('This folder already holds Second Look results. Choose a new folder, or add --replace.')
    staging = tempfile.TemporaryDirectory(dir=dest)
    try:
        a.out = Path(staging.name)
        normal = choose([r for r in rows if r['normal']])
        extra_pool = [r for r in rows if not r['normal']]
        if a.views is not None:
            extra = choose_views(extra_pool, a.views, taken=normal, max_area_cm2=limit)
            notes['selection_mode'] = f'views-{a.views}'
            sel_area = sum(_area_exact(r) for r in extra)
            notes['selected_area_cm2'] = round(sel_area, 4)
            if a.max_area_cm2 is not None:
                notes['max_area_cm2'] = a.max_area_cm2
                notes['unused_area_cm2'] = round(max(0.0, a.max_area_cm2 - sel_area), 4)
            if a.shape != 'square': notes['shape'] = a.shape
        elif enhanced and (a.shape != 'square' or a.max_area_cm2 is not None):
            extra = choose_rect(extra_pool, normal, kind=lambda r: bool(r['warning']), max_area_cm2=limit)
            if a.mode == 'surface':
                # Rectangle selection keeps the upper-left alternative at a tie.
                # List surviving ties in the default rightmost-first order.
                extra.sort(key=lambda r: (rank_share(r), r['x_mm'], r['y_mm']), reverse=True)
            found = len(extra); extra = [r for r in extra if has_ink(r)]
            if found > len(extra): notes['no_strong_ink'] = found - len(extra)
            if a.max_area_cm2 is not None:
                sel_area = sum(_area_exact(r) for r in extra)
                notes['max_area_cm2'] = a.max_area_cm2
                notes['selected_area_cm2'] = round(sel_area, 4)
                notes['unused_area_cm2'] = round(max(0.0, a.max_area_cm2 - sel_area), 4)
            if a.shape != 'square': notes['shape'] = a.shape
        else:
            extra = choose(extra_pool, normal, kind=lambda r: bool(r['warning']))   # up to 40 without a warning and 40 with one
            found = len(extra); extra = [r for r in extra if has_ink(r)]   # HerculeX's own list above is left as it is
            if found > len(extra): notes['no_strong_ink'] = found - len(extra)
        drop_keys = {'pixel_um', 'valid_px', 'ink', 'scan', 'agreed', 'coord_frame', 'piece_area_mm2', 'center_dist_cells'}
        if a.mode == 'herculex' and not enhanced:
            drop_keys.add('strong_interior_mm2')
        def clean(r):
            base = {k: (round(v, 4) if k == 'share' else v) for k, v in r.items() if k not in drop_keys}
            if 'width_mm' not in base: base['width_mm'] = 20
            if 'height_mm' not in base: base['height_mm'] = 20
            return base
        report = dict(tool='second-look', version=3 if a.mode == 'surface' else 2, mode=a.mode,
                      summary=notes | dict(normal=len(normal), second_look=len(extra)),
                      normal=[clean(r) for r in normal], second_look=[clean(r) for r in extra])
        (a.out / 'second-look.json').write_text(result_json(report, 1))
        keys = ['share', 'why', 'warning', 'here', 'other', 'written', 'scrambled', 'unit', 'piece', 'x_mm', 'y_mm', 'picture_x', 'picture_y', 'picture_side', 'mirrored', 'upside_down', 'scroll_xyz']   # the same columns every time, blank where one does not apply
        if 'other_side_comparable' in notes: keys = keys[:5] + ['comparable'] + keys[5:]
        if enhanced:
            keys = keys + ['shape', 'width_mm', 'height_mm', 'picture_w', 'picture_h', 'valid_area_cm2', 'strong_interior_px']
        if a.mode == 'surface':
            keys.append('surface_v3_status')
        with open(a.out / 'second-look.csv', 'w', newline='') as f:
            w = csv.DictWriter(f, ['rank'] + keys, extrasaction='ignore')
            w.writeheader()
            if notes.get('usable_source_px') == 0:
                w.writerow(dict(surface_v3_status=notes['surface_status']))
            for i, r in enumerate(extra, 1):
                record = dict(clean(r), rank=i)
                if a.mode == 'surface':
                    record['surface_v3_status'] = notes['surface_status']
                w.writerow(record)
        if a.pictures: pictures(extra, a.out, a.pictures, preview=preview)
        commit_outputs(a, dest, previous, layout_sha256=layout_sha256,
                       mask='mask.tif' if notes.get('surface_mask', 'none') != 'none' else None)
    finally:
        staging.cleanup()
    a.out = dest
    print(f"normal list {len(normal)} places, second look {len(extra)} more. {notes}")
    if notes.get('usable_source_px') == 0:
        print('No usable papyrus. Check the grid, mask and prediction coverage.')
    if preview and extra:
        print('Magenta marks excluded surface pixels in the close views.')
    count = lambda n: f"{n} place{'' if n == 1 else 's'}"
    short = notes.get('too_short_including_small',notes.get('too_small',0))
    if short:
        if short==notes['pieces']:
            print(f'{"The surface is not" if a.mode == "surface" else "No piece is"} large enough for the requested {a.shape} grid, so nothing was checked.' +
                  (' A square needs about 20 mm in both directions. Try --shape auto for shorter strips.' if a.shape=='square' else ' Check trace dimensions.'))
        else:
            print(f'{short} pieces too small for the requested grid.')
    if notes.get('missing'): print(f"Not checked: {notes['missing']} of {notes['pieces'] - notes['too_small']} pieces have no saved ink pictures.")
    if notes.get('too_heavy'): print(f"Left out, more than 25 percent strong ink: {count(notes['too_heavy'])}. That cutoff was set for Reader v3.")
    if notes.get('no_strong_ink'):
        print(f"Left out, no strong ink: {count(notes['no_strong_ink'])}.")
        if not extra: print('No strong ink found on the pieces left out. Nothing more to suggest.' if normal else 'No strong ink found. Nothing to suggest.')
    if 'reader' in notes: print(f"ink on the pieces left out: {notes['reader']}. The cutoffs were set for Reader v3 and are not tuned for this reader, so do not compare its shares with Reader v3's.")
    if 'other_side' in notes:
        comp_pct = f"{notes.get('other_side_comparable', 0.):.0%}"
        if notes['other_side'] is None or notes['this_side'] is None:
            print(f"Whole-map strong ink: could not compare sides (not comparable: {comp_pct} shared valid papyrus, need at least {MIN_OVERLAP:.0%}; this side alone {notes.get('this_side_all')}; reverse alignment unverified, same shape only).")
        else:
            stronger = ' The other side is stronger overall on shared valid papyrus, check which side the ink is on.' if notes['other_strong_px'] > notes['here_strong_px'] else ''
            print(f"Whole-map strong ink: this side {notes['this_side']:.4f}, other side {notes['other_side']:.4f} (on {comp_pct} shared valid papyrus; reverse alignment unverified, same shape only).{stronger}")
    for i, r in enumerate(extra[:10], 1): print(f"  {i:2d}. {('piece %d' % r['piece']) if 'piece' in r else 'surface'}, share {r['share']:.3f}: {r['why']}" + (f". WARNING: {r['warning']}" if r['warning'] else ''))
    if len(extra) > 10: print(f"  {len(extra) - 10} more in {a.out / 'second-look.csv'}")


if __name__ == '__main__':
    main()
