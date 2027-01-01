"""Independent CLI checks for surface area, window boundaries and file formats."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import numpy as np
from PIL import Image
import tifffile

from test_second_look import scan
from viewer_page import _load_layout

PROGRAM = Path(__file__).resolve().with_name('second_look.py')


class SurfaceSupport(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.out = self.root / 'out'

    def cli(self, *args):
        return subprocess.run([sys.executable, '-B', PROGRAM, *args, '--out', self.out, '--replace'],
                              cwd=self.root, capture_output=True, text=True)

    def surface(self, p, mask, *args, um=50):
        for axis in 'xyz':
            tifffile.imwrite(self.root / (axis + '.tif'), np.ones_like(mask))
        tifffile.imwrite(self.root / 'mask.tif', mask)
        np.save(self.root / 'p.npy', p)
        result = self.cli('surface', '--prediction', 'p.npy', '--tifxyz', '.', '--um', str(um), *args)
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads((self.out / 'second-look.json').read_text())

    def test_valid_strong_area_wins(self):
        # Each 2144-wide window can touch only one patch. Every nonzero block
        # qualifies, but the left patch loses one pixel of every four.
        p = np.zeros((2144, 4864), 'u1')
        p[320:420, 320:1040] = 240
        p[320:420, 3600:4240] = 240
        mask = np.ones_like(p)
        mask[320:420:2, 320:1040:2] = 0
        counts = [int(np.count_nonzero(part)) for part in np.hsplit(p * mask, 2)]
        self.assertEqual(counts, [54000, 64000])
        def views(n):
            return self.surface(p, mask, '--shape', 'small-square', '--views', str(n),
                                um=4.68)['second_look']
        best, = views(1)
        self.assertGreater(best['picture_x'], 1040)
        both = views(2)
        self.assertEqual(both[0], best)
        self.assertEqual([r['strong_interior_px'] for r in both], counts[::-1])
        self.assertEqual([r['strong_interior_mm2'] for r in both],
                         [round(n * .00468**2, 4) for n in counts[::-1]])
        self.assertEqual(best['share'], round(counts[1] / 2144**2, 4))

    def test_missing_pixel_in_another_stripe(self):
        # Exactly one 67-cell window. The last 80 columns lie outside it.
        p = np.zeros((5360, 5440), 'f4')
        p[800:1200, 800:1800] = np.float32(.7107843)
        mask = np.ones((67, 68), 'u1')
        def result(y):
            p[y, -1] = np.nan
            rows = self.surface(p, mask, '--shape', 'small-square', um=1.88)['second_look']
            p[y, -1] = 0
            return rows
        same, distant = result(900), result(3000)
        self.assertEqual(same, distant)
        # The stored float is just above the cutoff, before summing 25 copies.
        self.assertGreater(float(p[800, 800]), .25 + .5 * 235 / 255)
        self.assertEqual(len(same), 1)

    def test_distant_hole_cannot_enable_corner(self):
        p = np.zeros((450, 450), 'u1')
        p[:12, :12] = 240
        mask = np.ones((150, 150), 'u1')
        self.assertEqual(self.surface(p, mask)['second_look'], [])
        mask[-1, -1] = 0
        self.assertEqual(self.surface(p, mask)['second_look'], [])

    def test_hole_just_beyond_edge_cannot_erase_signal(self):
        # One 399x399 window. A rim from column 399 must not reach back into it.
        p = np.zeros((399, 402), 'u1')
        p[195:204, 390:399] = 240
        mask = np.ones((133, 134), 'u1')
        clean = self.surface(p, mask, '--checks')['second_look']
        self.assertEqual(len(clean), 1)
        mask[66, -1] = 0
        self.assertEqual(self.surface(p, mask, '--checks')['second_look'], clean)

    def test_surface_schema(self):
        p = np.zeros((399, 399), 'u1')
        p[90:120, 90:120] = 240
        mask = np.ones((133, 133), 'u1')
        usable = self.surface(p, mask)
        mask[66, 66] = 0
        missing = self.surface(p, mask)
        self.assertIsNone(missing['second_look'][0]['scroll_xyz'])
        self.assertEqual(len(usable['second_look'][0]['scroll_xyz']), 3)
        self.assertEqual([missing['version'], usable['version']], [3, 3])

    def test_layout_bom_matches_viewer(self):
        level = scan(self.root, 11)
        layout = level / 'sheet/layout.json'
        _load_layout(level)
        self.assertEqual(self.cli('herculex', level).returncode, 0)
        previous = (self.out / 'second-look.json').read_bytes()
        self.assertEqual(json.loads(previous)['version'], 2)
        layout.write_bytes(b'\xef\xbb\xbf' + layout.read_bytes())
        with self.assertRaisesRegex(SystemExit, 'layout.json'):
            _load_layout(level)
        result = self.cli('herculex', level)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('layout.json', result.stderr)
        self.assertEqual((self.out / 'second-look.json').read_bytes(), previous)

    def test_preview_marks_missing_source_pixels(self):
        p = np.zeros((399, 399), 'f4')
        p[90:120, 90:120] = .8
        p[190, 190] = np.nan
        mask = np.ones((133, 133), 'u1')
        mask[33, 33] = 0
        self.surface(p, mask, '--pictures', '1')
        with Image.open(self.out / 'place-01.png') as image:
            crop = np.asarray(image)[100:499, 100:499]
        excluded = np.isnan(p) | (mask.repeat(3, 0).repeat(3, 1) == 0)
        self.assertTrue((crop[excluded] == (255, 0, 255)).all())
        expected = np.rint(255 * p[~excluded]).astype('u1')
        self.assertTrue((crop[~excluded] == expected[:, None]).all())


if __name__ == '__main__':
    unittest.main(verbosity=2)
