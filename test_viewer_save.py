"""A partial write must preserve the previous viewer, even on the first export."""
import contextlib
import io
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import viewer_page

HERE = Path(__file__).resolve().parent


class ViewerSaveTests(unittest.TestCase):
    def test_interrupted_save_and_retry(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            level = root / "unwrapping/level/made-up/scan"
            result = root / "results"
            for args in ([HERE / "made_up_demo.py", root],
                         [HERE / "second_look.py", "herculex", level, "--out", result, "--pictures", "0"]):
                subprocess.run([sys.executable, "-B", *args], check=True, stdout=subprocess.DEVNULL)
            template = root / "website/sheets/demo"
            template.mkdir(parents=True)
            meta = dict(title="practice", scan="level/made-up/scan", layers=[dict(path="sheet")], boxes=[])
            html = '<script>const M = ' + json.dumps(meta) + ',\n            TOP = 32,\n            END = 0;</script>'
            (template / "index.html").write_text(html, encoding="utf-8")
            output = template.with_name("demo-second-look")
            argv = ["viewer_page.py", str(level), str(result / "second-look.json"), str(template)]
            write = Path.write_text

            def interrupt(path, text, *args, **kwargs):
                if path.name == "index.html":
                    write(path, text[:100], *args, **kwargs)
                    raise OSError("simulated interruption")
                return write(path, text, *args, **kwargs)

            def contents():
                return {f.relative_to(root): f.read_bytes() for f in root.rglob("*") if f.is_file()}

            with patch.object(sys, "argv", argv), contextlib.redirect_stdout(io.StringIO()):
                for attempt in ("initial", "replacement"):
                    with self.subTest(attempt=attempt):
                        before = contents()
                        with patch.object(Path, "write_text", interrupt):
                            with self.assertRaisesRegex(SystemExit, "simulated interruption"):
                                viewer_page.main()
                        self.assertEqual(before, contents())
                        self.assertFalse(list(template.parent.glob(".second-look-*")))
                        self.assertEqual(output.exists(), attempt == "replacement")
                        viewer_page.main()
                        self.assertIn("second-look-legend", (output / "index.html").read_text(encoding="utf-8"))
                        self.assertEqual(html, (template / "index.html").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
