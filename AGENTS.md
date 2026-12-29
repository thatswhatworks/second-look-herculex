# Second Look: instructions for AI coding agents

## What this is

Second Look is a command-line tool in Python, CPU only, for unwrapped Herculaneum papyrus. It suggests additional places worth inspecting, from ink pictures that are already saved. It runs no ink reader and does not change, clean or repair any HerculeX output.

- **Use it** when someone has a finished HerculeX scan and wants more places to read than its own list offers, or has one flat ink prediction on a `tifxyz` surface.
- **Do not use it** to unwrap a scroll, to run ink detection, or to judge what a mark says. It cannot help on pieces under 10 mm on either side, and by default needs about 20 mm.

## Do this

1. Ask which input the user has: a HerculeX scan folder, or an ink map with its `tifxyz` folder and the microns per pixel.
2. Make a virtual environment and run `pip install -r requirements.txt`.
3. Run the matching command below with `--pictures 5` and a new `--out` folder.
4. If it stops, find the message in the table below and apply the fix.
5. Reply with the results folder and the one-line summary.

## The one-line summary to report

`Second Look 0.1.1 | mode | ink reader | normal list N places, second look N more`

Copy only those two counts from the first line the run printed. The rest of that line can include the size of the surface, so leave it out. Do not add anything from the result files.

## Rules

- Never call a suggested place or box confirmed text or a confirmed letter. A place is only a suggestion to look.
- Never post pictures, positions or words from unread text.
- Do not open the result pictures or spreadsheet unless the user asks you to: that sends unread material to your provider.
- Never change HerculeX's own list. The normal list is rebuilt first and left untouched.
- Never edit or write into the input scan or surface folder. Write only to `--out`.

## Prompt people paste

The same text is at the top of README.md.

```text
Run Second Look (https://github.com/thatswhatworks/second-look-herculex) on my own data.
My data is EITHER a finished HerculeX scan folder (.../unwrapping/level/SCROLL/SCAN)
OR an ink map (TIFF or .npy), its tifxyz surface folder and the microns per ink-map pixel.
Mine is: <PASTE FOLDER OR FILES HERE>

Clone the repository, read its AGENTS.md, make a virtual environment, install
requirements.txt, and run the matching command with --pictures 5 and a new --out folder.

Do not change my input folders. Do not upload or post anything. Do not open the result
pictures or spreadsheet, and never put positions, coordinates, letters or words from my
data in your reply. A suggested place is only a place to look, never confirmed text.

Reply with the results folder and one line I can share: mode, ink reader, and only the two
counts the run printed first (normal list N places, second look N more), or the error
message with folder names removed.
```

## Exact commands

Install requirements first: `pip install -r requirements.txt` (Python 3.10 or newer; tested on a Mac with 3.11, 3.12 and 3.14).

- **HerculeX mode (default `reader-v3`):**
  `python second_look.py herculex LEVEL_FOLDER --out OUT_DIR --pictures 5`
- **HerculeX mode (another saved reader: `reader-pu-bhand` or `studio`):**
  `python second_look.py herculex LEVEL_FOLDER --reader studio --out OUT_DIR --pictures 5`
- **Surface mode (TIFF or `.npy` ink map on a `tifxyz` surface):**
  `python second_look.py surface --prediction MAP.tif --tifxyz SURFACE_DIR --um MICRONS --out OUT_DIR --pictures 5`
- **Surface mode with opposite-side map:**
  `python second_look.py surface --prediction MAP.tif --other-side REVERSE.tif --tifxyz SURFACE_DIR --um MICRONS --out OUT_DIR --pictures 5`
- **Surface mode on an ink-sdk run folder that holds both maps:**
  `python second_look.py surface --prediction RUN/probability.npy --other-side RUN/probability_reverse.npy --tifxyz SURFACE_DIR --um MICRONS --out OUT_DIR --pictures 5`
  First read `RUN/INK_SDK_RECEIPT.json`. `MICRONS` is `maps.forward.pixel_um` (two equal numbers), not the input or render size. Stop and tell the user if `maps.forward` and `maps.reverse` differ in `pixel_um`, `shape_yx` or `origin_px`, or if `input.roi` is set, or `origin_px` is not `[0, 0]`: the map may cover only part of the surface. Also read `segment.render`, or the render's own `RENDER_RECEIPT.json` if that is empty. Stop if `canvas_rect` is missing or leaves out part of the surface's full grid, or if `traspuesta`, `filas_invertidas` or `columnas_invertidas` is true: the coordinates could be wrong without a warning. If only one map was saved, pass it alone. If `primary` is `reverse`, swap the two maps. If the run prints that the other side is stronger overall, tell the user and offer a second run with the maps swapped. Strength does not show which face was written on, so do not say which side holds the writing.
- **Before-and-after picture (HerculeX mode only):**
  `python before_after.py LEVEL_FOLDER OUT_DIR/second-look.json OUT.png` (add `--place N` or `--narrow`)
- **HerculeX viewer page (HerculeX mode only):**
  `python viewer_page.py LEVEL_FOLDER OUT_DIR/second-look.json OUTPUTS/website/sheets/NAME`
  Keep `run.json` and `second-look.json` from the same run together. For v0.1.0 results, run Second Look again into a fresh folder with the same options. Check the scan and sheet page if the layout differs. See [viewer checks](PROVENANCE.md).

Use a fresh output directory. Use `--replace` only for an unchanged run recorded in `run.json`. Never share that file by default. The version in the results JSON describes its schema.

Keep the original square and share ranking unless the user asks for an experiment. The optional budget and shape controls are described in README.md. Treat missing checks as unavailable. Confirm image alignment independently.

## Accepted files and finding `--um`

- **HerculeX mode:** Give the scan folder `.../unwrapping/level/SCROLL/SCAN` holding `sheet/layout.json` and `faces/level-0/UNIT/piece-NNNN.png` plus `piece-NNNN-taught.png` (and optional `piece-NNNN-taught-side.json`). Other readers live in `faces/level-0-READER/`. Pixel size is read from `sheet/layout.json`.
- **Surface mode:** `--prediction` and `--other-side` must each be one flat 2D TIFF or `.npy` array, rows by columns, in `uint8` (0 to 255), `uint16` (0 to 65535) or float (0 to 1; `NaN` is allowed only in `.npy` for off-papyrus pixels). With `ink-sdk`, pass `probability.npy`, not `preview.tif`, and `probability_reverse.npy` as `--other-side` when it exists. `--tifxyz` must hold flat same-shape `x.tif`, `y.tif` and `z.tif` (missing points `<= 0`).
- **Finding `--um` (microns per prediction pixel):** Read the scan volume's voxel size and any downsampling factor from `meta.json`, the volume name, or `1000 / px_per_mm` if a render frame is given. Confirm that the `width_mm` and `height_mm` printed by the run match the physical surface.

## Fixes for stop messages in `second_look.py`

| Stop message | Fix |
|---|---|
| `pixel size ... mm is too large for this method` | Pass microns (not mm) to `--um`, or check `um` in `sheet/layout.json`; 0.15 mm must be at least 1 pixel. |
| `... is a picture for looking at. Give probability.npy from the same folder instead` | Pass `probability.npy` from the same folder instead of `preview.tif`. |
| `cannot read ... as a .npy file` or `... as a TIFF` | Check the path exists and holds a valid TIFF or plain `.npy` array (not `.npz` or text). |
| `... has shape .... Give one flat ink map, rows by columns` | Save a single 2D array with no extra layers or colour channels. |
| `... holds no values at all, only NaN` | Replace the `.npy` file; it has no finite ink values. |
| `... holds infinity. Use 0 to 1, with NaN only off the papyrus` | Replace infinity values in the `.npy` array with finite values in 0 to 1 (or `NaN` off papyrus). |
| `... holds NaN or infinity. Save those pixels as 0` | Replace `NaN` and infinity in the TIFF with `0`. |
| `... holds ... to .... A decimal ink map must run from 0 to 1` | Rescale float values into 0 to 1 (do not store 0 to 255 as float). |
| `... is .... Use uint8 (0 to 255), uint16 (0 to 65535) or float (0 to 1)` | Convert signed or 32-bit integer maps to `uint8`, `uint16` or float in 0 to 1. |
| `... is ... but never goes above ..., so its scale is unclear` | Save full range (`0..255` for `uint8`, `0..65535` for `uint16`), not a 0/1 mask or 8-bit values in `uint16`. |
| `no sheet/layout.json in ...` | Pass the scan folder (`.../unwrapping/level/SCROLL/SCAN`) that holds `sheet/layout.json`. |
| `no saved results for reader "..."` | Pick one of the reader names listed in the message, or check `faces/level-0*`. |
| `No Reader v3 ... ink pictures found in this scan, so nothing was checked` | Run HerculeX's ink reader first so `piece-*-taught.png` and `piece-*.png` exist. |
| `the folder for ... holds no ink pictures` | Run that ink reader in HerculeX first, or omit `--reader` to use `reader-v3`. |
| `... and ... are different sizes` | Re-run or re-save the half-written piece in HerculeX so `-taught.png` and `.png` match. |
| `... looks like a binary mask` | Pass the reader's confidence map from before any threshold. |
| `This folder already holds Second Look results` | Choose a new `--out` folder, or add `--replace` if the user agrees to replace that run. |
| `The results or other files here have no run.json` or `Unrecognized or changed results` | Choose a new `--out` folder. Do not delete the user's files. |
| `This scan has HerculeX's plain ink pictures only` | Nothing to do. There is no Reader v3 sample filter to revisit. |
| `alignment conflict: ...` | The two pictures record a different orientation or size. Check they show the same surface the same way up. |
| `CT crop ... must have the same 2D shape` | Pass one flat CT picture on the exact pixel grid of `--prediction`. |
| `--max-area-cm2 must be a finite positive number` | Pass a number above 0. |
| `--um must be the size of one prediction pixel in microns` | Pass a positive number to `--um`. |
| `other-side map ... and prediction ... must have the same shape` | Pass an `--other-side` map on the exact same pixel grid as `--prediction`. |
| `cannot read x.tif, y.tif and z.tif in ...` | Point `--tifxyz` to a folder containing readable `x.tif`, `y.tif` and `z.tif`. |
| `x, y and z must be flat and the same shape` | Regenerate or fix `x.tif`, `y.tif` and `z.tif` so all three are 2D and equal in shape. |
| `prediction ... and tifxyz ... have different shapes; not stretched to fit` | Match `--prediction` and `--tifxyz` from the same surface and orientation (same aspect ratio within 1%). |
| `--pictures must be 0 or more` | Pass `0` or a positive integer to `--pictures`. |
| `... is a file. Give a folder for the results` | Point `--out` to a folder path, not an existing file. |
| `cannot make the folder ...` | Check parent directory path and write permissions for `--out`. |

## Tests

```sh
python test_second_look.py
python test_inputs.py
HERCULEX=/path/to/herculex python test_second_look.py
```
