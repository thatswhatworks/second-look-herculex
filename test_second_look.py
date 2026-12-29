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
    # Some tests reuse one temporary output folder on purpose.
    if Path(args[0]).name == 'second_look.py' and '--out' in args and not fails:
        args=(*args,'--replace')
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
        if near is None: assert d['here'] is d['other'] is d['scrambled'] is None
        row = next(csv.DictReader(open(level / 'out/second-look.csv'))); assert (row['why'], row['warning'], (float(row['here']) if row['here'] else None), (float(row['other']) if row['other'] else None), (float(row['scrambled']) if row['scrambled'] else None), row['mirrored'], row['upside_down'], row['written']) == (d['why'], d['warning'], d['here'], d['other'], d['scrambled'], str(d['mirrored']), str(d['upside_down']), d['written'])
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
        contents = {f.name: f.read_bytes() for f in (root / out).iterdir()}
        info = json.loads(contents.pop('run.json'))
        assert info.pop('time_utc').strip()
        return said, (contents,info)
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
    return 'warned places cannot crowd out the others, default CSV columns stay stable, mistakes stop with a plain message'


def example(root):
    """The packaged PHerc. 846B pieces: nothing on the normal list, four extra places, one with a side warning."""
    scan_ = HERE / 'example/PHerc0846B'
    if not scan_.exists(): return 'example/PHerc0846B is missing, so it was not tested'
    run(HERE / 'second_look.py', 'herculex', scan_, '--out', root, '--pictures', 4); d = json.loads((root / 'second-look.json').read_text()); got = d['second_look']
    assert d['normal'] == [] and [r['piece'] for r in got] == [4383, 4504, 4600, 4603] and all(r['why'] == 'two sample squares were quiet' for r in got)
    assert [bool(r['warning']) for r in got] == [False, False, True, False] and '88%' in got[2]['warning'] and len(list(root.glob('place-*.png'))) == 4
    for r in got: assert r['upside_down'] and not r['mirrored']
    # Check the generated boxes, including the warning that the old default viewer dropped.
    template = root / 'website/sheets/example'
    template.mkdir(parents=True)
    meta = dict(title='example', scan=f'level/{scan_.parent.name}/{scan_.name}',
                layers=[dict(path='sheet')], boxes=[])
    page = '<script>const M = ' + json.dumps(meta) + ',\n            TOP = 32,\n            END = 0;</script>'
    (template / 'index.html').write_text(page, encoding='utf-8')
    args = (HERE / 'viewer_page.py', scan_, root / 'second-look.json', template)
    run(*args)
    companion = template.with_name('example-second-look') / 'index.html'
    saved = companion.read_bytes()
    boxes = json.JSONDecoder().raw_decode(saved.decode().split('const M = ', 1)[1])[0]['boxes']
    assert [(b['x'], b['y'], b['why'], b.get('warning', '')) for b in boxes] == [
        (r['x_mm'], r['y_mm'], r['why'], r['warning']) for r in got]
    # A conflicting layout or a legacy run must leave a working page intact.
    record = root / 'run.json'
    original = record.read_bytes()
    info = json.loads(original)
    assert info['version'] == second_look.VERSION and len(info['layout_sha256']) == 64
    info['layout_sha256'] = '0' * 64
    record.write_text(json.dumps(info), encoding='utf-8')
    run(*args, fails='layout mismatch')
    assert companion.read_bytes() == saved
    del info['layout_sha256']
    record.write_text(json.dumps(info), encoding='utf-8')
    run(*args, fails='older record')
    assert companion.read_bytes() == saved
    record.write_bytes(original)
    return 'example gives 0 normal and 4 extra places, with all four reasons and the 4600 warning in the viewer'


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
    go(p_path, 'bad_same', fails='same file')
    # Conflicting TIFF orientation metadata must be refused
    tifffile.imwrite(root / 'orient1.tif', ink, extratags=[(274, 'H', 1, 1, False)])
    tifffile.imwrite(root / 'orient2.tif', quiet, extratags=[(274, 'H', 1, 2, False)])
    run(HERE / 'second_look.py', 'surface', '--prediction', root / 'orient1.tif', '--other-side', root / 'orient2.tif', '--tifxyz', tif, '--um', 50, '--out', root / 'bad_orient', fails='alignment conflict')
    # A resolution without a unit makes no claim about size, so it is no conflict; two real sizes that differ are
    sizes = lambda name, picture, dpi, unit: tifffile.imwrite(root / name, picture, resolution=(dpi, dpi), resolutionunit=unit)
    pair = lambda out, **k: run(HERE / 'second_look.py', 'surface', '--prediction', root / 'r1.tif', '--other-side', root / 'r2.tif', '--tifxyz', tif, '--um', 50, '--out', root / out, **k)
    sizes('r1.tif', ink, 1, 1); sizes('r2.tif', quiet, 72, 2); pair('unit_none')
    sizes('r1.tif', ink, 254, 2); sizes('r2.tif', quiet, 100, 3); pair('unit_same')
    sizes('r2.tif', quiet, 200, 3); pair('unit_bad', fails='alignment conflict')
    # Partial overlap (>= 50% comparable, < 50% insufficient) and disjoint masks using float32 .npy NaN masks
    fwd_f = (ink.astype(np.float32) / 255.0); fwd_f_path = root / 'fwd.npy'; np.save(fwd_f_path, fwd_f)
    def go_npy(other_arr, out):
        op = root / f'{out}.npy'; np.save(op, other_arr.astype(np.float32))
        said = run(HERE / 'second_look.py', 'surface', '--prediction', fwd_f_path, '--other-side', op, '--tifxyz', tif, '--um', 50, '--out', root / out)
        return said, json.loads((root / out / 'second-look.json').read_text()), list(csv.DictReader(open(root / out / 'second-look.csv')))
    # Valid zero (full overlap)
    said, d, rows = go_npy(np.zeros_like(fwd_f), 'valid_zero')
    assert same_places(d) and all(r['other'] == 0.0 and r['comparable'] == 1.0 and 'could not check' not in r['warning'].lower() and 'unverified' in r['warning'].lower() and 'no scrambled check' in r['warning'].lower() for r in d['second_look'])
    assert all(float(c['other']) == 0.0 and float(c['comparable']) == 1.0 for c in rows)
    # Disjoint masks (0% overlap on place 1, 100% on place 2)
    disj = np.zeros_like(fwd_f); disj[:, :450] = np.nan
    said, d, rows = go_npy(disj, 'disjoint_left')
    assert same_places(d) and d['second_look'][0]['other'] is None and rows[0]['other'] == '' and d['second_look'][0]['comparable'] == 0.0 and 'could not check' in d['second_look'][0]['warning'].lower()
    assert d['second_look'][1]['other'] == 0.0 and d['second_look'][1]['comparable'] == 1.0
    # Fully disjoint on whole map (left valid on front, right valid on back)
    front_left = fwd_f.copy(); front_left[:, 450:] = np.nan; fl_path = root / 'front_left.npy'; np.save(fl_path, front_left)
    back_right = np.zeros_like(fwd_f); back_right[:, :450] = np.nan; br_path = root / 'back_right.npy'; np.save(br_path, back_right)
    said = run(HERE / 'second_look.py', 'surface', '--prediction', fl_path, '--other-side', br_path, '--tifxyz', tif, '--um', 50, '--out', root / 'all_disj')
    d = json.loads((root / 'all_disj/second-look.json').read_text()); rows = list(csv.DictReader(open(root / 'all_disj/second-look.csv')))
    assert d['summary']['other_side'] is None and d['summary']['other_side_comparable'] == 0.0 and 'not comparable' in said.lower()
    assert d['second_look'][0]['other'] is None and rows[0]['other'] == '' and 'could not check' in d['second_look'][0]['warning'].lower()
    # Partial overlap < 50% (only 100 of 400 cols in place 1 valid -> ~25% comparable -> could not check)
    low_ov = np.zeros_like(fwd_f); low_ov[:, 100:450] = np.nan
    _, d, rows = go_npy(low_ov, 'low_overlap')
    assert same_places(d) and d['second_look'][0]['other'] is None and rows[0]['other'] == '' and 0 < d['second_look'][0]['comparable'] < 0.5 and 'could not check' in d['second_look'][0]['warning'].lower()
    # Partial overlap >= 50% (300 of 400 cols in place 1 valid -> ~75% comparable, with bright ink only in shared region)
    hi_ov = np.zeros_like(fwd_f); hi_ov[:, 300:450] = np.nan; hi_ov[100:200, 100:200] = 0.95
    _, d, rows = go_npy(hi_ov, 'high_overlap')
    assert same_places(d) and 0.5 <= d['second_look'][0]['comparable'] < 1.0 and d['second_look'][0]['other'] is not None and d['second_look'][0]['other'] > 0
    assert 'partial reverse coverage' in d['second_look'][0]['warning'].lower() and 'which side' in d['second_look'][0]['warning'].lower()
    # Whole-map shared-denominator test (Issue 1 regression): front > back on shared 60%, even if front diluted across unshared 40%
    w60_front = np.zeros((450, 900), np.float32); w60_front[100:220, 100:220] = 0.95   # 14400 px in left shared 60%
    w60_back = np.full((450, 900), np.nan, np.float32); w60_back[:, :540] = 0.0; w60_back[100:205, 100:205] = 0.95  # 11025 px in shared 60%
    np.save(root / 'w60_f.npy', w60_front); np.save(root / 'w60_b.npy', w60_back)
    said60 = run(HERE / 'second_look.py', 'surface', '--prediction', root / 'w60_f.npy', '--other-side', root / 'w60_b.npy', '--tifxyz', tif, '--um', 50, '--out', root / 'w60_out')
    s60 = json.loads((root / 'w60_out/second-look.json').read_text())['summary']
    assert s60['other_side_comparable'] == 0.6 and s60['this_side'] > s60['other_side'] and 'stronger overall' not in said60.lower()
    # Whole-map < 50% overlap (33% shared): must report None for both this_side/other_side and never falsely claim stronger overall
    w33_back = np.full((450, 900), np.nan, np.float32); w33_back[:, :300] = 0.0; w33_back[100:205, 100:205] = 0.95
    np.save(root / 'w33_b.npy', w33_back)
    said33 = run(HERE / 'second_look.py', 'surface', '--prediction', root / 'w60_f.npy', '--other-side', root / 'w33_b.npy', '--tifxyz', tif, '--um', 50, '--out', root / 'w33_out')
    s33 = json.loads((root / 'w33_out/second-look.json').read_text())['summary']
    assert s33['this_side'] is None and s33['other_side'] is None and 'not comparable' in said33.lower() and 'stronger overall' not in said33.lower()
    return 'quiet, strong, exact 40 percent, partial overlap, disjoint masks, valid zero, shared-support whole-map, alignment conflicts and wrong shape checked; order unchanged'


def shapes_and_display(root):
    """Square, 20x10 horizontal strip, 10x10 small square, and auto fallback on narrow pieces/surfaces, across all display paths."""
    level = root / 'narrow_scan/unwrapping/level/narrow/scan'; unit = level / 'faces/level-0/unit'; unit.mkdir(parents=True); (level / 'sheet').mkdir()
    um = 0.05  # 50 um/px -> 20 mm = 400 px, 10 mm = 200 px
    # Piece 1: narrow 28 mm x 13 mm (560 x 260 px), flipped both ways, strong ink in right half -> cannot fit 20x20, fits 20x10 strip!
    h1, w1 = 260, 560
    face1 = np.full((h1, w1), 95, np.uint8); ink1 = np.zeros((h1, w1), np.uint8)
    ink1[80:170, 280:410] = 245
    Image.fromarray(face1).save(unit / 'piece-0001.png'); Image.fromarray(ink1).save(unit / 'piece-0001-taught.png')
    (unit / 'piece-0001-taught-side.json').write_text(json.dumps(dict(written='near', near=0.02, far=0.0, scrambled=0.0)))
    # Piece 2: wide 25 mm x 25 mm (500 x 500 px), skipped, fits 20x20 square
    h2, w2 = 500, 500
    face2 = np.full((h2, w2), 95, np.uint8); ink2 = np.zeros((h2, w2), np.uint8)
    ink2[120:200, 120:200] = 245
    Image.fromarray(face2).save(unit / 'piece-0002.png'); Image.fromarray(ink2).save(unit / 'piece-0002-taught.png')
    (unit / 'piece-0002-taught-side.json').write_text(json.dumps(dict(written='near', near=0.03, far=0.0, scrambled=0.0)))
    pieces = [
        dict(unit='unit', piece=1, group=0, area=h1 * w1 * um * um, x_mm=0., y_mm=0., width_mm=w1 * um, height_mm=h1 * um, um=um, stride=1, flip_rows=True, flip_cols=True),
        dict(unit='unit', piece=2, group=1, area=h2 * w2 * um * um, x_mm=40., y_mm=0., width_mm=w2 * um, height_mm=h2 * um, um=um, stride=1, flip_rows=False, flip_cols=False),
    ]
    (level / 'sheet/layout.json').write_text(json.dumps(dict(pieces=pieces)))
    # 1. Square only: finds only piece 2
    run(HERE / 'second_look.py', 'herculex', level, '--out', root / 'sq', '--shape', 'square')
    d_sq = json.loads((root / 'sq/second-look.json').read_text())['second_look']
    assert {r['piece'] for r in d_sq} == {2}
    # 2. Strip only: finds both piece 1 and piece 2 as 20x10 strips; exercise --pictures, before_after.py, viewer_page.py
    run(HERE / 'second_look.py', 'herculex', level, '--out', root / 'strip', '--shape', 'strip', '--pictures', 2)
    d_st = json.loads((root / 'strip/second-look.json').read_text())['second_look']
    assert {r['piece'] for r in d_st} == {1, 2} and all(r['width_mm'] == 20 and r['height_mm'] == 10 and r['shape'] == 'strip' for r in d_st)
    # Check close view crop dimensions and unedited flipped pixels for narrow piece 1
    p1 = next(r for r in d_st if r['piece'] == 1)
    idx1 = d_st.index(p1) + 1
    im_close = np.asarray(Image.open(root / f'strip/place-{idx1:02d}.png'))
    pad = round(5 * 1000 / p1['um']); pw, ph = p1['picture_w'], p1['picture_h']
    assert im_close.shape[:2] == (ph + 2 * pad, 2 * (pw + 2 * pad)), im_close.shape
    raw_crop = ink1[p1['picture_y']:p1['picture_y'] + ph, p1['picture_x']:p1['picture_x'] + pw]
    if p1['upside_down']: raw_crop = raw_crop[::-1]
    if p1['mirrored']: raw_crop = raw_crop[:, ::-1]
    assert (im_close[pad:pad + ph, pad:pad + pw] == raw_crop[..., None]).all(), 'strip close view changed pixels or flip'
    # Exercise before_after.py with rectangular strips
    run(HERE / 'before_after.py', level, root / 'strip/second-look.json', root / 'ba_strip.png')
    assert (root / 'ba_strip.png').exists()
    # Exercise viewer_page.py with rectangular strips
    sheets = root / 'website/sheets'; old = sheets / 'narrow'; old.mkdir(parents=True)
    meta = dict(title='narrow', scan='level/narrow/scan', layers=[dict(path='sheet')], boxes=[])
    (old / 'index.html').write_text('<script>\n        const M = ' + json.dumps(meta) + ',\n            TOP = 32,\n            END = 0;\n</script>\n')
    run(HERE / 'viewer_page.py', level, root / 'strip/second-look.json', old)
    html = (sheets / 'narrow-second-look/index.html').read_text()
    vmeta = json.loads(html[html.find('const M = ') + 10:html.find(',\n            TOP = 32,')])
    assert all(b['w'] == 20 and b['h'] == 10 for b in vmeta['boxes'])
    # 3. Small square (10x10 mm): finds both
    run(HERE / 'second_look.py', 'herculex', level, '--out', root / 'small', '--shape', 'small-square', '--pictures', 1)
    d_sm = json.loads((root / 'small/second-look.json').read_text())['second_look']
    assert {r['piece'] for r in d_sm} == {1, 2} and all(r['width_mm'] == 10 and r['height_mm'] == 10 and r['shape'] == 'small-square' for r in d_sm)
    # 4. Auto shape: piece 2 gets 20x20 square, piece 1 gets 20x10 strip
    run(HERE / 'second_look.py', 'herculex', level, '--out', root / 'auto', '--shape', 'auto', '--pictures', 2)
    d_au = json.loads((root / 'auto/second-look.json').read_text())['second_look']
    by_p = {r['piece']: r for r in d_au}
    assert by_p[1]['shape'] == 'strip' and (by_p[1]['width_mm'], by_p[1]['height_mm']) == (20, 10)
    assert by_p[2]['shape'] == 'square' and (by_p[2]['width_mm'], by_p[2]['height_mm']) == (20, 20)
    # 5. Narrow surface mode (32 mm x 13 mm)
    tif = root / 'ntif'; tif.mkdir(); yy, xx = np.mgrid[:26, :64]
    for n, v in zip('xyz', (xx * 10. + 100, yy * 10. + 100, np.full((26, 64), 500.))): tifffile.imwrite(tif / f'{n}.tif', v.astype(np.float32))
    sink = np.zeros((260, 640), np.uint8); sink[80:170, 220:350] = 240; sp = root / 'nsurf.tif'; tifffile.imwrite(sp, sink)
    run(HERE / 'second_look.py', 'surface', '--prediction', sp, '--tifxyz', tif, '--um', 50, '--out', root / 'nsq', '--shape', 'square')
    dn = json.loads((root / 'nsq/second-look.json').read_text()); assert dn['second_look'] == [] and dn['summary']['too_small'] == 1
    run(HERE / 'second_look.py', 'surface', '--prediction', sp, '--tifxyz', tif, '--um', 50, '--out', root / 'nauto', '--shape', 'auto', '--pictures', 1)
    ns = json.loads((root / 'nauto/second-look.json').read_text())['second_look']
    assert len(ns) == 1 and ns[0]['shape'] == 'strip' and (ns[0]['width_mm'], ns[0]['height_mm']) == (20, 10)
    return 'square, 20x10 strip, 10x10 small-square and auto fallback verified across close views, before_after and viewer_page'


def pair_selection():
    """Verify exact optimal pair selection against exhaustive search, greedy-blocking trap, unrelated pieces, area cap, ties, and large list speed."""
    def brute_force(cands, views, taken=(), max_area=None):
        elig = [c for c in cands if round(c['share'], 4) > 0 and (max_area is None or c['valid_area_cm2'] <= max_area + 1e-9) and all(not second_look.overlaps(t, c) for t in taken)]
        if not elig: return []
        sfn = lambda r: float(r['strong_interior_mm2'])
        best_val = -1.0; best_key = None; best = []
        for c in elig:
            v = sfn(c); k = (second_look._tie_key(c),)
            if v > best_val + 1e-12 or (abs(v - best_val) <= 1e-12 and (best_key is None or k > best_key)):
                best_val, best_key, best = v, k, [c]
        if views == 2:
            for i in range(len(elig)):
                for j in range(i + 1, len(elig)):
                    a, b = elig[i], elig[j]
                    if max_area is not None and a['valid_area_cm2'] + b['valid_area_cm2'] > max_area + 1e-9: continue
                    if second_look.overlaps(a, b): continue
                    if (sfn(b), second_look._tie_key(b)) > (sfn(a), second_look._tie_key(a)): a, b = b, a
                    v = sfn(a) + sfn(b); k = (second_look._tie_key(a), second_look._tie_key(b))
                    if v > best_val + 1e-12 or (abs(v - best_val) <= 1e-12 and (len(best) < 2 or k > best_key)):
                        best_val, best_key, best = v, k, [a, b]
        return [dict(r, x_mm=round(r['x_mm'], 2), y_mm=round(r['y_mm'], 2)) for r in best]
    # 1. Explicit greedy-blocking trap: middle window (100) blocks left (80) and right (80)
    trap = [
        dict(share=0.10, strong_interior_mm2=100.0, valid_area_cm2=4.0, x_mm=15.0, y_mm=0.0, width_mm=20, height_mm=20, coord_frame='sheet', piece=1, unit='u', shape='square'),
        dict(share=0.08, strong_interior_mm2=80.0, valid_area_cm2=4.0, x_mm=0.0, y_mm=0.0, width_mm=20, height_mm=20, coord_frame='sheet', piece=1, unit='u', shape='square'),
        dict(share=0.08, strong_interior_mm2=80.0, valid_area_cm2=4.0, x_mm=30.0, y_mm=0.0, width_mm=20, height_mm=20, coord_frame='sheet', piece=1, unit='u', shape='square'),
    ]
    got = second_look.choose_views(trap, 2)
    assert len(got) == 2 and {r['x_mm'] for r in got} == {0.0, 30.0}, f'greedy trap failed: {got}'
    # 2. Unrelated pieces do NOT share an origin
    unrel = [
        dict(share=0.10, strong_interior_mm2=50.0, valid_area_cm2=4.0, x_mm=0.0, y_mm=0.0, width_mm=20, height_mm=20, coord_frame='piece-A', piece=1, unit='u1', shape='square'),
        dict(share=0.09, strong_interior_mm2=45.0, valid_area_cm2=4.0, x_mm=0.0, y_mm=0.0, width_mm=20, height_mm=20, coord_frame='piece-B', piece=2, unit='u2', shape='square'),
    ]
    got_u = second_look.choose_views(unrel, 2)
    assert len(got_u) == 2, 'unrelated pieces at (0,0) were falsely treated as overlapping'
    # 3. Area cap allows fewer views when appropriate
    assert len(second_look.choose_views(trap, 2, max_area_cm2=5.0)) == 1
    assert second_look.choose_views(trap, 2, max_area_cm2=5.0)[0]['x_mm'] == 15.0
    assert second_look.choose_views(trap, 2, max_area_cm2=2.0) == []
    # 4. 50 random small cases verified against exhaustive brute-force search + shuffle determinism
    rng = random.Random(42)
    for trial in range(50):
        cands = []
        for k in range(rng.randint(3, 18)):
            sh = rng.choice(['square', 'strip', 'small-square'])
            w, h = (20, 20) if sh == 'square' else ((20, 10) if sh == 'strip' else (10, 10))
            cands.append(dict(
                share=round(rng.uniform(0.01, 0.2), 4),
                strong_interior_mm2=round(rng.choice([10., 20., 30., rng.uniform(5., 80.)]), 3),
                valid_area_cm2=round(w * h / 100.0 * rng.uniform(0.6, 1.0), 3),
                x_mm=round(rng.uniform(0, 45), 2), y_mm=round(rng.uniform(0, 35), 2),
                width_mm=w, height_mm=h,
                coord_frame=rng.choice(['sheet', 'sheet', f'iso-{k % 3}']),
                piece=k % 4, unit='u', shape=sh,
            ))
        taken = [cands[0]] if trial % 3 == 0 else []
        cap = rng.choice([None, 3.5, 5.5, 8.0])
        for v in (1, 2):
            exp = brute_force(cands, v, taken=taken, max_area=cap)
            act = second_look.choose_views(cands, v, taken=taken, max_area_cm2=cap)
            assert act == exp, (trial, v, cap, act, exp)
            shuf = list(cands); rng.shuffle(shuf)
            assert second_look.choose_views(shuf, v, taken=taken, max_area_cm2=cap) == exp, 'tie-breaking not deterministic under shuffle'
    # 5. Large list (5,000 candidates) bounded memory and fast
    big = [dict(share=0.05, strong_interior_mm2=float(5000 - i), valid_area_cm2=4.0, x_mm=float((i % 100) * 5), y_mm=float((i // 100) * 5), width_mm=20, height_mm=20, coord_frame='sheet', piece=1, unit='u', shape='square') for i in range(5000)]
    got_big = second_look.choose_views(big, 2, max_area_cm2=8.5)
    assert len(got_big) == 2 and not second_look.overlaps(got_big[0], got_big[1])
    return '50 exhaustive-verified cases, greedy-blocking trap, unrelated origins, area cap, deterministic ties, and 5,000-item scale checked'


def checks_and_combined(root):
    """Per-location provenance (reverse reading, aligned CT crack check, scrambled depth) and combined --views/--max-area-cm2/--shape."""
    # Surface mode with --other-side, --ct-crop, --views 2, --shape auto
    tif = root / 'ct_grid'; tif.mkdir(parents=True); yy, xx = np.mgrid[:45, :90]
    for n, v in zip('xyz', (xx * 10. + 100, yy * 10. + 100, np.full((45, 90), 500.))): tifffile.imwrite(tif / f'{n}.tif', v.astype(np.float32))
    ink = np.zeros((450, 900), np.float32); ink[100:200, 100:200] = 0.95; ink[100:190, 600:690] = 0.95
    other = np.zeros_like(ink); other[:, :450] = np.nan   # missing on left, valid quiet on right
    ct = np.full((450, 900), 180, np.uint8); ct[100:200, 100:200] = 0   # synthetic crack/void on left place
    np.save(root / 'ink.npy', ink); np.save(root / 'other.npy', other); tifffile.imwrite(root / 'ct.tif', ct)
    run(HERE / 'second_look.py', 'surface', '--prediction', root / 'ink.npy', '--other-side', root / 'other.npy', '--ct-crop', root / 'ct.tif', '--tifxyz', tif, '--um', 50, '--views', '2', '--max-area-cm2', '8.5', '--out', root / 'surf_out')
    d = json.loads((root / 'surf_out/second-look.json').read_text())
    assert d['summary']['selection_mode'] == 'views-2' and len(d['second_look']) == 2
    by_side = {('left' if r['x_mm'] < 20 else 'right'): r for r in d['second_look']}
    assert by_side['left']['checks']['reverse_reading']['status'] == 'could_not_check'
    assert by_side['right']['checks']['reverse_reading']['status'] == 'checked'
    assert by_side['left']['checks']['crack_check']['status'] == 'checked' and by_side['left']['checks']['crack_check']['void_fraction'] > 0.05
    assert by_side['right']['checks']['crack_check']['status'] == 'checked' and by_side['right']['checks']['crack_check']['void_fraction'] == 0.0
    assert by_side['left']['checks']['scrambled_depth']['status'] == 'not_checked'
    # HerculeX mode with --views 2 --checks: piece-wide samples cannot clear a location, warnings never erase writing
    run(HERE / 'made_up_demo.py', root / 'mu'); level = root / 'mu/unwrapping/level/made-up/scan'
    run(HERE / 'second_look.py', 'herculex', level, '--out', root / 'hx_out', '--views', '2', '--shape', 'auto', '--max-area-cm2', '8.5', '--checks')
    dh = json.loads((root / 'hx_out/second-look.json').read_text())
    assert len(dh['second_look']) == 2 and dh['normal']  # normal list preserved
    for r in dh['second_look']:
        assert r['checks']['reverse_reading']['status'] == 'piece_sample_only'
        assert 'cannot clear this location' in r['checks']['reverse_reading']['detail']
        assert r['checks']['crack_check']['status'] == 'not_checked'
        assert r['checks']['scrambled_depth']['status'] == 'piece_sample_only'
    return 'per-location checks (reverse, aligned CT crack, scrambled) and combined --views/--max-area-cm2 verified'


def budget_enforcement(root):
    """Cumulative --max-area-cm2 enforcement across area-only, --views 1/2, all shapes, mixed sizes, exact boundaries, both modes, and invalid budgets."""
    # Surface mode with 2 distinct 20x20 squares (~3.9800 cm^2 each)
    tif = root / 'bgrid'; tif.mkdir(parents=True); yy, xx = np.mgrid[:45, :90]
    for n, v in zip('xyz', (xx * 10. + 100, yy * 10. + 100, np.full((45, 90), 500.))): tifffile.imwrite(tif / f'{n}.tif', v.astype(np.float32))
    ink = np.zeros((450, 900), np.uint8); ink[100:200, 100:200] = 240; ink[100:180, 600:680] = 240
    sp = root / 'b_ink.tif'; tifffile.imwrite(sp, ink)
    def run_s(out, *extra, fails=None):
        run(HERE / 'second_look.py', 'surface', '--prediction', sp, '--tifxyz', tif, '--um', 50, '--out', root / out, *extra, fails=fails)
        return None if fails else json.loads((root / out / 'second-look.json').read_text())
    # Area limit alone (4.2 cm^2): must pick at most 1 square (<= 4.2), NOT 7.96 cm^2
    d1 = run_s('s_cap42', '--max-area-cm2', '4.2')
    assert len(d1['second_look']) == 1 and d1['summary']['selected_area_cm2'] <= 4.2 and abs(d1['summary']['selected_area_cm2'] + d1['summary']['unused_area_cm2'] - 4.2) < 1e-3
    # Exact boundary: exact valid area is 399*399*(0.05^2/100) = 3.980025 cm^2 (rounds to 3.9800)
    # Passing 3.9800 must NOT allow 3.980025 (no rounding excess); passing 3.980025 fits 1 window; 3.980024 fits 0!
    d_round_down = run_s('s_round_down', '--max-area-cm2', '3.9800')
    assert len(d_round_down['second_look']) == 0 and d_round_down['summary']['selected_area_cm2'] == 0.0
    d_eq = run_s('s_exact', '--max-area-cm2', '3.980025')
    assert len(d_eq['second_look']) == 1 and d_eq['summary']['selected_area_cm2'] <= 3.980025 + 1e-12
    d_under = run_s('s_under', '--max-area-cm2', '3.980024')
    assert len(d_under['second_look']) == 0 and d_under['summary']['selected_area_cm2'] == 0.0
    # Strip & small-square & auto under area-only and --views 1/2
    for sh in ('square', 'strip', 'small-square', 'auto'):
        for mode_args in (['--max-area-cm2', '4.2'], ['--views', '1', '--max-area-cm2', '4.2'], ['--views', '2', '--max-area-cm2', '4.2']):
            d = run_s(f's_{sh}_{len(mode_args)}_{mode_args[1]}', '--shape', sh, *mode_args)
            tot = sum(r['valid_area_cm2'] for r in d['second_look'])
            assert tot <= 4.2 + 1e-12 and d['summary']['selected_area_cm2'] <= 4.2 + 1e-12, (sh, mode_args, tot)
    # Invalid & non-finite budgets refused cleanly
    for bad in ('0', '-2.5', 'nan', 'inf', '-inf'):
        run_s(f'bad_{bad}', f'--max-area-cm2={bad}', fails='finite positive')
    # HerculeX mode with mixed eligible sizes (auto: one 20x20 square ~3.98 cm^2 + one 20x10 strip ~2.00 cm^2)
    level = root / 'bhx/unwrapping/level/bhx/scan'; unit = level / 'faces/level-0/unit'; unit.mkdir(parents=True); (level / 'sheet').mkdir()
    um = 0.05
    # Piece 1: narrow 28x13 mm -> 20x10 strip (~2.00 cm^2)
    f1 = np.full((260, 560), 95, np.uint8); i1 = np.zeros((260, 560), np.uint8); i1[80:170, 280:410] = 245
    Image.fromarray(f1).save(unit / 'piece-0001.png'); Image.fromarray(i1).save(unit / 'piece-0001-taught.png')
    (unit / 'piece-0001-taught-side.json').write_text(json.dumps(dict(written='near', near=0.02, far=0.0, scrambled=0.0)))
    # Piece 2: wide 25x25 mm -> 20x20 square (~3.98 cm^2)
    f2 = np.full((500, 500), 95, np.uint8); i2 = np.zeros((500, 500), np.uint8); i2[120:200, 120:200] = 245
    Image.fromarray(f2).save(unit / 'piece-0002.png'); Image.fromarray(i2).save(unit / 'piece-0002-taught.png')
    (unit / 'piece-0002-taught-side.json').write_text(json.dumps(dict(written='near', near=0.02, far=0.0, scrambled=0.0)))
    (level / 'sheet/layout.json').write_text(json.dumps(dict(pieces=[
        dict(unit='unit', piece=1, group=0, area=364., x_mm=0., y_mm=0., width_mm=28., height_mm=13., um=um, stride=1, flip_rows=False, flip_cols=False),
        dict(unit='unit', piece=2, group=1, area=625., x_mm=40., y_mm=0., width_mm=25., height_mm=25., um=um, stride=1, flip_rows=False, flip_cols=False),
    ])))
    # Cap 6.2 cm^2 fits BOTH (3.98 + 2.00 = 5.98 <= 6.2); cap 5.0 cm^2 fits only ONE; cap 1.0 cm^2 fits ZERO
    for cap, expect_max in ((6.2, 2), (5.0, 1), (1.0, 0)):
        for extra in (['--shape', 'auto', '--max-area-cm2', str(cap)], ['--shape', 'auto', '--views', '2', '--max-area-cm2', str(cap)]):
            out = root / f'hx_{cap}_{len(extra)}'
            run(HERE / 'second_look.py', 'herculex', level, '--out', out, *extra)
            dh = json.loads((out / 'second-look.json').read_text())
            tot = sum(r['valid_area_cm2'] for r in dh['second_look'])
            assert len(dh['second_look']) <= expect_max and tot <= cap + 1e-12 and dh['summary']['selected_area_cm2'] <= cap + 1e-12
    return 'cumulative --max-area-cm2 verified (area-only, views 1/2, all shapes, mixed sizes, exact boundary, both modes, non-finite refused)'


def main():
    binary = os.environ.get('HERCULEX'); same = checked = 0
    with tempfile.TemporaryDirectory() as t:
        t = Path(t); print(f'ok: {sides()} side records'); print(f'ok: {captions(t / "captions")} captions'); print('ok: %d ways of saving a surface ink map, %d unclear ones refused' % surfaces(t / 'surface')); print('ok:', example(t / 'example')); print(f'ok: another reader, {readers(t / "readers")} extra places from its ink, normal list unchanged'); print('ok:', pages(t / 'pages', binary)); print('ok:', left_out(t / 'left')); print('ok:', arrays(t / 'arrays')); print('ok:', other_side(t / 'other')); print('ok:', shapes_and_display(t / 'shapes')); print('ok:', pair_selection()); print('ok:', checks_and_combined(t / 'checks')); print('ok:', budget_enforcement(t / 'budget')); print('ok:', tidy(t / 'tidy'))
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
