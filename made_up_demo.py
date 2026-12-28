#!/usr/bin/env python3
# Copyright (c) 2026 Matthew Gonzalez. MIT License, see LICENSE.
"""Make a small invented scan, saved the way HerculeX saves one, to try Second Look without any scroll data.
  made_up_demo.py FOLDER

Everything in it is drawn by this file. The marks are random strokes, not letters from any alphabet. The four pieces were
designed to show four different outcomes, so they show how the tool behaves. They are not evidence of how well it works.
  piece 1   marks all over: the usual list suggests it
  piece 2   marks in one torn corner, blank where the two samples fall: left out, and a second look finds the marks
  piece 3   specks and no marks: left out, and a second look still offers it, which is a wasted look
  piece 4   faint marks that score almost as high on the other side: left out, offered with a warning"""
import json, random, sys
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont

UM = .01                                          # mm per pixel, close to a real 9.36 micron scan
SURE = 235                                        # grey level of strong ink


def marks(ink, r, left, top, right, bottom, strokes=(3, 4), skip=0.):
    """Rows of invented signs, each a few random strokes."""
    d = ImageDraw.Draw(ink)
    for y in range(top, bottom - 330, 560):
        for x in range(left, right - 260, 380):
            if r.random() < skip: continue
            at = lambda: (x + r.randint(0, 260), y + r.randint(0, 330))
            for _ in range(r.randint(*strokes)): d.line([at(), at()], fill=250, width=r.randint(34, 52))


def samples(ink, face):
    """HerculeX's rule: average strong ink in the two 512 pixel squares that hold the most papyrus."""
    s = 512; spots = [(y, x) for y in range(0, ink.shape[0] - s + 1, s // 2) for x in range(0, ink.shape[1] - s + 1, s // 2)]
    held = [(face[y:y + s, x:x + s] > 0).sum() for y, x in spots]; kept = []
    for i in sorted(range(len(spots)), key=lambda i: -held[i]):
        if all(abs(spots[i][0] - spots[j][0]) >= s or abs(spots[i][1] - spots[j][1]) >= s for j in kept): kept.append(i)
        if len(kept) == 2: break
    return float(np.mean([(ink[y:y + s, x:x + s] >= SURE).sum() / max(1, held[i]) for i in kept for y, x in [spots[i]]]))


def main():
    if len(sys.argv) != 2 or sys.argv[1].startswith('-'): raise SystemExit(__doc__)
    level = Path(sys.argv[1]) / 'unwrapping/level/made-up/scan'; folder = level / 'faces/level-0/unit'; folder.mkdir(parents=True, exist_ok=True); (level / 'sheet').mkdir(exist_ok=True)
    pieces = []; g = np.random.default_rng(7)
    for n, (high, wide) in enumerate(((2600, 3000), (3000, 4200), (2600, 2800), (2600, 3000)), 1):
        r = random.Random(n); face = np.repeat(np.repeat(g.integers(88, 122, (high // 20, wide // 100), np.uint8), 20, 0), 100, 1); ink = Image.new('L', (wide, high))
        if n == 1: marks(ink, r, 60, 60, wide - 60, high - 60, (5, 6))
        if n == 2: marks(ink, r, 2350, 1150, 4100, 2950)
        if n == 4: marks(ink, r, 60, 60, wide - 60, high - 60, (2, 3), skip=.35)
        gaps = Image.fromarray(face); d = ImageDraw.Draw(gaps)
        if n == 2:                                # small tears through the marked corner, so the fullest squares are elsewhere
            for _ in range(26): x, y = r.randint(2250, 4100), r.randint(1100, 2900); d.ellipse([x, y, x + r.randint(40, 130), y + r.randint(40, 130)], fill=0)
        for page, grey in ((gaps, 40), (ink, 130)): ImageDraw.Draw(page).text((70, high - 210), 'MADE UP', fill=grey, font=ImageFont.load_default(size=150))   # too grey to count as ink
        face = np.asarray(gaps); ink = np.array(ink); ink[g.random(ink.shape) < .004] = 245; ink[face == 0] = 0
        here = samples(ink, face); other = .88 * here if n == 4 else 0.
        Image.fromarray(face).save(folder / f'piece-{n:04d}.png'); Image.fromarray(ink).save(folder / f'piece-{n:04d}-taught.png')
        (folder / f'piece-{n:04d}-taught-side.json').write_text(json.dumps(dict(written='near', near=here, far=other, scrambled=0., fibres=dict(face='near'))))
        pieces.append(dict(unit='unit', piece=n, group=n, area=float((face > 0).sum() * UM * UM), x_mm=60. * n, y_mm=0., width_mm=wide * UM, height_mm=high * UM, um=UM, stride=1, flip_rows=False, flip_cols=False))
        print(f'piece {n}: sample score {here:.3f}, other side {other:.3f}')
    (level / 'sheet/layout.json').write_text(json.dumps(dict(pieces=pieces), indent=1)); print(f'made-up scan: {level}')


if __name__ == '__main__':
    main()
