# Second Look for HerculeX

**Scan once. Look twice.**

Fresh eyes on ancient ink.

Second Look uses your existing HerculeX results to suggest additional places worth inspecting. No GPU or new ink run required.

HerculeX's own list stays first and unchanged. Second Look is for researchers who already have a finished HerculeX scan, especially when the suggestion list is short or empty. It also accepts other ink maps on `tifxyz` surfaces.

On 11 pieces of PHerc. 846B, chosen because they are near known writing, HerculeX's own list was empty and Second Look gave four places. Two of the four led back to published letters ([details](#pherc-846b-a-real-herculex-scan)).

[![Two pieces of PHerc. 846B. Before: an ink picture with no suggested place. After: the same picture with an orange box around bright letter shapes.](pictures/846B-before-after-narrow.png)](pictures/846B-before-after.png)

*The ink pictures are the ones HerculeX saved. The orange box, 20 mm wide, is the new suggestion. Larger views: [both pieces with the papyrus](pictures/846B-before-after.png), or [piece 4504 alone](pictures/846B-piece-4504.png), the clearer case. On piece 4383, any box would have touched marked writing ([details](#pherc-846b-a-real-herculex-scan)).*

## Quick start

You need Python 3. Tested with Python 3.11, 3.12 and 3.14, on a Mac. If your Python asks for a virtual environment, create and activate one first (`python3 -m venv .venv && source .venv/bin/activate`).

```sh
pip install -r requirements.txt
python second_look.py herculex example/PHerc0846B --out try --pictures 4
```

You should see:

```text
normal list 0 places, second look 4 more. {'pieces': 11, 'passed': 0, 'skipped': 4, 'too_small': 7, 'missing': 0}
   1. piece 4383, share 0.060: two sample squares were quiet
   2. piece 4504, share 0.044: two sample squares were quiet
   3. piece 4600, share 0.024: two sample squares were quiet. WARNING: the other side scored 88% of this side (limit 40%), check which side the ink is on
   4. piece 4603, share 0.016: two sample squares were quiet
```

Then:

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

**How much credit Second Look deserves:**

- **Not for choosing the pieces.** Pieces 4504 and 4383 are also the two largest pieces left out. Opening the largest first would have brought up the same two.
- **For where to look on them.** Its two places covered 74.1% of the mapped letter-group area. Places of the same size, averaged over every allowed place on those pieces, covered 36%. The two places measure 8 cm² together, about a third of the two pieces' 23.7 cm². That compares areas; I did not test whether anyone reads faster.
- **Mostly on one piece.** About two thirds of that gain comes from piece 4504, where the place covered the most of 25 possible places. On piece 4383, every one of the 24 possible places touches a marked area, and 9 of them, counting Second Look's own, cover at least as much.
- **The order was not the best one here.** Second Look's first place, on 4383, covered 34% of the mapped area. Its place on the largest piece, 4504, covered 40%. Swapping the first two suggestions would have given a better first look. This says nothing about what a person browsing the largest piece would find.
- Places 3 and 4 are on pieces where I mapped no letter areas, so they are unscored. Place 3 carries a side warning.

This shows that checking a skipped piece can lead back to known writing. It does not show how often that happens across a scroll, and I claim no new letters. The boxes were drawn on a picture made with the same ink reader, Reader v3, so they are not independent of it.

**What you can repeat.** The four places and the pictures come from the files here. You cannot repeat the 74.1% from this repository: it needs the published letter marks, which are not included because I found no stated reuse terms for them. The reported figures are in [evidence/846b-comparison.json](evidence/846b-comparison.json). To redraw the three pictures after the command in [Quick start](#quick-start):

```sh
python before_after.py example/PHerc0846B try/second-look.json both.png
python before_after.py example/PHerc0846B try/second-look.json narrow.png --narrow
python before_after.py example/PHerc0846B try/second-look.json piece-4504.png --place 2
```

### Compared with Sift, and related tools

Three other tools work on the same question of where to look, and do things Second Look does not:

- **[Sift](https://github.com/comoke/HerculeX/releases/tag/sift-2026-12)**, by comoke, is built on HerculeX. It runs ink readers itself (Reader v3 by default, with Argus V3, ScribblePU and others to choose), ranks 1 cm windows across all the surfaces you give it, and draws the best spots with a wider view around each. Each spot comes with checks on the other face of the sheet, shuffled depth and blank places, and it reads a known text first to show your machine is reading right. It takes HerculeX pieces, published winding sheets or other tifxyz surfaces. Its own page reports finding known prize sheets again on two scrolls, and describes a miss on a third. It needs an NVIDIA graphics card or an Apple silicon Mac, and it downloads scan data.
- **[scrollread](https://github.com/phantom755/scrollread)**, by phantom755, reads every winding of a whole unrolled scroll with two open ink detectors (Argus V3 and Rectina m6). It draws each winding and the whole scroll, lists the places that look most like writing, with a control for how far to trust the list, and exports the ink for other tools. It also takes single surfaces. It is made for a graphics card, and a whole scroll means a large download.
- **[Ink Prospector](https://github.com/neg-0/vesuvius-research/tree/main/ink-prospector)**, by neg-0, looks for ink before a scroll is unwrapped. It grows small pieces of sheet from many starting points in the scan, reads both faces with an ink model, and ranks the pieces. It can also score existing `tifxyz` surfaces, including HerculeX sheets, and has a 3D viewer and a local app. I have read its description but have not run it or compared it with Second Look.

Second Look is much narrower. It runs no reader and needs no graphics card or new download: it reads pictures HerculeX already saved, and looks only at the pieces HerculeX left out. If you want fresh readings, checks on each spot, or a whole scroll from the start, use one of those two.

**Sift comparison on the same 11 pieces of PHerc. 846B.** I ran Sift's reading and ranking code on the same 11 pieces and counted the published single letter marks inside the papyrus each tool asks a person to inspect:

- **About 3.7 cm²:** Sift held **43%** of the marks, against **31%** for Second Look's first 20 mm place. Sift did better on a short look.
- **About 7.5 cm²:** Second Look's first two places held **66%**, while Sift stayed at **43%**.

Two pieces hold 92% of the marks, so this small example does not show which tool finds more new writing. I ran Sift with Reader v3 only, on a Mac's processor, not through its full `./run.sh pipeline`. I chose the 7.5 cm² comparison before scoring Sift, but I already knew Second Look's result at that size. These figures count single letter marks across all 11 pieces, so they are a different measure from the 74.1% marked area on two pieces above.

### PHerc. 306B: a miss in surface mode

I also ran the [surface mode](#use-it-on-another-ink-map) on one real surface, PHerc. 306B, using another team's public ink map. **By a rule set before the run, it missed:** its first place covered 23% of the published letter box, against 28% for an average place. It did land on the brightest part of the lower line.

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
- **One real surface-mode test, and it missed:** PHerc. 306B ([details](#pherc-306b-a-miss-in-surface-mode)).
- **The simulation is not HerculeX.** The predictions come from a different ink reader, the pieces are my cuts, and the side and scrambled checks could not be copied, so they were treated as passed. Real HerculeX may leave out more or less.
- **The 16 simulation layouts overlap** and come from one surface. They are not 16 independent tests.
- **The public labels may be related to the model that made the predictions.** That could flatter the simulation.
- **A suggested place is not a reading.** Bright marks can be noise or ink from a neighbouring sheet. Expect some empty places.
- **Pieces smaller than one 20 mm place are never suggested.**
- **Edge places can outrank fuller ones beside them.** Look a few millimetres around each place.
- **The ranking is HerculeX's own.** I have not shown that it is the best order for pieces HerculeX left out.

## Use it on your own HerculeX scan

```sh
python second_look.py herculex OUTPUTS/runs/unroll/SCROLL-SCAN-wsm/root/unwrapping/level/SCROLL/SCAN --out second-look --pictures 5
python before_after.py OUTPUTS/runs/unroll/SCROLL-SCAN-wsm/root/unwrapping/level/SCROLL/SCAN second-look/second-look.json before-after.png
```

That is the folder for HerculeX's standard run. `OUTPUTS` is HerculeX's output folder, normally `data/outputs`. Other runs save elsewhere:

| How you ran HerculeX | Folder to give Second Look |
|---|---|
| `./run.sh unwrap` (standard) | `OUTPUTS/runs/unroll/SCROLL-SCAN-wsm/root/unwrapping/level/SCROLL/SCAN` |
| `./run.sh unwrap --mode m7` | `OUTPUTS/runs/unroll/SCROLL-SCAN/root/unwrapping/level/SCROLL/SCAN` |
| An older level-mode run | `OUTPUTS/unwrapping/level/SCROLL/SCAN` |

Not sure? Look for the folder that holds both `sheet/layout.json` and `faces/level-0`. I took these paths from HerculeX's code on December 27, 2026. I have not made a full run in each mode.

Second Look reads HerculeX's saved `sheet/layout.json` and `faces/level-0/UNIT/piece-NNNN` files, which hold the results of its default ink reader, Reader v3. It writes only to `--out`:

- `second-look.json`: the normal list, then the extra places, best first.
- `second-look.csv`: the extra places, one per line, with the same columns every time (blank where one does not apply).
- `place-01.png` and so on: close views, turned upright.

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

```sh
python viewer_page.py LEVEL_FOLDER second-look/second-look.json OUTPUTS/website/sheets/NAME
```

`LEVEL_FOLDER` is the folder you gave Second Look. `NAME` is the page HerculeX already shows for this scan. The script works for a plain page folder and for a linked one (as `./run.sh unwrap` makes it). For a plain folder it writes `NAME-second-look` beside it; for a linked page it writes beside the real page and puts a link `NAME-second-look` next to `NAME`. With HerculeX's server running, open `/sheets/NAME-second-look/index.html`. The red boxes are the extra places, and `N` and `P` step through them, best first.

It does not change HerculeX's pages, its own list or your marks. It reuses the pictures HerculeX already made. For a plain folder, marks you draw on the new page join your other marks on that scan, so they also show on your usual page. For a linked page, HerculeX keeps them in a record of their own.

I tried the plain kind in a browser, on a page HerculeX made from a made-up scan, on December 27, 2026. The linked kind has been checked only by the tests, on made-up files, not in a browser. I have not tried either on a page from a real scan. If your HerculeX version lays its pages out differently, the script says so and writes nothing.

### Reasons and warnings

| `why` | What to do |
|---|---|
| `two sample squares were quiet` | HerculeX's samples had little ink. That tells you nothing about this place, good or bad. Judge the picture, and read the warning first if there is one. |
| `never sampled, or both samples blank` | Often a small piece. |
| `other side sampled stronger, check the side` or `both sides sampled strongly, check the side` | Check the side before trusting it. |
| `the reader also marked scrambled papyrus` | Be sceptical. The reader found "ink" in scrambled data too. |
| `no side record` | HerculeX saved no side check for this piece. |
| `HerculeX has no Reader v3 result for this piece` | Used with `--reader` when Reader v3 did not save this piece. |
| `plain surface, no HerculeX piece record` | Surface mode, where HerculeX piece checks do not apply. |

**A warning is a caution, not a verdict.** It appears whenever the other side scored more than 40 percent of this side, the scrambled check failed, or a check is missing. Ink can show through from a neighbouring sheet, but a high score on the other side does not prove that it did. Nothing is removed or moved down because of a warning. Up to 40 places without a warning and up to 40 with one are kept, so warned places cannot push unwarned ones off the list. To start with the places that have none, sort the CSV by its `warning` column.

**No warning does not mean the place is clear.** The side and scrambled scores come from HerculeX's sample squares, which may lie elsewhere on the piece. Second Look does not test the suggested place itself, so check the side there before trusting it.

<details>
<summary><b>Every field in the results</b></summary>

`second-look.csv` always writes the same columns, blank where a field does not apply.

| Field | Meaning |
|---|---|
| `rank` | Order in `second-look.csv`, best first (CSV only). |
| `share` | Part of the place showing strong ink. Used for ranking. |
| `normal` | Whether the place is from HerculeX's own list (JSON only). |
| `why`, `warning` | Why the piece was left out, and what to check. An empty warning means none applied. |
| `here`, `other` | In HerculeX mode, HerculeX's sample score for the side it chose and for the opposite side (0.100 is needed). In surface mode with `--other-side`, the place's strong-ink share on this map and on the opposite-side map. |
| `written`, `scrambled` | Which side HerculeX chose (`near` or `far`), and the scrambled score (0.010 is the limit). |
| `unit`, `piece` | Band folder name and piece number on the HerculeX scan. |
| `x_mm`, `y_mm` | Top left corner on the HerculeX strip, or on the surface. |
| `width_mm`, `height_mm` | Size of the suggested place in mm, 20 by 20 (JSON only). |
| `picture_x`, `picture_y`, `picture_side` | The place in the **saved** picture, in its own pixels, before any turning. |
| `mirrored`, `upside_down` | How the saved picture must be turned to stand upright. The close views are already turned. |
| `um` | Pixel size in microns (JSON only). |
| `scroll_xyz` | Scroll coordinates near the middle of the place (surface mode only). |

</details>

## Use it on another ink map

If you have an ink prediction on a `tifxyz` surface, you do not need HerculeX:

```sh
python second_look.py surface --prediction prediction.tif --tifxyz surface_folder --um 2.401 --out second-look --pictures 5
```

- **Prediction:** one flat TIFF or `.npy` file, rows by columns, higher means more ink. Use uint8 (0 to 255), uint16 (0 to 65535) or decimal values from 0 to 1. In a `.npy` file, NaN means off the papyrus. Strong ink means about 0.71 of full scale.
- **Surface:** `x.tif`, `y.tif` and `z.tif` covering the same area in the same orientation. Missing points are 0 or less.
- **`--um`:** the size of one prediction pixel in microns. The printed width and height in mm should match your surface.
- **Refused with a clear message:** several layers or channels, a 0/1 mask, decimals outside 0 to 1, NaN in a TIFF, signed numbers, or a different shape from the surface. Second Look never guesses a scale.

**With ink-sdk:** give `probability.npy`, not `preview.tif`, which is only for looking at. If ink-sdk also saved `probability_primary.npy`, its main map was not the forward one, so run Second Look on both and compare. I have tested `.npy` files I made myself, not a file written by ink-sdk.

**Check both sides.** If you ran your ink reader in both directions on the same surface, pass the opposite map with `--other-side`:

```sh
python second_look.py surface --prediction prediction.tif --other-side reverse.tif --tifxyz surface_folder --um 2.401 --out second-look --pictures 5
```

- `--other-side` must pass the same checks as `--prediction` and have the exact same shape.
- Second Look works out each place's strong-ink share on both maps (`here` and `other`), adds a warning whenever the other side is over 40 percent of this side, and prints both whole-map shares (noting if the other side is stronger overall).
- `--other-side` adds a check only. It never changes the places or their order.
- I have tested `--other-side` only on made-up maps.

A flipped or turned prediction with the same proportions cannot be detected, so check one place first. There is no normal list or scrambled check in this mode, and no side check unless you pass `--other-side`. On its one real-surface test so far (PHerc. 306B), this mode missed ([details](#pherc-306b-a-miss-in-surface-mode)).

## Check it yourself

```sh
python test_second_look.py                                  # about 15 seconds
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

A bad result is as useful as a good one. [Fill in the short report](https://github.com/thatswhatworks/second-look-herculex/issues/new?template=report.yml). It asks for the mode and ink reader, the one-line summary the run printed, whether any place was worth a closer look, how long it took and any error.

**Please do not post pictures, positions or words from unread text.**

## Author, credits and licences

Second Look is by Matthew Gonzalez. It is an independent companion to HerculeX, not an official HerculeX release.

The window, ranking and orientation rules come from [HerculeX](https://github.com/adambetka2/HerculeX) by Adam Betka, MIT License. The example's ink pictures were made with [Reader v3](https://huggingface.co/domenicor046/reader-v3) by Domenico Russo. The scroll data comes from the Vesuvius Challenge.

Different material here has different terms:

| Material | Terms |
|---|---|
| The code and written documents | [MIT License](LICENSE), Copyright (c) 2026 Matthew Gonzalez |
| The parts of the code ported from HerculeX | MIT License, Copyright (c) 2026 Adam Betka. The notice is in [THIRD-PARTY.md](THIRD-PARTY.md) |
| `example/` and `pictures/`, made from scroll data | CC BY-NC 4.0, not MIT. Non-commercial use, with credit to the Vesuvius Challenge. The Vesuvius Challenge team agreed to their publication here on December 27, 2026 |
| The measured numbers in `evidence/` | MIT for whatever rights the author holds in them. The public files they were measured from keep their own terms |
| Reader v3, the public predictions, surfaces and ink labels, and the published letter marks | Not included. Their own terms apply |

Citations and full notices: [THIRD-PARTY.md](THIRD-PARTY.md).

Version v0.1.0. Change history: [CHANGELOG.md](CHANGELOG.md).
