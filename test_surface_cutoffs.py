"""Independent surface cutoff and compatibility regressions. Run as a script."""
import csv
from decimal import Decimal
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import warnings

import numpy as np
import tifffile

import second_look as sl
from test_second_look import scan
from viewer_page import _load_layout


class Cutoffs(unittest.TestCase):
    def test_exterior_and_quarter(self):
        # Directly paint a quarter of a known interior. For a gap, enumerate
        # the excluded pixel centers by distance, without the program's rim.
        for h, w in [(67, 67), (67, 133), (133, 133)]:
            for gap in (False, True):
                step = 6
                y, x = 16, 16
                size = ((h + 32)*step, (w + 32)*step)
                crop = np.s_[y*step:(y+h)*step, x*step:(x+w)*step]
                valid = np.ones(size, bool)
                inside = np.ones((h, w), bool)
                if gap:
                    cy, cx = h//2, w//2
                    valid[crop][cy*step:(cy+1)*step, cx*step:(cx+1)*step] = False
                    yy, xx = np.indices((h, w))
                    inside = np.hypot(yy-cy, xx-cx) > 1/.15
                source = inside.repeat(step, 0).repeat(step, 1)
                iy, ix = np.nonzero(source)
                # Exclude one usable *interior* pixel in four different cells.
                # This distinguishes actual support from nominal capacity.
                for missing in (0, 4):
                    valid[crop][-1, :4*step:step] = not missing
                    area = np.count_nonzero(valid[crop] & source)
                    for delta in (-1, 0, 1):
                        target = round(area * .25) + delta
                        ink = np.zeros(size, bool)
                        ink[crop][iy[:target], ix[:target]] = True
                        expected = Decimal(int(np.count_nonzero(ink[crop] & valid[crop]))) / int(area)
                        with self.subTest(shape=(h, w), gap=gap, missing=missing, delta=delta):
                            # Vary an outside strong pixel in the prefix to the left.
                            ink[:, :x*step] = True
                            for pos in [(50, 0), (150, 1), (400, 0), (-1, -1)]:
                                held = valid.copy()
                                held[pos] = False
                                heavy = []
                                rows, _ = sl.windows(ink & held, held, .025, heavy,
                                    side_h=h, side_w=w, jump_y=16, jump_x=16, with_metrics=True,
                                    support=(held, None, None, None, 1))
                                found = [r for r in rows if r[1:3] == (y, x)]
                                rejected = [r for r in heavy if r[1:] == (y, x)]
                                self.assertEqual((len(found), len(rejected)),
                                                 (0, 1) if delta == 1 else (1, 0))
                                self.assertEqual((found or rejected)[0][0], float(expected))
                                if found:
                                    self.assertEqual(found[0][-1]['strong_interior_px'], target)

    def test_equal_windows(self):
        # Two overlapping candidates, neither contains column zero. The same
        # physical patch lies in both. No tolerance for a spurious tie break.
        for h, w, jump in [(67, 67, 16), (67, 133, 33), (133, 133, 33)]:
            for gap in (False, True):
                with self.subTest(shape=(h, w), gap=gap):
                    a = np.zeros((h*7, (w+2*jump)*7), bool)
                    a[70:200, 2*jump*7:2*jump*7+49] = True
                    # Equal marks on opposite flanks. Only the outside prefix varies.
                    a[60:69, jump*7:jump*7+11] = True
                    a[60:69, (w+jump)*7:(w+jump)*7+11] = True
                    a[:, :jump*7] = np.random.default_rng(22).random((h*7, jump*7)) < .12
                    a[[70, 71, 100, 250], 0] = True
                    for y in (70, 71, 100, 250):
                        held = np.ones_like(a)
                        held[y, 0] = False
                        if gap:
                            held[350:357, 2*jump*7+70:2*jump*7+77] = False
                        rows, _ = sl.windows(a & held, held, .15/7, side_h=h, side_w=w,
                                             support=(held, None, None, None, 1))
                        pair = [(x, score) for score, _, x in rows if x]
                        self.assertEqual([x for x, _ in pair], [jump, 2*jump])
                        self.assertGreater(pair[0][1], 0)
                        self.assertEqual(pair[0][1], pair[1][1])

    def test_float_block_boundary(self):
        # The average of two adjacent stored probabilities is below 145/204,
        # even though binary64 summation can round it up to the high endpoint.
        hi = 0.7107843137254902
        lo = np.nextafter(hi, 0.)
        for values in [[hi]*4, [lo]*4, [hi, lo, hi, lo], [hi, hi, hi, lo]]:
            exact = sum(map(Decimal.from_float, values)) / len(values)
            a = np.array(values).reshape(2, 2)
            strong, *_ = sl.surface_pixels(a, 1., None, None, np.ones_like(a, bool),
                                            2, 145/204)
            self.assertEqual(bool(strong[0, 0]), exact >= Decimal(145) / 204)

    def test_imported_view_selection(self):
        # Rounded physical areas can also tie. Put the larger count on
        # the right so a coordinate tie-break would give the wrong winner.
        rows = [dict(coord_frame='surface', x_mm=x, y_mm=0, strong_interior_px=n,
                     share=.0001, strong_interior_mm2=.005, um=4.68)
                for x, n in [(0, 227), (30, 228)]]
        best, = sl.choose_views(rows, 1)
        self.assertEqual(best['strong_interior_px'], 228)

    def test_sparse_pair(self):
        # Middle blocks the outer pair. The three compatible pairs have
        # totals 452, 450 and 448. Zero support must stay out.
        rows = [dict(coord_frame='surface', x_mm=x, y_mm=0, strong_interior_px=n,
                     share=share, strong_interior_mm2=.005)
                for x, n, share in [(0, 228, .00004998), (15, 226, .000051),
                                    (30, 224, .000051), (45, 222, .000051), (80, 0, 0)]]
        best = sl.choose_views(rows, 2, score_fn=lambda r: r['strong_interior_px'])
        self.assertEqual([r['x_mm'] for r in best], [0, 30])


class Files(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.out = self.root / 'out'

    def cli(self, *args):
        return subprocess.run([sys.executable, '-B', sl.__file__, *args,
                               '--out', self.out, '--replace'], cwd=self.root,
                              text=True, capture_output=True)

    def run_map(self, p, grid, *args, um=50, tif=False, mask=None):
        for axis in 'xyz':
            tifffile.imwrite(self.root / (axis + '.tif'), grid)
        if mask is not None:
            tifffile.imwrite(self.root / 'mask.tif', mask)
        else:
            (self.root / 'mask.tif').unlink(missing_ok=True)
        path = self.root / ('p.tif' if tif else 'p.npy')
        (tifffile.imwrite if tif else np.save)(path, p)
        run = self.cli('surface', '--prediction', path, '--tifxyz', '.', '--um', str(um), *args)
        self.assertEqual(run.returncode, 0, run.stderr)
        self.manifest = json.loads((self.out / 'run.json').read_text())
        with (self.out / 'second-look.csv').open(newline='') as f:
            reader = csv.DictReader(f)
            self.header = reader.fieldnames
            self.csv = list(reader)
        return json.loads((self.out / 'second-look.json').read_text())

    def test_moving_exclusion_cli(self):
        # Two adjacent sampled origins are 448 pixels apart. Hold every
        # pixel from column 448 onward fixed and move just one exclusion.
        for case in ('tie', 'quarter'):
            if case == 'tie':
                p = np.zeros((1876, 2772), 'f4')
                p[280:300, 896:2184] = .9
                p[308:364, 896:2184] = .9
                for x in (448, 2324):
                    p[420:444, x:x+168] = .9
                p[280:282, :18] = .9
                expected = (448, 101920, .029)
                options = ()
                self.assertEqual(np.count_nonzero(p[:, 896:]), 101920)
            else:
                p = np.zeros((1876, 2324), 'f4')
                p[:540, 700:] = .9
                p[540:542, 700:2142] = .9
                p[280:282, :2] = .9
                expected = (448, 879844, .25)
                options = ('--views', '1')
            self.assertEqual(np.count_nonzero(p[:, 448:2324]), expected[1])
            grid = np.ones_like(p, 'u1')
            for method in ('mask', 'nan'):
                for row in (284, 280):
                    with self.subTest(case=case, method=method, row=row):
                        mask = grid.copy()
                        front = p.copy()
                        if method == 'mask':
                            mask[row, 0] = 0
                        else:
                            front[row, 0] = np.nan
                        rows = self.run_map(front, grid, '--shape', 'small-square', *options,
                                            mask=mask if method == 'mask' else None,
                                            um=5.36)['second_look']
                        self.assertEqual([(r['picture_x'], r['strong_interior_px'], r['share'])
                                          for r in rows], [expected])

    def test_sparse_rivals(self):
        # 58 left blocks, 56 right. A one-cell gap on the right gives
        # less ink a higher share. Each patch fits just one sampled origin.
        p = np.zeros((2144, 4704), 'u1')
        p[320:322, 320:436] = 240
        p[320:322, -200:-88] = 240
        mask = np.ones_like(p)
        mask[960:992, 3520:3552] = 0
        for holes in (4, 5, 3, 8, 9):
            mask[320, 320:338:2] = 1
            mask[320, 320:320+2*holes:2] = 0
            left, right = [int(np.count_nonzero(part)) for part in np.hsplit(p * mask, 2)]
            with self.subTest(counts=(left, right)):
                self.assertEqual([left, right], [232-holes, 224])
                for views in (1, 2):
                    rows = self.run_map(p, np.ones_like(p), '--shape', 'small-square',
                                        '--views', str(views), um=4.68, mask=mask)['second_look']
                    self.assertEqual([r['strong_interior_px'] for r in rows],
                                     sorted([left, right], reverse=True)[:views])
                    if holes == 4:
                        self.assertEqual([r['share'] for r in rows], [0., .0001][:views])
                        self.assertEqual([r['strong_interior_mm2'] for r in rows], [.005, .0049][:views])
                        self.assertEqual(rows[0]['picture_x'], 0)

    def test_one_pixel(self):
        p = np.zeros((399, 399), 'u1')
        p[120, 120] = 240
        for args in [(), ('--checks',), ('--shape', 'strip'), ('--max-area-cm2', '5'),
                     ('--views', '1'), ('--views', '2')]:
            with self.subTest(args=args):
                rows = self.run_map(p, np.ones((133, 133), 'u1'), *args)['second_look']
                self.assertEqual([r['share'] for r in rows], [0.0])

    def test_csv(self):
        a = np.ones((133, 133), 'u1')
        p = np.zeros((399, 399), 'u1')
        p[100:120, 100:120] = 240
        self.run_map(p, a)
        self.assertIn('surface_v3_status', self.header)
        self.assertEqual(self.csv[0]['surface_v3_status'], 'usable')

    def test_run_marker(self):
        grid = np.ones((133, 133), 'u1')
        for mask in (None, grid):
            self.run_map(np.zeros_like(grid), grid, um=150, mask=mask)
            self.assertEqual(self.manifest.get('surface_calculation'), 'supported-counts-v3')
            self.assertEqual(self.manifest['mask'], None if mask is None else 'mask.tif')

    def test_empty(self):
        grid = np.ones((133, 133), 'u1')
        for masked, count in [(True, 0), (False, 159201)]:
            with self.subTest(masked=masked):
                result = self.run_map(np.zeros((399, 399), 'u1'), grid, mask=grid*int(not masked))
                self.assertEqual(result['second_look'], [])
                self.assertEqual(result['summary'].get('usable_source_px'), count)
                self.assertIn('surface_v3_status', self.header)
                self.assertEqual([(row['rank'], row['surface_v3_status']) for row in self.csv],
                                 [('', 'no_usable_papyrus')] if masked else [])

    def test_stored_precision(self):
        for um, width in [(50, 201), (4.68, 2144)]:
            with self.subTest(um=um):
                p = np.zeros((width, width), 'f8')
                start = (width // 4) * 2  # clear of the sheet corner at either scale
                grid = np.ones((67, 67), 'u1')
                for value, expected in [(.71078431, 0), (.71078432, 1)]:
                    p[start:start+52, start:start+52] = value
                    answers = [self.run_map(p, grid, '--shape', 'small-square', um=um,
                                            tif=t)['second_look'] for t in (True, False)]
                    self.assertEqual(answers[0], answers[1])
                    self.assertEqual(len(answers[0]), expected)

    def test_corner_fallback(self):
        # Compatibility rule: only an empty cell in this window replaces
        # the synthetic NW boundary. A hole in the next cell cannot do so.
        p = np.zeros((402, 402), 'u1')
        p[:12, :12] = 240
        for pos, expected in [(133, []), (132, [144])]:
            g = np.ones((134, 134), 'u1')
            g[pos, pos] = 0
            result = self.run_map(p, g, '--checks')
            self.assertEqual([r['strong_interior_px'] for r in result['second_look']], expected)
            self.assertEqual(result['summary'].get('corner_rule'), 'gap_free_windows_only')

    def test_layout(self):
        level = scan(self.root, 5)
        path = level / 'sheet/layout.json'
        data = json.loads(path.read_text())
        data['pieces'] = data['pieces'][:1]
        path.write_text('{"unused":1e999,' + json.dumps(data)[1:])
        self.assertIsNone(_load_layout(level)[-1])
        self.assertIn('layout.json', self.cli('herculex', level).stderr)
        for bad in (True, False):
            data['pieces'][0]['piece'] = bad
            path.write_text(json.dumps(data))
            self.assertIsNotNone(_load_layout(level)[-1])
            result = self.cli('herculex', level)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn('layout.json', result.stderr)
            self.assertNotIn('Traceback', result.stderr)

    def test_unrelated_side_metadata(self):
        level = scan(self.root, 5)
        path = next(level.glob('faces/level-0/unit/*-side.json'))
        path.write_text('{"unused":1e999,' + path.read_text()[1:])
        result = self.cli('herculex', level)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_imports(self):
        p = np.array([[0., 1.], [.5, np.nan]])
        path = self.root / 'p.npy'
        np.save(path, p)
        with warnings.catch_warnings():
            warnings.simplefilter('error')
            self.assertTrue(callable(getattr(sl, 'shown', None)))
            self.assertEqual(sl.shown(path).tolist(), [[0, 255], [128, 0]])

    def test_count_import(self):
        a = np.array([[.9, 0.], [.9, np.nan]])
        with warnings.catch_warnings():
            warnings.simplefilter('error')
            self.assertTrue(callable(getattr(sl, 'source_counts', None)))
            for other in (a, None):
                support, totals = sl.source_counts(a, 1., other, 1., np.ones_like(a, bool), 2, .75)
                self.assertEqual(totals, [3, 0, 0, 0, 0] if other is None else [3, 3, 2, 2, 2])
                self.assertEqual(support[0].tolist(), [[3]])
                self.assertEqual(support[-1], 2)


if __name__ == '__main__':
    unittest.main(verbosity=2)
