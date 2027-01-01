![Second Look for HerculeX. Fresh eyes on ancient ink.](.github/banner.png)

# Scan once. Look twice.

Second Look for HerculeX helps Vesuvius Challenge researchers find more places to inspect on the Herculaneum scrolls. It uses the ink maps from your finished scan. No GPU or new ink detection run required.

Your original suggestions stay first and unchanged. Each additional entry includes coordinates, explains why the piece was set aside and lists any warnings.

**New in 0.2.0.** Surface mode now counts only usable papyrus, reports an approximate window center and writes results in file format 3. On a plain surface, suggestions and coordinates can differ from v0.1.1. HerculeX scan results keep file format 2. Some malformed inputs that earlier versions accepted are now refused. [See what changed](CHANGELOG.md). To reproduce v0.1.1 results exactly, use the [v0.1.1 release](https://github.com/thatswhatworks/second-look-herculex/releases/tag/v0.1.1).

**New in 0.1.1.** [Open your results in HerculeX](#open-the-places-in-herculexs-viewer) to see why each piece was skipped and any warning as you move between places. This works on a finished scan with a HerculeX sheet page. The interactive example below is a separate exercise.

**[Try the interactive example](https://thatswhatworks.github.io/second-look-herculex/) · [See one real result](#what-one-real-scan-showed) · [Run the example in Google Colab](https://colab.research.google.com/github/thatswhatworks/second-look-herculex/blob/main/demo.ipynb) · [Use it on your HerculeX scan](#use-it-on-your-own-herculex-scan) · [Use it on an ink-sdk run](#use-it-on-an-ink-sdk-run)**

---

## Run it with your AI agent

Paste this into a coding agent that can run commands, such as Claude Code, Cursor, Codex or Gemini CLI, and fill in the line about your data. The reply carries counts only, no positions or text. I have not tested the prompt in each of those agents.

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

**Or run the packaged example yourself**, on macOS or Linux:

```sh
git clone https://github.com/thatswhatworks/second-look-herculex && cd second-look-herculex && python3 -m venv .venv && ./.venv/bin/pip install -r requirements.txt && ./.venv/bin/python second_look.py herculex example/PHerc0846B --out try --pictures 4
```

It should report `normal list 0 places, second look 4 more`.

[![Open in Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/thatswhatworks/second-look-herculex/blob/main/demo.ipynb) Or try the example in your browser (Google sign-in needed).

---

## What one real scan showed

On 11 pieces of PHerc. 846B, chosen because they are near known writing, HerculeX's own list was empty and Second Look gave four places. Two of the four led back to published letters ([details](#pherc-846b-a-real-herculex-scan)).

[![Piece 4504, the saved ink and papyrus with the suggested place outlined](pictures/846B-piece-4504.png)](pictures/846B-piece-4504.png)

**Start with piece 4504.** The second suggestion covers more of the mapped letter area than any other allowed square on this piece. On [4383](pictures/846B-before-after.png), every allowed square touches a marked area. Both pieces were selected near known writing.

**A reason to hesitate on 4600.** The opposite face scored 88% as much in HerculeX’s samples. Check the side before trusting this suggestion. There is no reference score for this place. The quick start below saves its picture as `try/place-03.png`.

## What it works on

| What you have | Mode | What it reads |
|---|---|---|
| A finished HerculeX scan | [`herculex`](#use-it-on-your-own-herculex-scan) | The scan folder's `sheet/layout.json` and saved ink and papyrus pictures. |
| Any `tifxyz` surface with one flat ink map, with or without HerculeX | [`surface`](#use-it-on-another-ink-map) | `x.tif`, `y.tif`, `z.tif` and one prediction TIFF or `.npy`. |

In `herculex` mode, HerculeX's own list stays first and unchanged, and Second Look helps most when that list is short or empty. By default both modes need a stretch of papyrus about 20 mm across.

## Quick start

On GitHub choose **Code → Download ZIP**, unpack the archive and open a terminal in the folder containing `second_look.py`. For a particular version, download the source ZIP from its release page.

You need Python 3.10 or newer; the newest Python is not required. The code has been tested on macOS with Python 3.11, 3.12 and 3.14. `requirements.txt` installs the four packages, including Pillow 10.1 or newer.

- macOS or Linux, run `python3 -m venv .venv` then `source .venv/bin/activate`.
- Windows Command Prompt, run `py -m venv .venv` then `.venv\Scripts\activate.bat`. Windows is untested.

```sh
pip install -r requirements.txt
python second_look.py herculex example/PHerc0846B --out try --pictures 4
```

You should see:

```text
normal list 0 places, second look 4 more. {'pieces': 11, 'passed': 0, 'skipped': 4, 'too_small': 7, 'missing': 0}
7 pieces too small for the requested grid.
   1. piece 4383, share 0.060: two sample squares were quiet
   2. piece 4504, share 0.044: two sample squares were quiet
   3. piece 4600, share 0.024: two sample squares were quiet. WARNING: the other side scored 88% of this side (limit 40%), check which side the ink is on
   4. piece 4603, share 0.016: two sample squares were quiet
```

If you repeat the command, choose a fresh output directory. Use `--replace` only for unchanged files recorded by the prior `run.json`. A folder with results but no `run.json` needs a new directory.

1. Open `try/place-02.png`: the ink picture of piece 4504 on the left, the papyrus on the right, the place outlined.
2. Open `try/second-look.csv` for every place, why its piece was left out, and any warning.
3. Decide whether the place deserves your time. If it does, `x_mm` and `y_mm` give its position on the HerculeX strip. On your own scan, you can [run it on a finished folder](#use-it-on-your-own-herculex-scan) and [open the places in HerculeX's viewer](#open-the-places-in-herculexs-viewer).

**To try it without any scroll data**, draw a small invented scan and use that. Its marks are random strokes, not letters. It shows a piece that passed, a side warning, and an extra place that holds only specks: some extra places are a wasted look.

```sh
python made_up_demo.py made-up
python second_look.py herculex made-up/unwrapping/level/made-up/scan --out try-made-up --pictures 3
```

## Why HerculeX leaves pieces out

HerculeX suggests places only on pieces that pass a sample check. It looks at up to two sample squares, each up to 512 pixels wide (4.8 mm at 9.36 microns), and needs an average of at least 10 percent confident ink (0.100). The squares are chosen for holding the most papyrus, not the most ink. If the writing sits elsewhere on the piece, the whole piece offers no suggestions.

That is a reasonable way to keep noise out of the main list. Second Look is for when you want more places to read, from the pieces it set aside.

## Evidence

### PHerc. 846B: a real HerculeX scan

I ran Second Look on 11 finished pieces of PHerc. 846B (volume 20250804142305), **selected because they are near known writing**. They were traced and read with HerculeX as of December 12, 2026 (commit d1d5c6c), run in its m7 mode, with Reader v3, on an Apple M4 Max.

- **Before:** HerculeX's own list is empty. Seven pieces are under its 10 mm minimum. The other four score 0.005 to 0.081 (piece 4383 scored 0.081, piece 4504 scored 0.025), and 0.100 is needed.
- **After:** Second Look gives four places. The first two cover **74.1%** of the letter-group area I mapped on pieces 4383 and 4504.

**What 74.1% measures.** Published boxes mark five groups of letters on this scroll. I mapped them onto the two pieces and counted the area inside them, 3.25 cm². The boxes include bare papyrus between strokes, so this is not a share of ink or of letters. I matched 10,396 points inside those boxes to the traced pieces, and 9,254 of them are counted here. The other 11% fell on smaller pieces, or too few landed on one of these two pieces to count that group there, so they are not part of the 74.1%.

**What this example shows**

- **The ranking itself is not new.** The same four places are available from HerculeX’s ranking. On a temporary copy of these 11 pieces, I routed the identical ink pictures through HerculeX’s plain-ink path to bypass its sample filter. Its own program returned the same places in the same order. Second Look keeps the original list, adds the skipped places with reasons, pictures and warnings, and leaves the scan untouched. This comparison covers only this example. A longer scan can fill the original list with places from pieces that passed.
- **It does not help choose the pieces.** Pieces 4504 and 4383 are also the two largest pieces left out. Opening the largest first would have brought up the same two.
- **It helps with where to look on them.** Its two places covered 74.1% of the mapped letter-group area. Places of the same size, averaged over every allowed place on those pieces, covered 36%. The two places measure 8 cm² together, about a third of the two pieces' 23.7 cm². That compares areas; I did not test whether anyone reads faster.
- **Most of the gain is on one piece.** About two thirds of that gain comes from piece 4504, where the place covered the most of 25 possible places. On piece 4383, every one of the 24 possible places touches a marked area, and 9 of them, counting Second Look's own, cover at least as much.
- **The order was not the best one here.** Second Look's first place, on 4383, covered 34% of the mapped area. Its place on the largest piece, 4504, covered 40%. Swapping the first two suggestions would have given a better first look. This says nothing about what a person browsing the largest piece would find.
- Places 3 and 4 are on pieces where I mapped no letter areas, so they are unscored. Place 3 carries a side warning.

This shows that checking a skipped piece can lead back to known writing. It does not show how often that happens across a scroll, and I claim no new letters. The boxes were drawn on a picture made with the same ink reader, Reader v3, so they are not independent of it.

**What you can repeat.** The four places and the pictures come from the files here. You cannot repeat the 74.1% from this repository: it needs the published letter marks, which are not included because I found no stated reuse terms for them. The reported figures are in [evidence/846b-comparison.json](evidence/846b-comparison.json). To redraw the pictures after the command in [Quick start](#quick-start):

```sh
python before_after.py example/PHerc0846B try/second-look.json both.png
python before_after.py example/PHerc0846B try/second-look.json narrow.png --narrow
python before_after.py example/PHerc0846B try/second-look.json piece-4504.png --place 2
python before_after.py example/PHerc0846B try/second-look.json piece-4600.png --place 3 --narrow
```

### Compared with Sift, and related tools

Four related tools also help choose where to look.

- **[Sift](https://github.com/comoke/HerculeX/releases/tag/sift-2026-12)**, by comoke, is built on HerculeX. It runs ink readers itself (Reader v3 by default, with Argus V3, ScribblePU and others to choose), ranks 1 cm windows across all the surfaces you give it, and draws the best spots with a wider view around each. Each spot comes with checks on the other face of the sheet, shuffled depth and blank places, and it reads a known text first to show your machine is reading right. It takes HerculeX pieces, published winding sheets or other tifxyz surfaces. Its own page reports finding known prize sheets again on two scrolls, and describes a miss on a third. It needs an NVIDIA graphics card or an Apple silicon Mac, and it downloads scan data.
- **[scrollread](https://github.com/phantom755/scrollread)**, by phantom755, reads every winding of a whole unrolled scroll with two open ink detectors (Argus V3 and Rectina m6). It draws each winding and the whole scroll, lists the places that look most like writing, with a control for how far to trust the list, and exports the ink for other tools. It also takes single surfaces. It is made for a graphics card, and a whole scroll means a large download.
- **[Ink Prospector](https://github.com/neg-0/vesuvius-research/tree/main/ink-prospector)**, by neg-0, looks for ink before a scroll is unwrapped. It grows small pieces of sheet from many starting points in the scan, reads both faces with an ink model, and ranks the pieces. It can also score existing `tifxyz` surfaces, including HerculeX sheets, and has a 3D viewer and a local app. I have read its description but have not run it or compared it with Second Look.
- **[Letter Hunter](https://github.com/davidgoldberg6060-oss/vesuvius-ink-toolkit)** by Treyvon Pattillo ranks agreement between two readers’ maps of the same surface on a CPU. I reviewed its description and have not run it.

**What is different here.** Second Look searches the saved ink maps of the pieces HerculeX's sample check left out, and ranks places by how much of each square the map marks as confident ink. It keeps HerculeX's own list first and runs no ink reader. One saved ink map is sufficient. The optional second map in surface mode checks the reverse direction. It does not measure agreement between different readers.

**Sift comparison on the same 11 pieces of PHerc. 846B.** I ran Sift's reading and ranking code on the same 11 pieces and counted the published single letter marks inside the papyrus each tool asks a person to inspect:

- **About 3.7 cm²:** Sift held **43%** of the marks, against **31%** for Second Look's first 20 mm place. Sift did better on a short look.
- **About 7.5 cm²:** Second Look's first two places held **66%**, while Sift stayed at **43%**.

Two pieces hold 92% of the marks, so this small example does not show which tool finds more new writing. I ran Sift with Reader v3 only, on a Mac's processor, not through its full `./run.sh pipeline`. I chose the 7.5 cm² comparison before scoring Sift, but I already knew Second Look's result at that size. These figures count single letter marks across all 11 pieces, so they are a different measure from the 74.1% marked area on two pieces above.

### PHerc. 306B: a miss in surface mode

I also ran the [surface mode](#use-it-on-another-ink-map) on one real surface, PHerc. 306B, using another team's public ink map. **By a rule set before the run, it missed:** its first place covered 23% of the published letter box, against 28% for an average place. It did land on the brightest part of the lower line. Version 0.2.0 gives the same two places on this surface.

The 306B files are not included here: [surface](https://github.com/SirProdigle/pherc0306b-first-letters) and [ink map](https://huggingface.co/datasets/Prodigle/pherc0306b-first-letters), data CC BY-NC 4.0, with credit to the 306B team, the Vesuvius Challenge and Domenico Russo (Reader v3).

### PHerc. 9B: an inconclusive simulation

I also simulated HerculeX's sample check on one public surface of PHerc. 9B cut into 16 overlapping layouts. **It is inconclusive, and I do not count it as evidence that Second Look works.** Only about a tenth of the surface is labelled, results changed with piece size (30 mm, 40 mm and 60 mm), and a [public report of December 26, 2026](https://github.com/ScrollPrize/villa/issues/3159) says the labels may sit about 0.075 mm off their own image.

<details>
<summary><b>Simulation numbers and tables (PHerc. 9B)</b></summary>

- **Little of it can be scored.** Only about a tenth of that surface is labelled. At 40 mm, 10 of the 18 extra places lie entirely outside the labelled area. They are unscored, not misses.
- **The result changes with the piece size.** The table gives the share of labelled ink reached, averaged over the 16 layouts. "Expected" is the area read divided by all the papyrus. It is arithmetic, not another program's result.
- **When the normal list was empty, the first extra place was hit or miss.** That happened in 11 of the 16 layouts at 40 mm. The first extra place reached nothing in three of them, about 0.1% in two, and between 44% and 89% in six. Those layouts overlap, so they are not separate finds.
- **The labels may be slightly out of place.** A [public report of December 26, 2026](https://github.com/ScrollPrize/villa/issues/3159) says the labels for this surface sit about 0.075 mm off their own image. Its author says no person has re-checked that. I have not rescored anything. Labels were not used to choose the places, so only the scores could change, mostly where writing lies near the edge of a box.

| Piece size | Normal list | Combined list | Expected for the combined list's area | Area read, normal then combined |
|---|---|---|---|---|
| 30 mm | 18% | 37% | 33% | 1.8, then 8.7 cm² |
| 40 mm | 16% | 41% | 23% | 1.3, then 6.0 cm² |
| 60 mm | 0% | 20% | 24% | 0, then 6.2 cm² |

Full tables: [every size](evidence/table.csv), [reading cost](evidence/reading-cost.csv), [layouts with no normal suggestions](evidence/empty-layouts.csv), [extra places](evidence/extra-places.csv).

</details>

**Why there is no score cutoff.** A cutoff at 0.07 would have dropped **all four** places on the real PHerc. 846B pieces (0.060, 0.044, 0.024 and 0.016). Instead, Second Look keeps up to 40 extra places without a warning and up to 40 with one, best share first, so warned places cannot push the others off the list. Places with no strong ink, or more than 25 percent strong ink, are dropped.

## Limits

- **One real HerculeX scan so far:** 11 selected pieces of one scroll.
- **The surface-mode location test missed** on PHerc. 306B ([details](#pherc-306b-a-miss-in-surface-mode)).
- **The simulation is not HerculeX.** The predictions come from a different ink reader, the pieces are my cuts, and the side and scrambled checks could not be copied, so they were treated as passed. Real HerculeX may leave out more or less.
- **The 16 simulation layouts overlap** and come from one surface. They are not 16 independent tests.
- **The public labels may be related to the model that made the predictions.** That could flatter the simulation.
- **A suggested place is not a reading.** Bright marks can be noise or ink from a neighbouring sheet. Expect some empty places.
- **Default suggestions need a square about 20 mm across.** A result with no piece large enough means no check was possible. Smaller windows are optional and experimental.
- **Edge places can outrank fuller ones beside them.** Look a few millimetres around each place.
- **The default ranking uses HerculeX’s rules.** I have not shown that it is the best order for pieces HerculeX left out.

## Use it on your own HerculeX scan

```sh
python second_look.py herculex OUTPUTS/runs/unroll/SCROLL-SCAN-wsm/root/unwrapping/level/SCROLL/SCAN --out second-look --pictures 5
python before_after.py OUTPUTS/runs/unroll/SCROLL-SCAN-wsm/root/unwrapping/level/SCROLL/SCAN second-look/second-look.json before-after.png
```

That is the folder for HerculeX's standard run, which uses its default `wsm` mode. (The `level` that appears in every path below is a folder name, whichever mode you ran.) `OUTPUTS` is HerculeX's output folder, normally `data/outputs`. Other runs save elsewhere:

| How you ran HerculeX | Folder to give Second Look |
|---|---|
| `./run.sh unwrap` (standard) | `OUTPUTS/runs/unroll/SCROLL-SCAN-wsm/root/unwrapping/level/SCROLL/SCAN` |
| `./run.sh unwrap --mode m7` | `OUTPUTS/runs/unroll/SCROLL-SCAN/root/unwrapping/level/SCROLL/SCAN` |
| m7 straight from CT | `OUTPUTS/runs/unroll/SCROLL-SCAN-m7-ct/root/unwrapping/level/SCROLL/SCAN` |
| An older level-mode run | `OUTPUTS/unwrapping/level/SCROLL/SCAN` |

`UNROLL_RUNS` can move the `OUTPUTS/runs/unroll` folder. For the default square, trace strips taller and wider than 20 mm. A plain-ink-only scan has no Reader v3 sample filter to revisit.

Look for the folder that holds both `sheet/layout.json` and `faces/level-0`. I took these paths from HerculeX's code on December 27, 2026. I have not made a full run in each mode.

Second Look reads HerculeX's saved `sheet/layout.json` and `faces/level-0/UNIT/piece-NNNN` files, which hold the results of its default ink reader, Reader v3. It writes only to `--out`:

- `second-look.json`: the normal list, then the extra places, best first.
- `second-look.csv` holds the extra places, one per line. Optional modes add columns.
- `place-01.png` and following pictures show upright close views.
- `run.json` identifies the tool version, mode, reader or supplied input names, options, output checksums and time. It records folder names including the scroll and scan in HerculeX mode. Keep it private when reporting results. The `version` number in `second-look.json` identifies its file format. HerculeX results stay at version 2. Surface results use version 3, including runs with no suggestions. Check for a null `scroll_xyz` before unpacking three coordinates. Layouts and replacement manifests must be UTF-8 JSON without a byte order mark or non-finite numbers. In HerculeX mode, the layout needs at least one piece. Each piece needs a nonblank unit name and an integer identifier. Integer strings are accepted. Booleans and fractional numbers are rejected. Piece numbers are checked against the original JSON digits before a file is chosen. `viewer_page.py` can still skip records it cannot use.

### Optional experiments

Default mode uses the original square and share ranking. Try each option in a separate output folder.

| Option | What changes |
|---|---|
| `--shape strip` or `--shape small-square` | Request a nominal 20 by 10 mm or 10 by 10 mm view. Actual sizes depend on the pixel grid. |
| `--shape auto` | Try a square first, then a strip when no square fits. A square rejected for too much ink does not trigger a strip. |
| `--views 1` or `--views 2` | Optimize the total area of strong interior ink across up to that many compatible extra views. This is a different ranking and can select artifacts. |
| `--max-area-cm2 N` | Limit valid papyrus in the extra views. Combining with `--views` applies both limits. A tight budget may leave fewer views. |
| `--checks` | Record what was checked or missing in the JSON. HerculeX sample scores describe a piece. They cannot clear a particular spot. |
| `--ct-crop FILE` | In surface mode, flag dark or missing pixels in an aligned 2D CT image. This is a warning only. Check the registration yourself. |

These options do not establish better results on a new scroll. They leave the normal list alone.

**What is left out.** "Strong ink" is grey 235 of 255. An extra place with no strong ink is not suggested. Places with more than 25 percent (a quarter) strong ink are dropped, as in HerculeX. Those cutoffs were set for Reader v3, so check the printed counts of dropped places when using other readers. The run prints these counts when they are above zero. If the scan has no Reader v3 ink pictures, the run stops and says that nothing was checked.

### Another ink reader

HerculeX saves other readers' results in their own folders (`faces/level-0-reader-pu-bhand`, `faces/level-0-studio`). If you have them, you can look through the pieces HerculeX left out with one of those:

```sh
python second_look.py herculex OUTPUTS/runs/unroll/SCROLL-SCAN-wsm/root/unwrapping/level/SCROLL/SCAN --reader reader-pu-bhand --out second-look-pu --pictures 5
python second_look.py herculex OUTPUTS/runs/unroll/SCROLL-SCAN-wsm/root/unwrapping/level/SCROLL/SCAN --reader studio --out second-look-studio --pictures 5
```

- The normal list does not change. HerculeX builds its suggestions from Reader v3 only.
- `why`, `here`, `other` and `scrambled` are still HerculeX's Reader v3 record, the reason the piece was left out. `warning` comes from the reader you chose and starts with its name.
- **The brightness scales differ, and one cutoff does not fit all.** Both the grey 235 and 25 percent cutoffs, and the side check, were set for Reader v3. Other readers can mark more or less strong ink on the same piece. Compare places within one reader, never shares between readers.
- A reader may not have read every piece. Those are counted as `missing`.
- I have not checked any of these places against known writing.

### Open the places in HerculeX's viewer

**Upgrading from v0.1.0?** Keep your old results. Run Second Look again on the same saved maps with the same options and a fresh output folder. Use that folder in place of `second-look` below. The new run records the scan layout. You do not need to run ink detection again.

```sh
python viewer_page.py LEVEL_FOLDER second-look/second-look.json OUTPUTS/website/sheets/NAME
```

`LEVEL_FOLDER` is the folder you gave Second Look. `NAME` is the page HerculeX already shows for this scan. The script works for a plain page folder and for a linked one (as `./run.sh unwrap` makes it). For a plain folder it writes `NAME-second-look` beside it; for a linked page it writes beside the real page and puts a link `NAME-second-look` next to `NAME`. With HerculeX's server running, open `/sheets/NAME-second-look/index.html`. Use `N` and `P` to step through the extra boxes, best first. HerculeX’s own **Suggested** button is a separate list.

It does not change HerculeX's pages, its own list or your marks. It reuses the pictures HerculeX already made. For a plain folder, marks you draw on the new page join your other marks on that scan, so they also show on your usual page. For a linked page, HerculeX keeps them in a record of their own.

**Check the selected place.** The panel shows its piece, position, size, reason for being skipped and any warning. In a supported HerculeX viewer you can select a row or use the viewer controls. Hiding the list keeps the current warning visible. Fit clears the active selection. If navigation is unavailable, the panel labels the list as static.

On the included PHerc. 846B example, the old default viewer boxes omitted all four reasons and the side warning on piece 4600. The new boxes carry all four reasons and show the warning on 4600. The four positions and their order stayed the same. The warning comes from samples on the piece and cannot tell you which side holds ink at that exact spot.

**Keep the results together.** Save `second-look.json` and `run.json` from the same run. New runs record which layout they used. If the script reports a different scan, a changed layout or missing pieces, check that you have the right scan and full page. Regenerate results in a fresh folder if needed. For an exported shortlist, pass `--source-run second-look` using the folder that contains both original files.

The helper checks the saved records. It cannot tell whether every image tile is current. If a view looks wrong, check the original page and rebuild incomplete exports. See [viewer checks and older results](PROVENANCE.md) for the checks, limitations and recovery options.

### Reasons and warnings

| `why` | What to do |
|---|---|
| `two sample squares were quiet` | HerculeX's samples had little ink. That tells you nothing about this place, good or bad. Judge the picture, and read the warning first if there is one. |
| `never sampled, or both samples blank` | Often a small piece. |
| `other side sampled stronger, check the side` or `both sides sampled strongly, check the side` | Check the side before trusting it. |
| `the reader also marked scrambled papyrus` | Be sceptical. The reader found "ink" in scrambled data too. |
| `this side's score is missing` | The chosen side lacks a score. A missing check is unavailable even if another score is present. |
| `no side record` | HerculeX saved no side check for this piece. |
| `HerculeX has no Reader v3 result for this piece` | Used with `--reader` when Reader v3 did not save this piece. |
| `plain surface, no HerculeX piece record` | Surface mode, where HerculeX piece checks do not apply. |

**A warning is a caution, not a verdict.** It appears whenever the other side scored more than 40 percent of this side, the scrambled check failed, or a check is missing. Ink can show through from a neighbouring sheet, but a high score on the other side does not prove that it did. Nothing is removed or moved down because of a warning. Up to 40 places without a warning and up to 40 with one are kept, so warned places cannot push unwarned ones off the list. To start with the places that have none, sort the CSV by its `warning` column.

**No warning does not mean the place is clear.** The side and scrambled scores come from HerculeX's sample squares, which may lie elsewhere on the piece. Second Look does not test the suggested place itself, so check the side there before trusting it.

<details>
<summary><b>Every field in the results</b></summary>

Surface CSV files carry a `surface_v3_status` column, even on an empty list. A ranked row says `usable`. If no input pixels are usable, a single status row says `no_usable_papyrus` and its rank is blank. Count only ranked rows as suggestions. A usable but quiet map has just the header. In JSON, check `summary.surface_status` and `summary.usable_source_px` for coverage before pooling or window filtering. A positive count alone does not guarantee a large enough window. Surface `run.json` adds `surface_calculation` (`supported-counts-v3`) and `mask` (`mask.tif` or null). HerculeX CSV is unchanged.

The default columns are fixed within each mode. `--other-side` adds `comparable`. Shape, view, area, check and CT options can append shape, dimensions, valid area and strong pixel count. Missing values are blank. JSON also holds check details and unrounded area in enhanced modes.

| Field | Meaning |
|---|---|
| `rank` | Order in `second-look.csv`, best first (CSV only). |
| `share` | Part of the place showing strong ink. Used for default ranking. |
| `normal` | Whether the place is from HerculeX's own list (JSON only). |
| `why`, `warning` | Why the piece was left out, and what to check. An empty warning means none applied. |
| `here`, `other` | In HerculeX mode, HerculeX's sample score for the side it chose and for the opposite side (0.100 is needed). In surface mode with `--other-side`, the place's strong-ink share on this map and on the opposite-side map. |
| `written`, `scrambled` | Which side HerculeX chose (`near` or `far`), and the scrambled score (0.010 is the limit). |
| `unit`, `piece` | Band folder name and piece number on the HerculeX scan. |
| `x_mm`, `y_mm` | Top left corner on the HerculeX strip, or on the surface. |
| `width_mm`, `height_mm` | Size of the suggested place in mm, 20 by 20 by default. For strips use `picture_w` and `picture_h` for the saved pixel dimensions. |
| `picture_x`, `picture_y`, `picture_side` | The place in the **saved** picture, in its own pixels, before any turning. |
| `mirrored`, `upside_down` | How the saved picture must be turned to stand upright. The close views are already turned. |
| `um` | Pixel size in microns (JSON only). |
| `scroll_xyz` | Approximate window center in surface mode. A blank CSV field or JSON `null` means the position was withheld. The score applies to the window as a whole. |

</details>

## Use it on another ink map

`surface` mode does not depend on HerculeX. If you have one flat ink prediction on a `tifxyz` surface, from whatever tool made them, this is the mode to use:

```sh
python second_look.py surface --prediction prediction.tif --tifxyz surface_folder --um 2.401 --out second-look --pictures 5
```

- **Prediction:** one flat TIFF or `.npy` file, rows by columns, higher means more ink. Use uint8 (0 to 255), uint16 (0 to 65535) or decimal values from 0 to 1. In a `.npy` file, NaN means off the papyrus. Strong ink starts at 145/204 of full scale (about 0.71). TIFF and NPY use the same precision for finite probabilities through float64. Near the cutoff the program checks the stored values exactly. Quantizing a map to integer gray levels can still change a result.
- **Surface:** `x.tif`, `y.tif` and `z.tif` covering the same area in the same orientation. Any zero or negative component means a missing vertex. If your reader allows a zero coordinate on the sheet, verify its convention before using this mode. A NaN or infinity in XYZ stops the run. The grid can be coarser than the map if their proportions agree within 1%.
- **Optional `mask.tif` in the surface folder:** supply one finite 2D image with exactly the XYZ grid dimensions. Positive pixels permit a vertex. Zero or negative pixels exclude it. A mask cannot restore a missing vertex. Second Look refuses incompatible masks instead of resizing them. Selection, area and both sides exclude those gaps, including missing front predictions. A missing reverse value only affects the comparison.
- **Area and ranking.** A pooled block needs a usable majority. Only usable pixels enter its average. The share divides the usable source pixels in strong blocks by all usable source pixels inside the scoring margin. Exactly one quarter is allowed. A single supported strong pixel is enough for eligibility even when the displayed share is zero. The default ranks by exact share. For rectangles, overlapping ties favor the smaller x then y. Surviving ties are listed by larger x then y as in the default list. The area budget counts all usable papyrus in the window, including the margin. Selection uses supported pixel counts and the input pixel size. Equality fits. Displayed areas can round up or down, so their sum can fall on either side of the limit.
- **Boundary convention.** Empty cells in a window exclude a 1 mm rim. With no empty cells, the original rule uses a substitute boundary just above the sheet's upper-left corner. This keeps the original gap-free control and avoids counting a second artificial margin when there is a real gap. Even a distant empty cell inside the window therefore lets that corner contribute. A gap outside the window never does. The JSON records this convention as `corner_rule` set to `gap_free_windows_only`.
- **Surface counts in version 3.** Every surface JSON suggestion includes `usable_interior_px` and `strong_interior_px`. The latter counts usable pixels of the original prediction in strong interior blocks. Earlier versions counted reduced pixels. `strong_interior_mm2` uses the supplied pixel size. On one surface, `--views` compares exact counts before rounding the displayed area.
- **Close views.** Magenta marks excluded source pixels (a missing prediction, a missing vertex or a mask exclusion). The orange outline surrounds the suggested window. Grayscale shows the original prediction, including weak values and the margin around gaps.
- **Navigation:** `scroll_xyz_status` in JSON is `unverified` for a window center or `withheld` when there is no usable position. The central prediction pixel must have a value, a supported averaging block and a usable grid vertex. On an even axis the higher central index is used. The program never searches across a gap. A valid center can sit on blank papyrus. Inspect the entire window to see where the signal lies.
- **`--um`:** the size of one prediction pixel in microns. The printed width and height in mm should match your surface.
- **Refused with a clear message:** several layers or channels, a black-and-white mask, whether saved as whole numbers or decimals (a map that is zero everywhere is accepted as quiet), decimals outside 0 to 1, NaN in a TIFF, signed numbers, or a different shape from the surface. Second Look never guesses a scale.

### Use it on an ink-sdk run

For most of its models, [ink-sdk](https://github.com/LimeGS/ink-sdk) reads the surface in both directions and saves both maps in the run folder: `probability.npy` (forward) and `probability_reverse.npy` (reverse).

**First, read the run's receipt.** This prints each map's pixel size, shape and starting point, then the region that was read, how the main side was chosen, and any crop or turn:

```sh
python -c "import json,sys; r=json.load(open(sys.argv[1])); [print(k, m['pixel_um'], m['shape_yx'], m['origin_px']) for k,m in r['maps'].items()]; print(r['input']['roi'], r['primary'], r['primary_source']); s=r['segment']['render'] or {}; print(s.get('canvas_rect'), s.get('orientation'))" RUN/INK_SDK_RECEIPT.json
```

Check these before you go on:

- **Pixel size.** Use `maps.forward.pixel_um`. It holds two numbers, height then width, and they should be equal. Use that number for `--um`. The receipt has other pixel sizes, for the input and the render, and they can differ if ink-sdk rescaled the scan.
- **Same size.** `maps.reverse` must show the same `pixel_um`, `shape_yx` and `origin_px`.
- **Same area.** The region should print as `None` and the starting points as `[0, 0]`. That is needed but not enough: when ink-sdk renders the layers itself, it can also crop the empty edges. The last line shows that crop as `canvas_rect`, with its starting corner and size. If it leaves out any part of the surface folder's full grid, or if it is missing, do not assume the two line up.
- **Same way round.** The surface folder must be the one ink-sdk read. In the last line, `traspuesta` (rows and columns swapped), `filas_invertidas` (rows reversed) and `columnas_invertidas` (columns reversed) must all be `False`. If the last line is `None None`, the layers were rendered separately, so look for the same fields in the render's own `RENDER_RECEIPT.json`.
- **Check alignment.** Compare the printed dimensions with the surface and check several widely separated landmarks against the render.

**If the map was cropped or turned, stop.** Second Look rejects conflicting TIFF orientation tags and checks proportions. Neither check establishes alignment. It assumes the map spans the full grid, with each pixel center assigned to the corresponding grid cell. A shifted crop or an unrecorded turn can still put the window in the wrong place. Use a map and a surface folder that cover the same area the same way round.

**Then give Second Look the pair,** with your own number in place of `PIXEL_UM`:

```sh
python second_look.py surface --prediction RUN/probability.npy --other-side RUN/probability_reverse.npy --tifxyz surface_folder --um PIXEL_UM --out second-look --pictures 5
```

If the main side printed as `reverse`, put the reverse map in `--prediction` and the forward map in `--other-side`. Do not give `preview.tif`, which is only for looking at. Some models save only one map. Give that one as `--prediction` and leave out `--other-side`.

**Which side is the written one?** Second Look compares strength. It cannot tell you which face was written on.

- ink-sdk chooses its main side in one of three ways, shown by `primary_source`: `user` (someone set `--primary`), `orientation-check` (from an `ink-sdk orient` report) or `profile` (the model's default).
- With `profile`, open both maps. [A report of December 26, 2026](https://github.com/LimeGS/ink-sdk/issues/80) found that the default can be the nearly blank side, depending on how the layers were rendered.
- If Second Look prints that the other side is stronger overall, swap the two maps, run again into a new folder and compare the pictures. Treat it as a reason to check. The same author [found a segment where simple strength rules appeared to pick the wrong side](https://github.com/khj1222/vesuvius-challenge/blob/main/docs/38_ink_side_per_input.md#finding-the-side-without-labels). The direction the surface faces in the scroll is separate evidence, and `ink-sdk orient` checks it.

**What was checked.** On December 28, 2026, the map format was checked with ink-sdk's own save function (commit 74a8217) and invented maps, and the receipt fields were read from its code. I have not run Second Look on a finished ink-sdk job.

### Check both sides

If you ran your ink reader in both directions on the same surface, pass the opposite map with `--other-side`:

```sh
python second_look.py surface --prediction prediction.tif --other-side reverse.tif --tifxyz surface_folder --um 2.401 --out second-look --pictures 5
```

- `--other-side` must pass the same checks as `--prediction` and have exactly the same number of rows and columns.
- Second Look compares only the pixels that hold a value on both maps. At least half the valid front pixels must have reverse coverage for each comparison, including the whole map. The `comparable` column shows this fraction for a place. Missing reverse coverage gives a blank `other` value. A displayed zero can hide a small positive score. In the JSON, check `here_strong_px` and `other_strong_px` for each place and in the whole-map summary. They count strong source pixels on the same `shared_px` support. Zero strong pixels means a measured zero. Both counts are null if the comparison is unavailable. Side warnings compare counts before rounding.
- When comparable, `here` and `other` use identical support. A warning appears above 40% of the front score. The front-only `share` still drives the default order. For an unavailable comparison, `here` retains the front share.
- `--other-side` adds a check only. It never changes the places or their order.
- The included tests use generated maps. They show that the comparison follows its rules, not how well the warning works on a real scan.

Matching dimensions cannot rule out a flipped, rotated, shifted or cropped and padded map. Use the map made for this exact surface and verify several widely separated landmarks first. There is no normal list or scrambled check in this mode, and no side check unless you pass `--other-side`. On PHerc. 306B, the first suggested place missed the location benchmark ([details](#pherc-306b-a-miss-in-surface-mode)).

## Check it yourself

```sh
python test_second_look.py
python test_inputs.py
python test_surface_locations.py
python test_surface_support.py
python test_surface_cutoffs.py
python test_surface_limits.py
python test_default_rows.py
HERCULEX=/path/to/herculex python test_second_look.py       # also compares with HerculeX's own list
```

The tests cover the side, scrambled and missing-record warnings, the exact cutoffs, captions, supported and refused ink maps, another ink reader, the viewer page, what gets left out, `.npy` maps, `--other-side`, 12 made-up scans and the packaged example. When I compared the 12 made-up scans with HerculeX's own program, all 31 normal places matched. The warnings were added after that, and the 31 places did not change.

The simulation tables come straight from one file already here:

```sh
python evidence/summary.py evidence/0009b.json
python evidence/reading_cost.py evidence/0009b.json --out tables
```

<details>
<summary><b>Repeat the simulation from the public data</b></summary>

Get the files named in [evidence/files.csv](evidence/files.csv) from the [public dataset](https://huggingface.co/buckets/scrollprize/datasets), keeping the folder names, then:

```sh
python evidence/skipped_pieces.py PHerc0009B-20250919 ink/0009b/auto_grown_20250919055754487_inp_hr_2um --um 2.401 --out 0009b.json
```

The file does not state its pixel size. The 2.401 micron size is my assumption. At that size it measures 62.4 by 51.0 mm, and the official 2.401 micron copy of the same surface measures 60.9 by 49.3 mm.

</details>

## Tell me what happened on your scan

A bad result is as useful as a good one. [Fill in the short report](https://github.com/thatswhatworks/second-look-herculex/issues/new?template=report.yml). It asks where you would have looked next or whether you would have stopped, the version, mode and ink reader, the one-line summary the run printed, whether any place was worth a closer look, how long it took and any error.

**Please do not post pictures, positions or words from unread text.**

Runs by people other than the author are logged in [EVIDENCE.md](EVIDENCE.md).

## Author, credits and licences

Second Look is by Matthew Gonzalez. It is an independent companion to HerculeX, not an official HerculeX release.

It was built with help from AI tools: ChatGPT, Gemini and Claude.

The window, ranking and orientation rules come from [HerculeX](https://github.com/adambetka2/HerculeX) by Adam Betka, MIT License. The example's ink pictures were made with [Reader v3](https://huggingface.co/domenicor046/reader-v3) by Domenico Russo. The scroll data comes from the Vesuvius Challenge.

Different material here has different terms:

| Material | Terms |
|---|---|
| The code and written documents | [MIT License](LICENSE), Copyright (c) 2026 Matthew Gonzalez |
| The parts of the code ported from HerculeX | MIT License, Copyright (c) 2026 Adam Betka. The notice is in [THIRD-PARTY.md](THIRD-PARTY.md) |
| `example/`, `pictures/` and the pictures in `docs/`, made from scroll data | CC BY-NC 4.0, not MIT. Non-commercial use, with credit to the Vesuvius Challenge. The Vesuvius Challenge team agreed to their publication here on December 27, 2026 |
| The measured numbers in `evidence/` | MIT for whatever rights the author holds in them. The public files they were measured from keep their own terms |
| Reader v3, the public predictions, surfaces and ink labels, and the published letter marks | Not included. Their own terms apply |

Citations and full notices: [THIRD-PARTY.md](THIRD-PARTY.md).

[Changes in v0.2.0 and earlier versions](CHANGELOG.md)
