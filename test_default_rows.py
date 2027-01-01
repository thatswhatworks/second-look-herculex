"""Exercise real readers and selectors without requiring enhanced output."""
from argparse import Namespace
import json
from pathlib import Path
import tempfile
import unittest

import numpy as np
from PIL import Image
import tifffile

import second_look as sl


class DefaultRows(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.unit = self.root / 'faces/level-0/test'
        self.unit.mkdir(parents=True)
        self.layout = self.root / 'sheet/layout.json'
        self.layout.parent.mkdir()

    def maps(self, width, um, missing=0, listed=False):
        ink = np.zeros((399, width), 'u1')
        if width == 600:
            ink[150:170, 250:270] = 240
        else:
            ink[150:170, 40:60] = 240
            if width == 894:
                ink[150:160, 840:860] = 240
        valid = np.ones_like(ink)
        valid[80, 60:60+missing] = 0
        for axis in 'xyz':
            tifffile.imwrite(self.root / (axis + '.tif'), np.ones_like(ink, 'f4'))
        tifffile.imwrite(self.root / 'mask.tif', valid)
        path = self.root / 'p.npy'
        np.save(path, ink)
        self.args = Namespace(prediction=path, tifxyz=self.root, um=um, other_side=None)
        Image.fromarray(ink).save(self.unit / 'piece-0001-taught.png')
        Image.fromarray(valid * 255).save(self.unit / 'piece-0001.png')
        if listed:
            side = dict(written='near', near=.5, far=.01, scrambled=0)
            (self.unit / 'piece-0001-taught-side.json').write_text(json.dumps(side))
        piece = dict(piece=1, unit='test', um=um/1000, stride=1, x_mm=1, y_mm=1,
                     width_mm=width*um/1000, height_mm=399*um/1000, area=400)
        self.layout.write_text(json.dumps(dict(pieces=[piece])))

    def compare(self, source, width, um, views, cap, expected, missing=0, listed=False):
        self.maps(width, um, missing, listed)
        reader, arg = (sl.surface, self.args) if source == 'surface' else (sl.herculex, self.root)
        plain, _ = reader(arg)
        enhanced, _ = reader(arg, enhanced=True)
        self.assertTrue(plain)
        self.assertEqual(len(plain), len(enhanced))
        self.assertTrue(all(r['normal'] == listed for r in plain))
        for select, count in [(sl.choose_views, views), (sl.choose_rect, 3 if width == 600 else views)]:
            def positions(rows):
                result = (select(rows, views, max_area_cm2=cap) if select is sl.choose_views
                          else select(rows, most=count, max_area_cm2=cap))
                return [(r['picture_x'], r['picture_y']) for r in result]
            with self.subTest(reader=source, selector=select.__name__, width=width, um=um,
                              cap=cap, listed=listed):
                reference = positions(enhanced)
                self.assertEqual(len(reference), expected)
                self.assertEqual(positions(plain), reference)
        with self.subTest(reader=source, width=width, um=um, support=True):
            for row, control in zip(plain, enhanced):
                count = 399**2 - (missing if row['picture_x'] == 0 else 0)
                self.assertEqual(row.get('valid_px'), count)
                self.assertEqual(float(row['pixel_um']), um)
                self.assertEqual(row.get('coord_frame'), control['coord_frame'])
                self.assertEqual(sl.view_score(row), sl.view_score(control))

    def test_surface_area(self):
        self.area('surface')

    def test_herculex_area(self):
        self.area('herculex')

    def area(self, reader):
        for um, single, pair, available in [(51, 4, 8, 0), (50, 3.980025, 7.960050, 1)]:
            self.compare(reader, 399, um, 1, single, available)
            self.compare(reader, 894, um, 2, pair, 1 + available)
        self.compare(reader, 399, 50, 1, 3.979975, 1, missing=2)
        self.compare(reader, 399, 50, 1, 3.979974, 0, missing=2)

    def test_listed_herculex(self):
        self.compare('herculex', 399, 51, 1, 4, 0, listed=True)

    def test_surface_overlap(self):
        self.overlap('surface')

    def test_herculex_overlap(self):
        self.overlap('herculex')

    def overlap(self, reader):
        for cap in (8.5, 40):
            self.compare(reader, 600, 50, 2, cap, 1)

    def test_sheet_overlap(self):
        self.maps(399, 50)
        for suffix in ('.png', '-taught.png'):
            src = self.unit / ('piece-0001' + suffix)
            (self.unit / ('piece-0002' + suffix)).write_bytes(src.read_bytes())
        piece = json.loads(self.layout.read_text())['pieces'][0]
        for dx, expected in [(4.95, 1), (25, 2)]:
            other = dict(piece, piece=2, x_mm=piece['x_mm']+dx)
            self.layout.write_text(json.dumps(dict(pieces=[piece, other])))
            plain, _ = sl.herculex(self.root)
            enhanced, _ = sl.herculex(self.root, enhanced=True)
            for selector in (sl.choose_views, sl.choose_rect):
                with self.subTest(dx=dx, selector=selector.__name__):
                    def pick(rows):
                        selected = (selector(rows, 2, max_area_cm2=8.5) if selector is sl.choose_views
                                    else selector(rows, most=3, max_area_cm2=40))
                        return [r['piece'] for r in selected]
                    self.assertEqual(len(pick(enhanced)), expected)
                    self.assertEqual(pick(plain), pick(enhanced))

    def test_piece_numbers(self):
        self.maps(399, 50)
        template = self.layout.read_text()
        for target in (0, 9007199254740992, 9007199254740993):
            for suffix in ('.png', '-taught.png'):
                src = self.unit / ('piece-0001' + suffix)
                (self.unit / (f'piece-{target:04d}' + suffix)).write_bytes(src.read_bytes())
        for token, expected in [('1.0000000000000001', None), ('1e-400', None), ('-1e-400', None),
                                ('1.0', 1), ('10e-1', 1), ('"0001"', 1),
                                ('9007199254740993.0', 9007199254740993)]:
            with self.subTest(token=token):
                self.layout.write_text(template.replace('"piece": 1', '"piece": ' + token))
                if expected is None:
                    with self.assertRaisesRegex(SystemExit, 'layout.json'):
                        sl.herculex(self.root)
                else:
                    rows, _ = sl.herculex(self.root)
                    self.assertEqual([r['piece'] for r in rows], [expected])


if __name__ == '__main__':
    unittest.main(verbosity=2)
