#!/usr/bin/env python3
# Copyright (c) 2026 Matthew Gonzalez. MIT License, see LICENSE.
"""Before and after, from the files Second Look saved for a HerculeX scan. Run second_look.py herculex first.
  before_after.py SCAN_FOLDER second-look.json OUT.png              the first two extra places, or fewer if there are fewer
  before_after.py SCAN_FOLDER second-look.json OUT.png --place 2    one place only
  before_after.py SCAN_FOLDER second-look.json OUT.png --narrow     without the papyrus, easier to read on a phone
For each piece: HerculeX's ink picture as saved, the same picture with the place in orange, and the papyrus with the place
in orange. Pictures are turned upright and resized to fit. Brightness and ink are never changed."""
import argparse, json
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
Image.MAX_IMAGE_PIXELS = None
GAP = 15


def caption(r):
    """Why this piece was left out, from the saved record, and any warning."""
    if r.get('here') is None or r.get('other') is None:
        return f"Piece {r['piece']} left out: {r['why']}. Incomplete sample record. {r['warning']}"
    need = ' At least 0.100 is needed.' if r['here'] < .1 else ''
    scores = f" Sample scores: this side {r['here']:.3f}, other side {r['other']:.3f}.{need}" if r['written'] else ''
    return f"Piece {r['piece']} left out: {r['why']}.{scores}" + (f" Warning: {r['warning']}." if r['warning'] else '')


def wrap(text, font, width):
    """Break a caption into lines that fit."""
    lines = ['']
    for word in text.split():
        longer = f'{lines[-1]} {word}'.strip()
        if lines[-1] and font.getlength(longer) > width: lines.append(word)
        else: lines[-1] = longer
    return lines


def draw(scan, r, rank, narrow=False, reader='reader-v3'):
    faces = 'level-0' if reader == 'reader-v3' else f'level-0-{reader}'   # the ink the place was ranked on
    wide = 500 if narrow else 730; font = ImageFont.load_default(size=30); tiles = []; stem = scan / 'faces' / faces / r['unit'] / f"piece-{r['piece']:04d}"
    views = [('-taught.png', 'Before: no suggested place'), ('-taught.png', f'After: Second Look place {rank}'), ('.png', 'The same place on the papyrus')][:2 if narrow else 3]
    for k, (end, _) in enumerate(views):
        if not Path(f'{stem}{end}').exists(): raise SystemExit(f'{stem}{end} is missing. Give the same scan folder that Second Look was run on')
        im = Image.open(f'{stem}{end}').convert('RGB'); x, y = r['picture_x'], r['picture_y']
        pw = int(r.get('picture_w', r['picture_side'])); ph = int(r.get('picture_h', r['picture_side']))
        if k: ImageDraw.Draw(im).rectangle([x, y, x + pw, y + ph], outline=(255, 150, 0), width=max(4, im.width // (150 if narrow else 250)))
        if r['mirrored']: im = im.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
        if r['upside_down']: im = im.transpose(Image.Transpose.FLIP_TOP_BOTTOM)
        tiles.append(im.resize((wide, round(im.height * wide / im.width)), Image.Resampling.LANCZOS))
    across = len(tiles) * (wide + GAP) - GAP; lines = wrap(caption(r) + ('' if reader == 'reader-v3' else f' Ink pictures: {reader}.'), font, across - 16); top = 6 + 40 * len(lines) + 54
    row = Image.new('RGB', (across, tiles[0].height + top)); d = ImageDraw.Draw(row)
    for n, line in enumerate(lines): d.text((8, 6 + 40 * n), line, font=font, fill='white')
    for k, (im, (_, name)) in enumerate(zip(tiles, views)):
        row.paste(im, (k * (wide + GAP), top)); d.text((k * (wide + GAP) + 8, top - 48), name, font=font, fill=(255, 190, 90) if k else (190, 190, 190))
    return row


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('scan', type=Path); ap.add_argument('found', type=Path); ap.add_argument('out', type=Path); ap.add_argument('--place', type=int, help='draw only this place'); ap.add_argument('--narrow', action='store_true', help='leave out the papyrus')
    a = ap.parse_args()
    try: data = json.loads(a.found.read_text())
    except (OSError, ValueError): raise SystemExit(f'cannot read {a.found}. Give the second-look.json that second_look.py wrote')
    places = list(enumerate(data.get('second_look', []), 1))
    if data.get('mode') != 'herculex': raise SystemExit('this picture needs a result from "second_look.py herculex". A plain surface has no before list; use second_look.py surface --pictures instead')
    if data.get('version', 0) < 2: raise SystemExit('this result is from an older version. Run second_look.py again')
    if not places: raise SystemExit('Second Look found no extra places')
    if a.place is not None and not 1 <= a.place <= len(places): raise SystemExit(f'there is no place {a.place}; choose 1 to {len(places)}')
    reader = data.get('summary', {}).get('reader', 'reader-v3')
    rows = [draw(a.scan, r, i, a.narrow, reader) for i, r in (places[:2] if a.place is None else [places[a.place - 1]])]
    sheet = Image.new('RGB', (max(r.width for r in rows), sum(r.height + GAP for r in rows) - GAP)); y = 0
    for r in rows: sheet.paste(r, (0, y)); y += r.height + GAP
    sheet.save(a.out)


if __name__ == '__main__':
    main()
