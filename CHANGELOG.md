# Second Look for HerculeX

## v0.2.0 | Surface mode counts usable papyrus

**Surface results change in this version.** Run surface mode again into a fresh output folder before comparing with earlier results. Results made with v0.1.1 or v0.1.0 are not altered, and both releases stay available. To reproduce v0.1.1 results exactly, use the [v0.1.1 release](https://github.com/thatswhatworks/second-look-herculex/releases/tag/v0.1.1).

- Surface scores and areas now count only usable papyrus. Missing predictions, missing surface points and an optional `mask.tif` are excluded. If your surface folder already holds a `mask.tif`, it is now used. Places, order and shares on a plain surface can differ from v0.1.1.
- `scroll_xyz` in surface mode is now the approximate center of the window. It is marked `unverified`, or withheld (blank in CSV, `null` in JSON) when the center has no usable position. Coordinates can differ from v0.1.1 for the same place.
- Surface result files use format version 3, with coverage, status and count fields and a `surface_v3_status` CSV column. HerculeX result files stay at format version 2.
- Area limits count the usable papyrus in each window exactly. In both modes, a run with a limit very close to a window's area can choose differently from v0.1.1. Python calls to the selectors now give the same answers with or without enhanced output, including for overlapping pieces.
- Piece numbers are checked against the digits written in the layout before a file is chosen. Earlier versions could round a fractional or very long number to another piece.
- Conflicting TIFF orientation tags between the maps, the surface files and the mask stop the run.

**Inputs that earlier versions accepted and this version refuses**

- A layout whose `pieces` entry is empty, or a piece with a blank unit name.
- A piece number that is a Boolean or a fraction, including fractions that round to a whole number.
- `NaN`, `Infinity` or an overflowing number anywhere in a layout, in a run record used to replace earlier results, or in a side score that reaches the output (including one written as text).
- Surface coordinates that are non-finite, Boolean or complex.
- A `mask.tif` in the surface folder that cannot be read, has several pages, has the wrong size, or holds non-finite or complex values. Earlier versions ignored this file.
- Decimal `.npy` predictions slightly outside 0 to 1 that earlier versions rounded into range.
- TIFF orientation tags that conflict between the prediction, the x, y and z files, or `mask.tif`.
- From Python, `True` as an area limit. Earlier versions read it as 1.

**Known limits**

- A pixel size (`um`) in a layout written with more digits than a floating-point number holds, such as `0.050000000000000001`, is read as the nearest value. A window can pass an area limit that the written number would exceed by a tiny amount.
- A `mask.tif` finer than the grid, or with several pages or channels, is refused, although the scroll team's format allows some of these. Supply a single mask the size of the grid, or move the file aside to run without it. Any value above zero counts as usable. The team's format note says 255.
- A side record file that contains only `null` stops the run with an unclear error.
- A side record file that starts with a UTF-8 byte order mark stops the run with a JSON error.

## v0.1.1 | Keep warnings with the selected place

- Show the reason and warning for the selected place as the reader moves through the HerculeX viewer.
- Check the scan, layout, result file and available placement records before opening a full list or a saved shortlist. Older results may need a fresh run.
- Stop an export if its layout changes during processing. Finish writing a companion page before replacing an earlier one.
- Keep the original suggestion order and scoring rules.

## v0.1.0 | First release

Second Look suggests places to read on pieces left out of a finished HerculeX scan. It keeps the normal suggestions first and can use the saved results without a new ink run.

- Inspect each extra place with an upright close-up, coordinates, the reason the piece was skipped and any warnings.
- Use saved Reader v3, Reader-PU or Studio pictures, or supply a TIFF or NumPy ink map on a tifxyz surface.
- Compare registered opposite-direction maps on shared valid pixels. Missing measurements stay distinct from measured zeroes.
- Try optional window shapes, view and area limits, and diagnostic checks. The default search uses square windows.
- Export CSV, JSON and pictures, with a separate run record and safeguards against overwriting earlier results.
- Reproduce the selected PHerc. 846B example, try a generated scan or open places in the HerculeX viewer.
