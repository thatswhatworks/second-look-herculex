"""Budget, Python API and paired-output regressions on generated inputs."""
from decimal import Decimal
from itertools import combinations
import json
import math
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import numpy as np
from PIL import Image
import tifffile

import second_look as sl
from test_second_look import scan


class Limits(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)

    def save(self, p, mask=None):
        np.save(self.root / 'front.npy', p)
        for axis in 'xyz':
            tifffile.imwrite(self.root / (axis + '.tif'), np.ones(p.shape, 'f4'))
        if mask is not None:
            tifffile.imwrite(self.root / 'mask.tif', mask)

    def cli(self, *args, um='50'):
        out = self.root / 'results'
        proc = subprocess.run([sys.executable, sl.__file__, 'surface', '--tifxyz', self.root,
                               '--prediction', self.root / 'front.npy', '--um', um,
                               '--out', out, '--replace', *args], capture_output=True, text=True)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        return json.loads((out / 'second-look.json').read_text()), proc.stdout

    def rivals(self, left, right):
        # Only the first and last starts reach the two patches.
        p = np.zeros((399, 894), 'u1')
        p[120:140, 40:60] = p[120:130, 840:860] = 240
        mask = np.ones_like(p)
        mask[100, 30:30+left] = mask[100, 830:830+right] = 0
        self.save(p, mask)

    def check_limit(self, cap, expected, *args, um='50'):
        with self.subTest(cap=cap, options=args, um=um):
            report, _ = self.cli('--max-area-cm2', str(cap), *args, um=um)
            self.assertEqual([r['strong_interior_px'] for r in report['second_look']], expected)

    def test_single(self):
        self.rivals(2, 4)
        for options in [('--views', '1'), ()]:
            for missing, below, at in [(4, [], [200]), (2, [200], [400])]:
                limit = (399**2 - missing) / 40000
                self.check_limit(math.nextafter(limit, 0), below, *options)
                self.check_limit(limit, at, *options)
                self.check_limit(math.nextafter(limit, math.inf), at, *options)

    def test_pair(self):
        self.rivals(3, 3)
        report, _ = self.cli('--views', '2')
        self.assertEqual(report['summary']['selected_area_cm2'], 7.9599)
        for options in [('--views', '2'), ()]:
            self.check_limit(math.nextafter(7.9599, 0), [400], *options)
            self.check_limit(7.9599, [400, 200], *options)
            self.check_limit(math.nextafter(7.9599, math.inf), [400, 200], *options)

    def test_decimal_boundary(self):
        self.rivals(0, 0)
        for um in ['50', '49.97']:
            area = Decimal(399**2) * (Decimal(um) / 10000)**2
            for views in (1, 2):
                for delta in (-1, 0, 1):
                    cap = area * views + Decimal(delta).scaleb(-19)
                    self.check_limit(cap, [400, 200][:views - (delta < 0)], '--views', str(views), um=um)

    def test_every_subset(self):
        # All subsets of size one or two, including candidates rounded both ways.
        costs = [159201, 159199, 159198, 159197, 159195, 159194]
        rows = [dict(coord_frame='surface', x_mm=25*i, y_mm=0, share=.01,
                     strong_interior_px=2**i, valid_area_cm2_exact=n/40000,
                     valid_area_cm2=round(n/40000, 4)) for i, n in enumerate(costs)]
        subsets = [c for k in (1, 2) for c in combinations(range(len(rows)), k)]
        for indices in subsets:
            subset = [rows[i] for i in indices]
            boundary = sum(costs[i] for i in indices) / 40000
            for cap in (math.nextafter(boundary, 0), boundary, math.nextafter(boundary, math.inf)):
                with self.subTest(indices=indices, cap=cap):
                    picked = sl.choose_views(subset, len(indices), max_area_cm2=cap)
                    self.assertEqual(len(picked) == len(indices), cap >= boundary)
                    best = max([0] + [sum(2**i for i in c) for c in subsets
                                      if sum(costs[i] for i in c) / 40000 <= cap])
                    chosen = sl.choose_views(rows, 2, max_area_cm2=cap)
                    self.assertEqual(sum(r['strong_interior_px'] for r in chosen), best)

    def test_204(self):
        a = np.full((2, 2), 204, 'u1')
        valid = np.ones_like(a, bool)
        for factor in (1, 2):
            with self.subTest(factor=factor):
                _, totals = sl.source_counts(a, 255, a, 255, valid, factor, .8)
                self.assertEqual(totals, [4]*5)
                self.assertTrue(sl.surface_pixels(a, 255, a, 255, valid, factor, .8)[0].all())

    def test_uint8_cutoffs(self):
        # Independent reference from the original float32 normalization.
        for cut in (.6, .7, .75, .8, .85, .9):
            failures = []
            for peak in range(1, 256):
                values = np.arange(peak + 1, dtype='u1')[None, :]
                expected = (values.astype('f4') / peak >= cut)
                a = values.repeat(2, 0).repeat(2, 1)
                valid = np.ones_like(a, bool)
                support, totals = sl.source_counts(a, peak, a, peak, valid, 2, cut)
                pooled = sl.surface_pixels(a, peak, a, peak, valid, 2, cut)[0]
                if (totals[2:] != [int(expected.sum())*4]*3 or
                        not np.array_equal(pooled, expected) or
                        any(not np.array_equal(x, 4*expected) for x in support[2:4])):
                    failures.append(peak)
            with self.subTest(cut=cut):
                self.assertEqual(failures, [])

    def test_preview(self):
        p = np.full((399, 399), .75, 'f4')
        self.save(p)
        rows = [dict(ink=str(self.root / 'front.npy'), scan='', picture_side=399,
                     picture_x=0, picture_y=0, um=50)]
        sl.pictures(rows, self.root, 1)
        with Image.open(self.root / 'place-01.png') as image:
            self.assertEqual(image.size, (599, 599))
            self.assertEqual(image.getpixel((200, 200)), (191,)*3)

    def test_paired(self):
        p = np.zeros((399, 399), 'u1')
        p[200, 200] = 240
        self.save(p)
        for n in (2, 0, 1, None):
            with self.subTest(reverse=n):
                q = np.zeros(p.shape, 'f4')
                if n is None:
                    q[1:] = np.nan
                else:
                    q[200, 200:200+n] = .95
                path = self.root / 'back.npy'
                np.save(path, q)
                report, said = self.cli('--other-side', path)
                row, = report['second_look']
                self.assertEqual('scored higher' in row['warning'], n == 2)
                self.assertEqual((row['share'], row['here'], row['other']),
                                 (0., 0., None if n is None else 0.))
                self.assertEqual(row.get('strong_interior_px'), 1)
                self.assertGreater(row['usable_interior_px'], 20000)
                for record in (row, report['summary']):
                    self.assertEqual(record['other_strong_px'], n)
                    self.assertEqual(record['here_strong_px'], None if n is None else 1)
                self.assertEqual('stronger overall' in said, n == 2)

    def test_layout(self):
        level = scan(self.root, 5)
        layout = json.loads((level / 'sheet/layout.json').read_text())
        piece = layout['pieces'][0]
        for pieces in ([], [dict(piece, unit=None)], [dict(piece, piece=1.5)], [dict(piece, piece=True)]):
            with self.subTest(pieces=pieces):
                with self.assertRaisesRegex(SystemExit, 'layout.json'):
                    sl.herculex(level, layout_bytes=json.dumps(dict(layout, pieces=pieces)).encode())


if __name__ == '__main__':
    unittest.main(verbosity=2)
