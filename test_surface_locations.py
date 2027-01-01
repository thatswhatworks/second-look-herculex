"""Surface location regressions on generated files. Run with python test_surface_locations.py."""
import csv
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import numpy as np
import tifffile

PROGRAM = Path(__file__).resolve().with_name('second_look.py')


def strict(text):
    def invalid(value):
        raise ValueError(value)
    return json.loads(text, parse_constant=invalid)


class Locations(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.dest = self.root / 'new'
        y, x = np.indices((141, 141), dtype='f4')
        self.xyz = np.stack((100 + 16*x, 100 + 16*y, 100 + 0*x))
        self.mask = np.full(x.shape, 255, 'u1')
        self.mask[45:90, 45:90] = 0
        self.front = np.zeros((2256, 2256), 'f4')
        self.front[320:432, 320:1056] = .85
        self.hole = np.s_[720:1440, 720:1440]

    def check_map(self, *, front=None, grid=None, mask=None, reverse=None, flags=(),
                  um=9.36, fail=None, checks=True):
        for name, values in zip('xyz', self.xyz if grid is None else grid):
            tifffile.imwrite(self.root / (name + '.tif'), values)
        path = self.root / 'mask.tif'
        if mask is None:
            path.unlink(missing_ok=True)
        else:
            tifffile.imwrite(path, mask)
        np.save(self.root / 'p.npy', self.front if front is None else front)
        cmd = [sys.executable, '-B', PROGRAM, 'surface', '--prediction', 'p.npy',
               '--tifxyz', '.', '--um', str(um), '--out', 'new', '--replace', *flags]
        if checks:
            cmd.append('--checks')
        if reverse is not None:
            np.save(self.root / 'q.npy', reverse)
            cmd.extend(['--other-side', 'q.npy'])
        def files(folder):
            return {p.name: p.read_bytes() for p in folder.glob('*') if p.is_file()}
        before = files(self.root)
        previous = files(self.dest)
        result = subprocess.run(cmd, cwd=self.root, capture_output=True, text=True)
        self.assertEqual(before, files(self.root))
        if fail:
            self.assertNotEqual(result.returncode, 0)
            self.assertIn(fail, result.stderr)
            self.assertNotIn('Traceback', result.stderr)
            self.assertEqual(previous, files(self.dest))
            return
        self.assertEqual(result.returncode, 0, result.stderr)
        strict((self.dest / 'run.json').read_text())
        with (self.dest / 'second-look.csv').open(newline='') as f:
            self.csv = list(csv.DictReader(f))
        self.stdout = result.stdout
        return strict((self.dest / 'second-look.json').read_text())

    def test_nonfinite_xyz(self):
        self.check_map()
        for axis, value in enumerate([np.inf, -np.inf, np.nan]):
            with self.subTest(axis=axis):
                grid = self.xyz.copy()
                grid[axis, 66, 66] = value
                self.check_map(grid=grid, fail='non-finite')

    def test_invalid_manifest_cannot_authorize_replacement(self):
        self.check_map()
        manifest = self.dest / 'run.json'
        original = manifest.read_text()
        for token in ('NaN', 'Infinity', '-Infinity', '1e999'):
            with self.subTest(token=token):
                manifest.write_text('{"bad":' + token + ',' + original[1:])
                self.check_map(fail='run.json')

    def test_hole_budget_and_directions(self):
        reverse = np.zeros_like(self.front)
        reverse[self.hole] = .9
        missing = self.front.copy()
        missing[self.hole] = np.nan
        variants = [dict(mask=self.mask), dict(grid=np.where(self.mask, self.xyz, -1)),
                    dict(front=missing)]
        for flags in ((), ('--max-area-cm2', '3.7'), ('--views', '1', '--max-area-cm2', '3.7')):
            with self.subTest(flags=flags):
                results = [self.check_map(**case, reverse=reverse, flags=flags) for case in variants]
                rows = [res['second_look'] for res in results]
                self.assertEqual([len(r) for r in rows], [1, 1, 1])
                self.assertEqual([r[0]['valid_area_cm2'] for r in rows], [3.5131]*3)
                self.assertEqual(rows[0], rows[1])
                self.assertEqual(rows[0], rows[2])
                self.assertEqual(rows[0][0]['share'], .0222)
                self.assertEqual(rows[0][0]['other'], 0)
                for res in results:
                    self.assertEqual(res['summary']['other_side'], 0)
                    self.assertEqual(res['summary']['this_side'], round(112*736/(2256**2-720**2), 4))
                self.assertIsNone(rows[0][0]['scroll_xyz'])

    def test_excluded_signal(self):
        front = np.zeros_like(self.front)
        front[800:1200, 800:1200] = .92
        for checks in (True, False):
            self.assertEqual(self.check_map(front=front, mask=self.mask, checks=checks)['second_look'], [])

    def test_missing_prediction_center(self):
        self.front[self.hole] = np.nan
        row, = self.check_map(checks=False)['second_look']
        self.assertIsNone(row['scroll_xyz'])
        self.assertIn('withheld', row['warning'])
        self.assertEqual(self.csv[0]['scroll_xyz'], '')
        self.assertIn('withheld', self.csv[0]['warning'])

    def test_center_label_and_alignment(self):
        row, = self.check_map(checks=False)['second_look']
        self.assertEqual(row['scroll_xyz'], [1156, 1156, 100])
        self.assertEqual(self.front[1064, 1064], 0)
        for text in (row['warning'], self.csv[0]['warning'], self.stdout):
            self.assertIn('window center', text)
            self.assertIn('alignment unverified', text)
            self.assertIn('no ink localization', text)
            self.assertIn('no side or scrambled check', text)

    def test_zero_policy(self):
        self.xyz[:, 66, 66] = 0
        self.assertIsNone(self.check_map()['second_look'][0]['scroll_xyz'])

    def test_zero_plane(self):
        self.xyz[2] = 0
        data = self.check_map()
        self.assertFalse(data['second_look'])
        self.assertIn('zero', data['summary']['coordinate_rule'])

    def test_unusable_center_pixel(self):
        self.front[1064, 1064] = np.nan
        self.assertIsNone(self.check_map()['second_look'][0]['scroll_xyz'])

    def test_mask_mismatch(self):
        self.check_map(mask=self.mask.repeat(2, 0).repeat(2, 1), fail='mask.tif')
        self.check_map(mask=np.stack([self.mask]*3, -1), fail='mask.tif')
        self.check_map(mask=np.where(self.mask, 1., np.nan), fail='mask.tif')

    def test_partial_pooling_blocks(self):
        # A single excluded pixel in each 2x2 block must not dilute valid values.
        grid = np.ones((3, 2200, 2200), 'f4')
        mask = np.ones((2200, 2200), 'u1')
        mask[::2, ::2] = 0
        p = np.zeros(mask.shape, 'f4')
        p[320:420, 320:1040] = .85
        p[mask == 0] = 0
        opts = dict(um=9.36/2, flags=('--shape', 'small-square'))
        masked = self.check_map(front=p, grid=grid, mask=mask, **opts)
        p[mask == 0] = np.nan
        missing = self.check_map(front=p, grid=grid, **opts)
        self.assertTrue(missing['second_look'])
        self.assertEqual(masked['second_look'], missing['second_look'])
        self.assertIsNone(masked['second_look'][0]['scroll_xyz'])


if __name__ == '__main__':
    unittest.main(verbosity=2)
