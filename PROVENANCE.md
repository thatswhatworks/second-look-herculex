# Checking the viewer against the scan

Use the same scan folder, result folder and published HerculeX page throughout. Keep the original result files together. The helper builds a separate companion page and reuses the existing image tiles. A verified run means the saved records agree. It says nothing about whether a mark is ink.

## Opening results

| What you have | What to do |
|---|---|
| A current result | Keep `run.json` beside `second-look.json` and use the [standard command](README.md#open-the-places-in-herculexs-viewer). |
| A moved copy of the result | Add `--source-run PATH` pointing to the original results folder or its `run.json`. The original result must still be present and unchanged. |
| A saved shortlist | Use the shortlist file in place of `second-look.json` and add `--source-run PATH`. A marked shortlist always needs the original run. The helper checks membership, coordinates, dimensions, warnings, reasons and supplied ranks. It keeps the order you chose. |
| A run from before layout checks | Regenerate it in a fresh results folder if possible. If you have independently confirmed the layout, `--allow-unverified-layout` permits a run record that lacks a layout fingerprint. The page marks that limitation. |
| An old result with no run record | Prefer a new run. If the original files cannot be recovered, `--allow-unbound` permits an unverified legacy result when other checks pass. You cannot use it for a marked shortlist or to override a conflicting run record. |

## What can stop an export

- A different scroll or scan, modified results, a layout that no longer matches the run, or an unusable layout.
- A shortlist that changes the original reasons or warnings, repeats a location, mixes a full result with a shortlist or includes a foreign place.
- A missing target in available placement records, incompatible geometry or a partial page that lacks a required record.

Check the folder names first. Use the original, full published page with its placement files. If the scan changed, rebuild the viewer and generate results again in a fresh folder. The legacy options cannot override a known mismatch.

## How the checks work

The generator reads the layout used for selection and stores its SHA-256 digest in `run.json` for HerculeX runs. It reads the layout again before committing results. A detected change stops the run. The companion page is written to a temporary location before it replaces a working page. If creating a link fails after the page is saved, check the destination and retry.

Page-specific placement records take precedence over the scan-wide records. A group rectangle can contain a gap. The helper uses placement records to check whether the requested pieces actually appear. A navigation list capped at 200 groups can omit a valid place. In that case the helper also checks the placement records and displayed shelves. If the page has no usable navigation rectangles, the panel reports that coverage is unverified.

These checks cannot establish that image tiles are present or current. A copied partial page stripped of its placement files can resemble a full page. Keep the page and its records together. When in doubt, rebuild the full page.

## Local checks

Run `python test_viewer_save.py` to simulate interrupted initial and replacement saves. To test real page generation on made-up scans, set `HX` to a local HerculeX checkout and `HERCULEX` to its executable, then run `python native_page_check.py`. Those checks use temporary data.
