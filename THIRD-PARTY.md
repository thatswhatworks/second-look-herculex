# Third-party work

Second Look for HerculeX is by Matthew Gonzalez. It is an independent companion to HerculeX, not an official HerculeX release. The MIT License in `LICENSE` covers the original code and documents only. It does not cover the material below.

## Project artwork
The banner and preview artwork (`.github/banner.png`, `.github/social-preview.jpg` and `site/assets/second-look.jpg`) is Copyright (c) 2026 Matthew Gonzalez, all rights reserved. The MIT License does not cover it.

## HerculeX, code
Parts of `second_look.py` and `evidence/skipped_pieces.py` are ported from HerculeX, https://github.com/adambetka2/HerculeX. The example pieces were traced and flattened with it.

> Betka, Adam. HerculeX: virtual unwrapping of Herculaneum scrolls from X-ray CT. 2026.

MIT License

Copyright (c) 2026 Adam Betka

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.

## Reader v3, ink reader
The `-taught.png` files in `example/` were made with Reader v3 by Domenico Russo, https://huggingface.co/domenicor046/reader-v3. Its own page gives the MIT License. The model itself is not included.

## Vesuvius Challenge, scroll data
`example/PHerc0846B` and every picture in `pictures/` and `docs/` are made from volume 20250804142305 (scan 20250719185515) of PHerc. 846B in the Vesuvius Challenge open data. The official data page gives CC BY-NC 4.0 for that data unless otherwise noted, https://creativecommons.org/licenses/by-nc/4.0/. These files stay under that licence, not the code licence. The Vesuvius Challenge team agreed by email on December 27, 2026 that they, the code and the measurements in `evidence/` can be made public. The two pictures in `docs/` were made afterwards from the packaged example's own images of piece 4504. Changes made: traced, flattened, read for ink, turned upright, cropped, resized, outlined.

> Giorgio Angelotti, Stephen Parsons, Sean Johnson, Elian Rafael Dal Prà, Johannes Rudolph, Paul Tafforeau, Alessandro Mirone, Paul Henderson, Hendrik Schilling, Forrest McDonald, David Josey, Youssef Nader, C. Seth Parker, W. Brent Seales. Vesuvius Challenge - CT Scans of Herculaneum Papyri. Vesuvius Challenge.

## Used for measurement, not included
- The predictions, surfaces and version 2 ink labels for one surface of PHerc. 9B in the public Vesuvius Challenge dataset. `evidence/files.csv` names each file. No label or picture of them is here. The numbers in `evidence/` are measurements by Matthew Gonzalez. The public files keep their own terms. The public ink labels point to the Vesuvius Challenge data licence, https://dl.ash2txt.org/LICENSE.txt, which is stricter than CC BY-NC 4.0.
- The papyrologists' letter-group marks published for PHerc. 846B. I found no stated reuse terms for them, so neither the marks nor any picture of them is here.

## Related tools, not included
The README describes each one. No code from them is here.
- **Letter Hunter** by Treyvon Pattillo, https://github.com/davidgoldberg6060-oss/vesuvius-ink-toolkit. I read its description and have not run it.
- **Sift** by comoke, https://github.com/comoke/HerculeX (release `sift-2026-12`). Compared on the 11 example pieces.
- **Ink Prospector** by neg-0, https://github.com/neg-0/vesuvius-research/tree/main/ink-prospector. I read its description and have not run it.
- **scrollread** by phantom755, https://github.com/phantom755/scrollread.

## Python packages, not included
NumPy, Pillow, tifffile and imagecodecs are installed separately from `requirements.txt`, each under its own licence.
