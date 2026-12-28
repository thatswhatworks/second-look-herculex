#!/usr/bin/env python3
# Copyright (c) 2026 Matthew Gonzalez. MIT License, see LICENSE.
"""Checks on made-up pieces, and on the PHerc. 846B example if it is packaged. With HERCULEX=/path/to/herculex-binary it also
checks that the normal list equals HerculeX's own.
Usage: python test_second_look.py
       python test_second_look.py --make FOLDER     only write one made-up scan to try, no scroll data"""
import csv, json, os, random, subprocess, sys, tempfile
from pathlib import Path
import numpy as np, tifffile
from PIL import Image, ImageFont
import before_after, second_look

HERE = Path(__file__).resolve().parent


def scan(root, seed):
    """One made-up scan: random gaps, blobs, sides, mirrored pieces. No scroll data."""
    r = random.Random(seed); g = np.random.default_rng(seed); level = root / 'unwrapping/level/fixture/volume'; f = level / 'faces/level-0/unit'; f.mkdir(parents=True); (level / 'sheet').mkdir(); pieces = []
    for i in range(12):
        um = r.choice([.15, .05, .03]); h, w = [int(r.uniform(18, 48) / um) for _ in 'hw']; face = np.full((h, w), 90, np.uint8); ink = np.zeros((h, w), np.uint8)
        for _ in range(r.randint(0, 4)): y, x, s = r.randrange(h), r.randrange(w), int(r.uniform(1, 9) / um); face[y:y + s, x:x + s] = 0
        for _ in range(r.randint(1, 30)): y, x, s = r.randrange(h), r.randrange(w), int(r.uniform(.5, 4) / um); ink[y:y + s, x:x + s] = r.choice([120, 234, 235, 250])
        ink[g.random((h, w)) < .02] = 240; ink[face == 0] = 0
        Image.fromarray(face).save(f / f'piece-{i:04d}.png'); Image.fromarray(ink).save(f / f'piece-{i:04d}-taught.png')
        w_ = r.choice(['near', 'far']); here = r.choice([0, .04, .0995, .1, .2, .3]); other = r.choice([0, .03, .07, .15])
        side = {'written': w_, w_: here, ('far' if w_ == 'near' else 'near'): other, 'scrambled': r.choice([0, 0, 0, .01, .13]), 'fibres': {'face': r.choice(['near', 'far'])}}
        (f / f'piece-{i:04d}-taught-side.json').write_text(json.dumps(side))
        pieces.append(dict(unit='unit', piece=i, group=i // 2, area=h * w * um * um, x_mm=round(60 * i + r.random(), 2), y_mm=round(r.uniform(0, 9), 2), width_mm=w * um, height_mm=h * um, um=um, stride=r.choice([1, 4]), flip_rows=r.random() < .5, flip_cols=r.random() < .5))
    (level / 'sheet/layout.json').write_text(json.dumps(dict(pieces=pieces))); return level


def share_again(level, r):
    """The reported share, worked out a second way from the saved pictures and the reported picture coordinates."""
    stem = level / 'faces/level-0/unit' / f"piece-{r['piece']:04d}"; ink, face = [np.asarray(Image.open(f'{stem}{e}.png')) for e in ('-taught', '')]
    s = r['picture_side'] // 133; x, y, n = r['picture_x'], r['picture_y'], r['picture_side']; assert 0 <= x <= ink.shape[1] - n and 0 <= y <= ink.shape[0] - n
    pad = 7 * s; big = np.pad(face, pad, constant_values=1)[y:y + n + 2 * pad, x:x + n + 2 * pad]; ink = ink[y:y + n, x:x + n]
    gone = (big != 0).reshape(147, s, 147, s).sum((1, 3)) * 2 <= s * s; near = np.zeros((133, 133), bool)
    if not (face == 0).any(): return r['share']   # a piece with no gaps uses a corner rule instead, covered by the comparison with HerculeX
    for dy in range(-6, 7):
        for dx in range(-6, 7):
            if (dx * dx + dy * dy) * .15 * .15 <= 1: near |= gone[7 + dy:140 + dy, 7 + dx:140 + dx]
    return float(((ink >= 235).reshape(133, s, 133, s).mean((1, 3)) * ~near).sum() / (~near).sum())


def run(*args, fails=None):
    """Run a script. With `fails`, it must stop with a plain message holding those words, not a traceback."""
    q = subprocess.run([sys.executable, *map(str, args)], capture_output=True, text=True)
    if fails is None: assert q.returncode == 0, q.stderr
    else: assert q.returncode and fails in q.stderr and 'Traceback' not in q.stderr, (args, q.stderr)
    return q.stdout


def sides():
    """The yes or no must stay HerculeX's. Cautions must appear whenever they apply, and never change that answer."""
    say = lambda near, far, noise=0., written='near', **k: (second_look.verdict(dict(near=near, far=far, scrambled=noise, written=written, **k)), second_look.caution(dict(near=near, far=far, scrambled=noise, written=written, **k)))
    n = 0
    for near in (0, .005, .0326, .0999, .1, .2, .5):
        for far in (0, .01, .0289, .04, .0401, .08, .081, .2, .3):
            for noise in (0, .01, .0101, .13):
                for written in ('near', 'far'):
                    (ok, why, here, other), c = say(near, far, noise, written); n += 1
                    assert (here, other) == ((near, far) if written == 'near' else (far, near))
                    assert ok == (here >= .1 and other <= .4 * here and noise <= .01) and ok == (not why), 'inclusion differs from HerculeX'
                    assert ('scrambled' in c) == (noise > .01) and ('which side' in c) == (other > .4 * here), (here, other, noise, c)
                    assert not (ok and c), 'a passed piece carries a caution'
    (_, why, *_), c = say(.032634735, .028879166); assert why == 'two sample squares were quiet' and '88%' in c   # the piece 4600 case
    assert say(.05, .02)[1] == '' and '40%' in say(.05, .0201)[1]                                                    # the 40 percent boundary
    assert say(.0999999, 0)[0][0] is False and say(.1, 0)[0][0] is True                                             # the 0.100 boundary
    assert say(.02, .3)[0][1].startswith('other side sampled stronger') and say(.2, .15)[0][1].startswith('both sides')
    assert second_look.verdict({})[1] == 'no side record' and 'no side record' in second_look.caution({})
    assert 'no score saved for the other side' in second_look.caution(dict(written='near', near=.2)); return n


def captions(root):
    """The picture must give the saved reason, whatever it is, and every line must fit. The ink must be left alone."""
    font = ImageFont.load_default(size=30); cases = [('quiet', .05, 0, 0), ('scrambled', .2, 0, .13), ('both', .2, .15, 0), ('other', .02, .3, 0), ('all', .03, .3, .4), ('blank', 0, 0, 0), ('none', None, 0, 0)]
    for k, (name, near, far, noise) in enumerate(cases):
        level = root / name; f = level / 'faces/level-0/unit'; f.mkdir(parents=True); (level / 'sheet').mkdir(); g = np.random.default_rng(k)
        ink = np.repeat(np.repeat(g.choice(np.uint8([0, 90, 240]), (45, 50), p=[.7, .2, .1]), 10, 0), 10, 1); Image.fromarray(ink).save(f / 'piece-0007-taught.png'); Image.fromarray(np.full((450, 500), 90, np.uint8)).save(f / 'piece-0007.png')
        if near is not None: (f / 'piece-0007-taught-side.json').write_text(json.dumps(dict(written='near', near=near, far=far, scrambled=noise)))
        (level / 'sheet/layout.json').write_text(json.dumps(dict(pieces=[dict(unit='unit', piece=7, group=0, area=562., x_mm=0, y_mm=0, width_mm=25., height_mm=22.5, um=.05, stride=1, flip_rows=bool(k & 1), flip_cols=bool(k & 2))])))
        out = run(HERE / 'second_look.py', 'herculex', level, '--out', level / 'out', '--pictures', 1); d = json.loads((level / 'out/second-look.json').read_text())['second_look'][0]; text = before_after.caption(d)
        assert d['why'] in text and d['warning'] in text and d['why'] in out and d['warning'] in out, (name, text)
        assert ('0.100' in text) == (near is not None and near < .1), (name, text)   # the threshold is only named when it was missed
        for wide in (1015 - 16, 2220 - 16):
            lines = before_after.wrap(text, font, wide); assert ' '.join(lines) == text and max(map(font.getlength, lines)) <= wide, (name, lines)
        row = next(csv.DictReader(open(level / 'out/second-look.csv'))); assert (row['why'], row['warning'], float(row['here']), float(row['other']), float(row['scrambled']), row['mirrored'], row['upside_down'], row['written']) == (d['why'], d['warning'], d['here'], d['other'], d['scrambled'], str(d['mirrored']), str(d['upside_down']), d['written'])
        x, y, s = d['picture_x'], d['picture_y'], d['picture_side']; mine = ink[y:y + s, x:x + s]; mine = mine[::-1] if d['upside_down'] else mine; mine = mine[:, ::-1] if d['mirrored'] else mine
        assert (np.asarray(Image.open(level / 'out/place-01.png'))[100:100 + s, 100:100 + s] == mine[..., None]).all(), 'the close view changed the ink'
        for extra in ([], ['--narrow'], ['--place', 1]): run(HERE / 'before_after.py', level, level / 'out/second-look.json', level / 'ba.png', *extra); assert Image.open(level / 'ba.png').width == (1015 if '--narrow' in extra else 2220)
    run(HERE / 'before_after.py', level, level / 'out/second-look.json', level / 'ba.png', '--place', 9, fails='there is no place 9')
    run(HERE / 'before_after.py', root, level / 'out/second-look.json', level / 'ba.png', fails='is missing')
    run(HERE / 'second_look.py', 'herculex', root, '--out', root / 'x', fails='no sheet/layout.json'); return len(cases)


def surfaces(root):
    """One ink map saved in each supported way must give one list and one picture. Anything unclear must be refused."""
    tif = root / 'grid'; tif.mkdir(parents=True); yy, xx = np.mgrid[:45, :50]
    for n, v in zip('xyz', (xx * 10. + 100, yy * 10. + 100, np.full((45, 50), 500.))): tifffile.imwrite(tif / f'{n}.tif', v.astype(np.float32))
    ink = np.zeros((450, 500), np.uint8); ink[20:120, 380:470] = 230; ink[300:420, 30:60] = 150   # not symmetric, so a wrong turn would show
    good = dict(uint8=ink, uint16=ink.astype(np.uint16) * 257, uint16_big_endian=(ink.astype(np.uint16) * 257).astype('>u2'), float32=ink.astype(np.float32) / 255, float64=ink / 255., one_layer=ink[None]); seen = {}
    ask = lambda path, *more: ('surface', '--prediction', path, '--tifxyz', tif, '--um', 50, '--out', root / 'out', *more)
    for name, a in good.items():
        path = root / f'{name}.tif'; tifffile.imwrite(path, a); before = path.read_bytes(); run(HERE / 'second_look.py', *ask(path, '--pictures', 1)); assert path.read_bytes() == before, 'the prediction file changed'
        d = json.loads((root / 'out/second-look.json').read_text())['second_look']; seen[name] = (d, np.asarray(Image.open(root / 'out/place-01.png')).astype(int))
    d, view = seen['uint8']; best = d[0]; x, y, s = best['picture_x'], best['picture_y'], best['picture_side']
    assert best['share'] > 0 and x + s > 380 and y < 120 and view.max() == 255 and 230 in view and 'side or scrambled' in best['warning']
    assert (view[100:100 + s, 100:100 + s] == ink[y:y + s, x:x + s, None]).all(), 'the preview is not the ink that was ranked'
    X, Y, Z = best['scroll_xyz']; assert abs((X - 100) - (x + s / 2)) <= 10 and abs((Y - 100) - (y + s / 2)) <= 10 and Z == 500
    for name, (e, v) in seen.items(): assert e == d and np.abs(v - view).max() <= 1, f'{name} gives a different result'
    bad = dict(channels=(np.stack([ink] * 3, -1), 'flat ink map'), layers=(np.stack([ink] * 5), 'flat ink map'), float_255=(ink.astype(np.float32), 'from 0 to 1'), negative=(ink / 255. - .5, 'from 0 to 1'), nan=(np.where(ink, np.nan, 0).astype(np.float32), 'NaN'), signed=(ink.astype(np.int16), 'Use uint8'), wide=(ink.astype(np.uint32), 'Use uint8'), mask=((ink > 0).astype(np.uint8), 'scale is unclear'), low_uint16=(ink.astype(np.uint16), 'scale is unclear'), turned=(ink[:, :400].T.repeat(2, 1), 'different shapes'))
    for name, (a, words) in bad.items(): tifffile.imwrite(root / f'{name}.tif', a, photometric='minisblack'); run(HERE / 'second_look.py', *ask(root / f'{name}.tif'), fails=words)
    (root / 'text.tif').write_text('not a picture'); run(HERE / 'second_look.py', *ask(root / 'text.tif'), fails='cannot read')
    run(HERE / 'second_look.py', *ask(root / 'uint8.tif')[:4], root, '--um', 50, '--out', root / 'out2', fails='x.tif, y.tif and z.tif')
    run(HERE / 'before_after.py', root, root / 'out/second-look.json', root / 'ba.png', fails='A plain surface has no before list')
    big = np.kron(ink[:, :450], np.ones((10, 10), np.uint8)); tifffile.imwrite(root / 'big.tif', big)   # fine pixels, averaged in pairs before ranking
    for n in 'xyz': tifffile.imwrite(tif / f'{n}.tif', tifffile.imread(tif / f'{n}.tif')[:, :45])
    run(HERE / 'second_look.py', 'surface', '--prediction', root / 'big.tif', '--tifxyz', tif, '--um', 5, '--out', root / 'out', '--pictures', 1); q = json.loads((root / 'out/second-look.json').read_text())['second_look'][0]; x, y, s = q['picture_x'], q['picture_y'], q['picture_side']
    assert (np.asarray(Image.open(root / 'out/place-01.png'))[1000:1000 + s, 1000:1000 + s] == big[y:y + s, x:x + s, None]).all(); return len(good), len(bad) + 1


def readers(root):
    """Another reader's ink: HerculeX's own list stays as it was, only the left-out pieces change, and the default is untouched."""
    level = scan(root, 5); old = level / 'faces/level-0'; new = level / 'faces/level-0-studio'; g = np.random.default_rng(9)
    for f in old.rglob('*.png'):
        to = new / f.relative_to(old); to.parent.mkdir(parents=True, exist_ok=True); a = np.asarray(Image.open(f))
        if f.name.endswith('-taught.png'): a = np.where(g.random(a.shape) < .04, 255, 0).astype(np.uint8) * (a > 0)   # another scale
        Image.fromarray(a.astype(np.uint8)).save(to)
    for f in old.rglob('*-side.json'): (new / f.relative_to(old)).write_text(json.dumps(dict(json.loads(f.read_text()), scrambled=.5)))
    gone = sorted(new.rglob('*-taught.png'))[0]; gone.unlink()   # a reader may not have read every piece
    def go(out, *more):
        said = run(HERE / 'second_look.py', 'herculex', level, '--out', root / out, '--pictures', 1, *more)
        return said, {f.name: f.read_bytes() for f in (root / out).iterdir()}
    plain, plain_files = go('plain'); assert go('named', '--reader', 'reader-v3') == (plain, plain_files), 'naming the default reader changed the output'
    said, _ = go('studio', '--reader', 'studio'); a, b = [json.loads((root / o / 'second-look.json').read_text()) for o in ('plain', 'studio')]
    assert b['normal'] == a['normal'] and b['summary']['reader'] == 'studio' and 'reader' not in a['summary'] and 'not tuned' in said and 'not tuned' not in plain
    assert b['second_look'] and b['second_look'] != a['second_look'] and all(r['warning'].startswith('studio: ') and r['why'] for r in b['second_look'])
    listed = {(r['unit'], r['piece']) for r in a['normal']}; why = {(r['unit'], r['piece']): r['why'] for r in a['second_look']}
    for r in b['second_look']:
        key = r['unit'], r['piece']; assert why.get(key, r['why']) == r['why'], 'the reason HerculeX left a piece out changed'
        stem = new / r['unit'] / f"piece-{r['piece']:04d}"; assert key not in listed and f'{stem}-taught.png' != str(gone)
        x, y, s = r['picture_x'], r['picture_y'], r['picture_side']; assert np.asarray(Image.open(f'{stem}-taught.png'))[y:y + s, x:x + s].any()
    run(HERE / 'before_after.py', level, root / 'studio/second-look.json', root / 'ba.png'); assert (root / 'ba.png').exists()
    run(HERE / 'second_look.py', 'herculex', level, '--out', root / 'x', '--reader', 'nobody', fails='Readers saved here: reader-v3, studio')
    run(HERE / 'second_look.py', 'herculex', level, '--out', root / 'x', '--reader', '../level-0', fails='no saved results')
    old.rename(level / 'faces/away'); said, _ = go('only', '--reader', 'studio'); d = json.loads((root / 'only/second-look.json').read_text())
    assert d['normal'] == [] and d['second_look'] and all(r['why'].startswith('HerculeX has no Reader v3') for r in d['second_look'])
    return len(b['second_look'])


def pages(root, binary):
    """The viewer page: a new folder with the extra places as its boxes, and nothing of HerculeX's is changed."""
    run(HERE / 'made_up_demo.py', root); level = root / 'unwrapping/level/made-up/scan'
    run(HERE / 'second_look.py', 'herculex', level, '--out', root / 'out', '--pictures', 0); found = root / 'out/second-look.json'
    places = json.loads(found.read_text())['second_look']; sheets = root / 'website/sheets'; old = sheets / 'p'; old.mkdir(parents=True)
    if binary:   # a page made by HerculeX itself
        program = Path(binary).resolve(); subprocess.run([program, 'viewer.sheet_tiles', 'made-up', 'scan', '.01', 'p', 'sheet,taught', '--review-surface', 's'], check=True, stdout=subprocess.DEVNULL, cwd=program.parents[2],
                       env=dict(os.environ, HERCULEX_OUTPUTS=str(root), HERCULEX_LIBRARY=str(root / 'library'), HERCULEX_DATA=str(root / 'data')))
    else:        # the same layout, written by hand
        meta = dict(title='made up', scan='level/made-up/scan', layers=[dict(path='sheet'), dict(path='../other/ink')], boxes=[])
        (old / 'index.html').write_text('<script>\n        const M = ' + json.dumps(meta) + ',\n            TOP = 32,\n            END = 0;\n</script>\n')
    before = {p: p.read_bytes() for p in root.rglob('*') if p.is_file()}
    for _ in range(2): run(HERE / 'viewer_page.py', level, found, old)          # running it again replaces its own page
    assert all(p.read_bytes() == b for p, b in before.items()), 'viewer_page.py changed a file that was already there'
    made = sheets / 'p-second-look'; html = (made / 'index.html').read_text()
    meta = json.loads(html[html.find('const M = ') + 10:html.find(',\n            TOP = 32,')])
    assert [(b['x'], b['y'], b['w'], b['h']) for b in meta['boxes']] == [(r['x_mm'], r['y_mm'], r['width_mm'], r['height_mm']) for r in places] and places
    assert all(l['path'].startswith('../') for l in meta['layers']) and meta['layers'][0]['path'] == '../p/sheet' and meta['title'].endswith('second look')
    assert sorted(p.name for p in made.iterdir()) == ['index.html', 'made-by-second-look.txt']
    (made / 'made-by-second-look.txt').unlink(); run(HERE / 'viewer_page.py', level, found, old, fails='was not made by this script')
    other = root / 'unwrapping/level/other/scan'; other.mkdir(parents=True); run(HERE / 'viewer_page.py', other, found, old, fails='Nothing was written')
    (sheets / 'q').mkdir(); (sheets / 'q/index.html').write_text('<p>another layout</p>'); run(HERE / 'viewer_page.py', level, found, sheets / 'q', fails='not laid out')
    assert not (sheets / 'q-second-look').exists()
    real = root / 'runs/unroll/made-up/root/website/sheets/sheet-made-up-level'; real.mkdir(parents=True); (real / 'index.html').write_text((old / 'index.html').read_text()); (sheets / 'trace').symlink_to(real)
    for _ in range(2): said = run(HERE / 'viewer_page.py', level, found, sheets / 'trace')
    served = sheets / 'trace-second-look'; assert '/sheets/trace-second-look/index.html' in said and served.is_symlink() and served.resolve().parent == real.parent.resolve() and sorted(p.name for p in real.iterdir()) == ['index.html']
    html = (served / 'index.html').read_text(); assert json.loads(html[html.find('const M = ') + 10:html.find(',\n            TOP = 32,')])['layers'][0]['path'].startswith('../trace/')
    served.unlink(); served.mkdir(); run(HERE / 'viewer_page.py', level, found, sheets / 'trace', fails='was not made by this script')
    run(HERE / 'viewer_page.py', level, root / 'none.json', old, fails='cannot read')
    return f"viewer page with {len(places)} places, also through a linked page, {'on a page made by HerculeX' if binary else 'on a hand-written page'}, nothing already there changed"


def left_out(root):
    """Empty places are dropped and counted, too-heavy places are counted, and a scan nobody could check says so."""
    run(HERE / 'made_up_demo.py', root); level = root / 'unwrapping/level/made-up/scan'; unit = level / 'faces/level-0/unit'
    saved = {n: (unit / f'piece-{n:04d}-taught.png').read_bytes() for n in range(1, 5)}
    def fill(n, value):   # put one piece's ink picture back, or paint its whole papyrus one grey
        path = unit / f'piece-{n:04d}-taught.png'; path.write_bytes(saved[n])
        if value is not None: Image.fromarray(np.where(np.asarray(Image.open(unit / f'piece-{n:04d}.png')) > 0, value, 0).astype(np.uint8)).save(path)
    def go(fails=None):
        said = run(HERE / 'second_look.py', 'herculex', level, '--out', root / 'out', fails=fails)
        return said, None if fails else json.loads((root / 'out/second-look.json').read_text())
    said, plain = go(); assert 'Left out' not in said and 'Not checked' not in said and not {'no_strong_ink', 'too_heavy'} & set(plain['summary'])
    fill(2, 0); fill(4, 0); said, d = go()
    assert d['normal'] == plain['normal'] and [r['piece'] for r in d['second_look']] == [3] and d['summary']['no_strong_ink'] == 2 and 'no strong ink: 2 places' in said and 'Nothing more' not in said
    fill(3, 0); said, d = go(); assert d['second_look'] == [] and d['normal'] == plain['normal'] and 'No strong ink found on the pieces left out. Nothing more to suggest.' in said
    for n in (2, 3): fill(n, None)
    fill(4, 255); said, d = go()
    assert d['summary']['too_heavy'] >= 1 and 'more than 25 percent strong ink' in said and 4 not in [r['piece'] for r in d['second_look']] and d['normal'] == plain['normal']
    fill(4, None); (unit / 'piece-0002-taught.png').unlink(); said, d = go(); assert 'Not checked: 1 of 4 pieces' in said and d['summary']['missing'] == 1
    for p in unit.glob('*-taught.png'): p.unlink()
    nothing = "No Reader v3 ink pictures found in this scan, so nothing was checked. Run HerculeX's ink reader first."
    go(fails=nothing)
    for n in range(1, 5): (unit / f'piece-{n:04d}-taught.png').write_bytes(saved[n]); (unit / f'piece-{n:04d}.png').unlink()   # ink but no papyrus pictures
    go(fails=nothing)
    return 'empty places dropped and counted, too-heavy places counted, a scan with no ink pictures says nothing was checked'


def arrays(root):
    """Ink maps saved as .npy, the way ink-sdk and Reader v3 save them, with NaN off the papyrus."""
    tif = root / 'grid'; tif.mkdir(parents=True); yy, xx = np.mgrid[:45, :50]; grid = [xx * 10. + 100, yy * 10. + 100, np.full((45, 50), 500.)]
    def lay(hole=False):
        for n, v in zip('xyz', grid):
            v = v.copy()
            if hole: v[20:30, 10:30] = 0
            tifffile.imwrite(tif / f'{n}.tif', v.astype(np.float32))
    ink = np.zeros((450, 500), np.float32); ink[20:120, 380:470] = .9; ink[300:420, 30:60] = .6
    def go(a, um=50, name='probability', *more, fails=None):
        path = root / f'{name}.npy'; np.save(path, a); before = path.read_bytes()
        said = run(HERE / 'second_look.py', 'surface', '--prediction', path, '--tifxyz', tif, '--um', um, '--out', root / 'out', *more, fails=fails)
        assert path.read_bytes() == before and 'Warning' not in said
        return said, None if fails else json.loads((root / 'out/second-look.json').read_text())
    lay(); as_tif = root / 'same.tif'; tifffile.imwrite(as_tif, ink)
    run(HERE / 'second_look.py', 'surface', '--prediction', as_tif, '--tifxyz', tif, '--um', 50, '--out', root / 'tif'); wanted = json.loads((root / 'tif/second-look.json').read_text())['second_look']
    strip = lambda d: [{k: v for k, v in r.items() if k != 'scroll_xyz'} for r in d]; assert wanted
    for kind in (np.float32, np.float16, np.float64): assert strip(go(ink.astype(kind))[1]['second_look']) == strip(wanted), kind
    off = ink.astype(np.float16); off[200:300, 100:300] = np.nan; said, d = go(off, 50, 'holed', '--pictures', 1); nan = d['second_look']
    lay(hole=True); assert strip(nan) == strip(go(ink)[1]['second_look']) and strip(nan) != strip(wanted), 'NaN must count as off the papyrus'
    lay(); fine = np.kron(ink, np.ones((2, 2), np.float16)).astype(np.float16); plain = strip(go(fine, 5 )[1]['second_look'])
    fine[::2, ::2] = np.nan; assert strip(go(fine, 5)[1]['second_look']) == plain, 'a few NaN pixels changed the average'
    said, d = go(np.zeros((450, 500), np.float16)); assert d['second_look'] == [] and d['summary']['no_strong_ink'] >= 1 and 'No strong ink found. Nothing to suggest.' in said
    go(np.full((450, 500), np.nan, np.float16), fails='only NaN'); go(np.where(ink > 0, np.inf, 0), fails='infinity'); go(ink * 255, fails='from 0 to 1'); go(np.stack([ink] * 3), fails='flat ink map')
    with open(root / 'packed.npy', 'wb') as f: np.savez(f, a=ink)
    run(HERE / 'second_look.py', 'surface', '--prediction', root / 'packed.npy', '--tifxyz', tif, '--um', 50, '--out', root / 'out', fails='cannot read')
    tifffile.imwrite(root / 'preview.tif', (ink * 255).astype(np.uint8)); np.save(root / 'probability.npy', ink)
    run(HERE / 'second_look.py', 'surface', '--prediction', root / 'preview.tif', '--tifxyz', tif, '--um', 50, '--out', root / 'out', fails='Give probability.npy')
    wide = np.zeros((450, 1500), np.float32); wide[:, :450] = .9; wide[100:200, 1300:1400] = .9   # one corner far too heavy, one ordinary mark
    for n, v in zip('xyz', np.mgrid[:45, :150][::-1].tolist() + [np.full((45, 150), 500.).tolist()]): tifffile.imwrite(tif / f'{n}.tif', np.asarray(v, np.float32) * 10 + 100)
    said, d = go(wide); assert d['summary']['too_heavy'] >= 1 and d['second_look'] and all(r['share'] <= .25 for r in d['second_look']) and 'more than 25 percent strong ink' in said
    return '.npy maps accepted (float16, float32, float64), NaN treated as off the papyrus, preview.tif refused'


def tidy(root):
    """Warned places cannot crowd out the others, the CSV always has the same columns, and mistakes stop with a plain message."""
    row = lambda i, share, warning: dict(agreed=0, share=share, warning=warning, x_mm=30. * i, y_mm=0.)
    rows = [row(i, .2 - i / 1e4, 'check the side') for i in range(60)] + [row(100 + i, .05 - i / 1e4, '') for i in range(50)]
    got = second_look.choose(rows, kind=lambda r: bool(r['warning'])); assert [sum(bool(r['warning']) == k for r in got) for k in (True, False)] == [40, 40] and got == sorted(got, key=lambda r: -r['share'])
    few = rows[:9] + rows[60:69]; assert second_look.choose(few, kind=lambda r: bool(r['warning'])) == second_look.choose(few), 'a short list must not change'
    run(HERE / 'made_up_demo.py', root); level = root / 'unwrapping/level/made-up/scan'; unit = level / 'faces/level-0/unit'; tool = HERE / 'second_look.py'
    header = lambda: (root / 'out/second-look.csv').read_text().splitlines()[0]
    run(tool, 'herculex', level, '--out', root / 'out'); full = header()
    keep = {p: p.read_bytes() for p in unit.glob('*-taught.png')}
    for p in keep: Image.fromarray(np.zeros_like(np.asarray(Image.open(p)))).save(p)
    run(tool, 'herculex', level, '--out', root / 'out'); assert header() == full and full.startswith('rank,share,why,warning')
    for p, b in keep.items(): p.write_bytes(b)
    run(tool, 'herculex', level, '--out', root / 'x', '--pictures', -1, fails='0 or more'); (root / 'file').write_text('kept')
    run(tool, 'herculex', level, '--out', root / 'file', fails='is a file'); run(tool, 'herculex', root / 'no', '--out', root / 'x', fails='no sheet/layout.json'); assert not (root / 'x').exists()
    run(HERE / 'before_after.py', level, root / 'none.json', root / 'b.png', fails='cannot read')
    (level / 'faces/level-0-studio').mkdir(); run(tool, 'herculex', level, '--out', root / 'x', '--reader', 'studio', fails='holds no ink pictures')
    first = sorted(keep)[0]; Image.fromarray(np.zeros((90, 90), np.uint8)).save(first); run(tool, 'herculex', level, '--out', root / 'x', fails='different sizes')
    return 'warned places cannot crowd out the others, the CSV columns never change, mistakes stop with a plain message'


def example(root):
    """The packaged PHerc. 846B pieces: nothing on the normal list, four extra places, one with a side warning."""
    scan_ = HERE / 'example/PHerc0846B'
    if not scan_.exists(): return 'example/PHerc0846B is missing, so it was not tested'
    run(HERE / 'second_look.py', 'herculex', scan_, '--out', root, '--pictures', 4); d = json.loads((root / 'second-look.json').read_text()); got = d['second_look']
    assert d['normal'] == [] and [r['piece'] for r in got] == [4383, 4504, 4600, 4603] and all(r['why'] == 'two sample squares were quiet' for r in got)
    assert [bool(r['warning']) for r in got] == [False, False, True, False] and '88%' in got[2]['warning'] and len(list(root.glob('place-*.png'))) == 4
    for r in got: assert r['upside_down'] and not r['mirrored']
    return 'example gives 0 normal and 4 extra places, with a side warning on piece 4600'


def other_side(root):
    """Surface mode --other-side: quiet, strong, exact 40 percent boundary, wrong shape, missing file, and unchanged order."""
    tif = root / 'grid'; tif.mkdir(parents=True); yy, xx = np.mgrid[:45, :90]
    for n, v in zip('xyz', (xx * 10. + 100, yy * 10. + 100, np.full((45, 90), 500.))): tifffile.imwrite(tif / f'{n}.tif', v.astype(np.float32))
    ink = np.zeros((450, 900), np.uint8); ink[100:200, 100:200] = 240; ink[100:180, 600:680] = 240   # two separate places, 10000 px and 6400 px
    p_path = root / 'fwd.tif'; tifffile.imwrite(p_path, ink)
    def go(other_path=None, out='out', fails=None):
        args = ['surface', '--prediction', p_path, '--tifxyz', tif, '--um', 50, '--out', root / out]
        if other_path is not None: args += ['--other-side', other_path]
        said = run(HERE / 'second_look.py', *args, fails=fails)
        if fails is not None: return said, None, None
        return said, json.loads((root / out / 'second-look.json').read_text()), list(csv.DictReader(open(root / out / 'second-look.csv')))
    _, base, _ = go(out='base'); assert len(base['second_look']) == 2 and 'other_side' not in base['summary'] and all('here' not in r and 'other' not in r for r in base['second_look'])
    same_places = lambda d: [(r['x_mm'], r['y_mm'], r['share'], r['picture_x'], r['picture_y'], r['picture_side']) for r in d['second_look']] == [(r['x_mm'], r['y_mm'], r['share'], r['picture_x'], r['picture_y'], r['picture_side']) for r in base['second_look']]
    quiet = np.zeros_like(ink); quiet[100:110, 100:200] = 240; tifffile.imwrite(root / 'quiet.tif', quiet)   # 10% on place 1, 0% on place 2
    said, d, rows = go(root / 'quiet.tif', 'quiet')
    assert same_places(d) and 'Whole-map strong ink:' in said and 'stronger overall' not in said and d['summary']['other_side'] < d['summary']['this_side']
    assert all('which side' not in r['warning'] and 'no scrambled check' in r['warning'] for r in d['second_look'])
    assert float(rows[0]['here']) == d['second_look'][0]['share'] and float(rows[0]['other']) == d['second_look'][0]['other'] and d['second_look'][0]['other'] > 0 and d['second_look'][1]['other'] == 0
    mid = np.zeros_like(ink); mid[100:160, 100:200] = 240; tifffile.imwrite(root / 'mid.tif', mid)           # 60% on place 1, 0% on place 2
    said, d, _ = go(root / 'mid.tif', 'mid')
    assert same_places(d) and '60%' in d['second_look'][0]['warning'] and 'limit 40%' in d['second_look'][0]['warning'] and 'which side' not in d['second_look'][1]['warning'] and 'stronger overall' not in said
    strong = np.zeros_like(ink); strong[100:250, 100:200] = 240; strong[100:200, 600:700] = 240; tifffile.imwrite(root / 'strong.tif', strong)   # stronger on both places and overall
    said, d, _ = go(root / 'strong.tif', 'strong')
    assert same_places(d) and 'stronger overall' in said and d['summary']['other_side'] > d['summary']['this_side']
    assert all('scored higher than this side' in r['warning'] for r in d['second_look'])
    exact = np.zeros_like(ink); exact[100:140, 100:200] = 240; tifffile.imwrite(root / 'exact40.tif', exact)   # 4000 of 10000 px = 40% exactly
    _, d, _ = go(root / 'exact40.tif', 'exact40')
    assert same_places(d) and 'which side' not in d['second_look'][0]['warning']
    over = exact.copy(); over[140, 100] = 240; tifffile.imwrite(root / 'over40.tif', over)                     # 4001 of 10000 px = just over 40%
    _, d, _ = go(root / 'over40.tif', 'over40')
    assert same_places(d) and 'limit 40%' in d['second_look'][0]['warning'] and 'which side' in d['second_look'][0]['warning']
    tifffile.imwrite(root / 'wrong_shape.tif', np.zeros((450, 800), np.uint8))
    go(root / 'wrong_shape.tif', 'bad1', fails='same shape')
    go(root / 'missing.tif', 'bad2', fails='cannot read')
    tifffile.imwrite(root / 'rgb.tif', np.zeros((450, 900, 3), np.uint8), photometric='minisblack')
    go(root / 'rgb.tif', 'bad3', fails='flat ink map')
    return 'quiet, strong, exact 40 percent, wrong shape and missing file checked; order unchanged'


def main():
    binary = os.environ.get('HERCULEX'); same = checked = 0
    with tempfile.TemporaryDirectory() as t:
        t = Path(t); print(f'ok: {sides()} side records'); print(f'ok: {captions(t / "captions")} captions'); print('ok: %d ways of saving a surface ink map, %d unclear ones refused' % surfaces(t / 'surface')); print('ok:', example(t / 'example')); print(f'ok: another reader, {readers(t / "readers")} extra places from its ink, normal list unchanged'); print('ok:', pages(t / 'pages', binary)); print('ok:', left_out(t / 'left')); print('ok:', arrays(t / 'arrays')); print('ok:', other_side(t / 'other')); print('ok:', tidy(t / 'tidy'))
    with tempfile.TemporaryDirectory() as t:
        for seed in range(12):
            root = Path(t) / str(seed); level = scan(root, seed); before = {p: p.read_bytes() for p in level.rglob('*') if p.is_file()}
            subprocess.run([sys.executable, HERE / 'second_look.py', 'herculex', level, '--out', root / 'out', '--pictures', '1'], check=True, stdout=subprocess.DEVNULL)
            assert before == {p: p.read_bytes() for p in level.rglob('*') if p.is_file()}, 'an input file changed'
            d = json.loads((root / 'out/second-look.json').read_text()); assert all(not r['why'] for r in d['normal']) and all(r['why'] for r in d['second_look'])
            every = d['normal'] + d['second_look']
            for i, a in enumerate(every):
                for b in every[:i]: assert abs(a['x_mm'] - b['x_mm']) >= 19.98 or abs(a['y_mm'] - b['y_mm']) >= 19.98, 'two places overlap'
            for r in every:   # the picture coordinates must hold the ink share that was reported, whatever the mirroring
                assert abs(share_again(level, r) - r['share']) < 1e-4, ('picture coordinates point somewhere else', seed, r)
                checked += 1
            if binary:
                subprocess.run([binary, 'viewer.window_proposals', 'fixture', 'volume'], check=True, stdout=subprocess.DEVNULL, env=dict(os.environ, HERCULEX_OUTPUTS=str(root)))
                own = json.loads((level / 'sheet/proposals.json').read_text())['boxes']; mine = d['normal']
                key = lambda b: tuple(round(b[k], 2) for k in ('x_mm', 'y_mm')) if 'x_mm' in b else (round(b['x'], 2), round(b['y'], 2))
                assert len(own) == len(mine), (seed, len(own), len(mine))
                for a, b in zip(own, mine): assert max(abs(p - q) for p, q in zip(key(a), key(b))) < .011 and abs(a['share'] - b['share']) < 1.1e-4, (seed, a, b)
                same += len(own)
    print(f'ok: 12 made-up scans, {checked} picture coordinates recomputed' + (f', {same} normal places identical to HerculeX' if binary else ', HerculeX not compared (set HERCULEX to compare)'))


if __name__ == '__main__':
    if sys.argv[1:2] == ['--make'] and len(sys.argv) == 3: print('made-up scan:', scan(Path(sys.argv[2]), 3))
    elif len(sys.argv) > 1: raise SystemExit(__doc__)
    else: main()
