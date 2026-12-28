#!/usr/bin/env python3
# Copyright (c) 2026 Matthew Gonzalez. MIT License, see LICENSE.
"""How much labelled ink sits on pieces HerculeX's filter would skip, and does Second Look reach it?
  skipped_pieces.py NAME FOLDER --um 2.401 --out OUT.json     FOLDER = a public ink/<scroll>/<surface> folder
Uses the folder's *_canonical_030726_reverse_070326.tif prediction, x/y/z.tif and v2 labels and masks.
Labels are used only for scoring. The filter rules are ported from HerculeX (MIT, Copyright (c) 2026 Adam Betka)."""
import argparse, json, sys
from pathlib import Path
import numpy as np, tifffile
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from second_look import windows, choose, total, box, SIDE, CELL, HEAVY
import second_look

ap = argparse.ArgumentParser(); ap.add_argument('name'); ap.add_argument('folder', type=Path); ap.add_argument('--um', type=float, required=True); ap.add_argument('--out', type=Path, required=True); a = ap.parse_args()
one = lambda q: tifffile.imread(next(a.folder.glob(q))); f = max(1, round(9.4 / a.um)); um = a.um * f / 1000
raw = one('preds/*canonical_030726_reverse_070326.tif'); H, W = raw.shape[0] // f, raw.shape[1] // f
small = lambda q: q[:H * f, :W * f].reshape(H, f, W, f).mean((1, 3), dtype=np.float32)
P = small(raw) / 255; del raw; lab = one('*inklabels_v2.tif') > 0; su, va = one('*supervision_mask_v2.tif') > 0, one('*validation_mask_v2.tif') > 0
ok = np.all([tifffile.imread(a.folder / f'{n}.tif') > 0 for n in 'xyz'], 0); at = lambda n, m: np.minimum(((np.arange(n) + .5) * m / n).astype(int), m - 1)
held = ok[np.ix_(at(H, ok.shape[0]), at(W, ok.shape[1]))]; P = np.where(held, P, 0)
known = total(np.where(held, small((su | va).astype(np.uint8)), 0)); hits = {'all labels': total(np.where(held, small((lab & (su | va)).astype(np.uint8)), 0)), 'validation labels': total(np.where(held, small((lab & va).astype(np.uint8)), 0))}; del lab, su, va
cover = total(held); area = um * um / 100; blank = float(np.median(P[held])) ; STRONG = .25 + .5 * 235 / 255


def sampled(sure, y0, x0, h, w, inked=None):
    """ink.h `fullest` and `sure_of`: the two squares with most papyrus. With `inked`: the two with most sure ink instead."""
    s = min(512, h, w); st = s // 2
    if box(cover, y0, x0, h, w) < 1 << 20: return 0.
    r, c = [q.ravel() for q in np.meshgrid(np.arange((h - s) // st + 1) * st + y0, np.arange((w - s) // st + 1) * st + x0, indexing='ij')]
    n = box(cover, r, c, s, s); v = box(sure, r, c, s, s) / np.maximum(n, 1); keep = []
    for i in np.argsort(-(v if inked else n), kind='stable'):
        if all(abs(r[i] - r[j]) >= s or abs(c[i] - c[j]) >= s for j in keep): keep.append(i)
        if len(keep) == 2: break
    return float(np.mean(v[keep]))


def run(tall=40, wide=40, limit=.1, sure=.65, stretch=False, most_ink=False, heavy=False):
    p = np.clip((P - blank) / (1 - 2 * blank), 0, 1) if stretch else P; S = total(p >= sure); strong = held & (p >= STRONG); out = []
    second_look.HEAVY = 1. if heavy else HEAVY
    for oy in range(4):
        for ox in range(4):
            h, w = round(tall / um), round(wide / um); rows = []; pieces = []; lost = {k: 0. for k in hits}; kept = 0
            for i, y in enumerate(range(-(oy * h // 4), H, h)):
                for j, x in enumerate(range(-(ox * w // 4), W, w)):
                    y0, x0, y1, x1 = max(y, 0), max(x, 0), min(y + h, H), min(x + w, W); q = held[y0:y1, x0:x1]
                    if q.sum() * area < 4: continue
                    r, c = np.flatnonzero(q.any(1)), np.flatnonzero(q.any(0)); y0, y1, x0, x1 = y0 + r[0], y0 + r[-1] + 1, x0 + c[0], x0 + c[-1] + 1
                    good = sampled(S, y0, x0, y1 - y0, x1 - x0, most_ink) >= limit; kept += good; pieces.append([int(y0), int(x0), int(y1), int(x1), bool(good)])
                    if not good:
                        for k, t in hits.items(): lost[k] += box(t, y0, x0, y1 - y0, x1 - x0) / t[-1, -1]
                    found, st = windows(strong[y0:y1, x0:x1], held[y0:y1, x0:x1], um); far = 1000 * (10 * i + j)   # apart, so pieces never block each other
                    rows += [dict(share=s if s <= HEAVY else s - 10, agreed=0, normal=good, x_mm=far + cx * CELL, y_mm=cy * CELL, at=(y0 + cy * st, x0 + cx * st, SIDE * st)) for s, cy, cx in found]
            today = choose([r for r in rows if r['normal']]); more = choose([r for r in rows if not r['normal']], today)
            def reached(sel):
                m = np.zeros((H // 16 + 1, W // 16 + 1), bool)
                for y, x, s in (r['at'] for r in sel): m[y // 16:(y + s) // 16, x // 16:(x + s) // 16] = True
                cm, res = np.argwhere(m), {}
                for k, t in hits.items(): res[k] = float(box(t, *np.minimum(cm * 16, [H - 16, W - 16]).T, 16, 16).sum() / t[-1, -1]) if len(cm) else 0.
                res['cm2'] = float(box(cover, *np.minimum(cm * 16, [H - 16, W - 16]).T, 16, 16).sum() * area) if len(cm) else 0.; return res
            tell = lambda r: dict(at=[int(v) for v in r['at']], today=bool(r['normal']), share=r['share'], labelled_ink=float(box(hits['all labels'], *r['at'][:2], r['at'][2], r['at'][2]) / hits['all labels'][-1, -1]), known=float(box(known, *r['at'][:2], r['at'][2], r['at'][2]) / max(1, box(cover, *r['at'][:2], r['at'][2], r['at'][2]))))
            out.append(dict(cut=[oy, ox], pieces=pieces, places=[tell(r) for r in today + more], pass_=int(kept), lost=lost, today=len(today), more=len(more), **{f'first{n}': dict(today=reached(today[:n]), second=reached((today + more)[:n])) for n in (1, 2, 3, 40)}))
    return out


cm2 = float(cover[-1, -1] * area); tests = dict(main={}, pieces_30mm=dict(tall=30, wide=30), pieces_60mm=dict(tall=60, wide=60), uncut=dict(tall=1000, wide=1000), strips_25x50mm=dict(tall=25, wide=50), limit_005=dict(limit=.05), limit_020=dict(limit=.2), sure_050=dict(sure=.5), sure_080=dict(sure=.8), map_stretched=dict(stretch=True), keep_heavy=dict(heavy=True), sample_most_ink=dict(most_ink=True))
res = dict(name=a.name, papyrus_cm2=round(cm2, 2), tests={}); print(f"{a.name}: {cm2:.1f} cm2 of papyrus. Average over 16 ways of cutting it into pieces.\n{'test':16s} ink on skipped | all of today's list | today+second look, 2 places | chance, same area | 3 places | worse cuts | held-out labels: skipped, today, 2 places")
for n, kw in tests.items():
    r = run(**kw); res['tests'][n] = r; m = lambda g: float(np.mean([g(q) for q in r])); L, V = 'all labels', 'validation labels'
    if n in ('main', 'uncut'): e = [p for q in r for p in q['places'] if not p['today']]; print(f'   {n}: {len(e) / 16:.1f} extra places per cut, {sum(p["labelled_ink"] == 0 for p in e) / 16:.1f} of them on no labelled ink, {sum(p["known"] < .05 for p in e) / 16:.1f} where almost nothing is labelled either way')
    print(f"{n:16s} {m(lambda q: q['lost'][L]):.3f} | {m(lambda q: q['first40']['today'][L]):.3f} ({m(lambda q: q['first40']['today']['cm2']):.1f} cm2) | {m(lambda q: q['first2']['second'][L]):.3f} ({m(lambda q: q['first2']['second']['cm2']):.1f}) | {m(lambda q: q['first2']['second']['cm2']) / cm2:.3f} | {m(lambda q: q['first3']['second'][L]):.3f} | {sum(q['first2']['second'][L] < q['first2']['today'][L] - 1e-9 for q in r)}, same {sum(abs(q['first40']['second'][L] - q['first40']['today'][L]) < 1e-9 for q in r)} | {m(lambda q: q['lost'][V]):.3f} {m(lambda q: q['first40']['today'][V]):.3f} {m(lambda q: q['first2']['second'][V]):.3f}", flush=True)
a.out.write_text(json.dumps(res, indent=1, default=float))
