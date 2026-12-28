# Change history

## v0.1.0 (December 27, 2026)

- First public release.
- Rebuilds HerculeX's normal suggestion list first and unchanged, then lists extra places on left-out pieces with the reason each piece was skipped and any warning.
- Supports `--reader` to check left-out pieces using saved `reader-pu-bhand` or `studio` ink pictures.
- Adds surface mode for flat TIFF and `.npy` ink maps on `tifxyz` surfaces.
- In surface mode, `--other-side FILE` compares each place with an ink map read from the opposite direction, and warns when the other side is more than 40 percent of this side. Tested only on made-up maps.
- Adds `--pictures` close views, `before_after.py` comparison pictures, and `viewer_page.py` to open extra places in HerculeX's viewer.
- Includes the packaged PHerc. 846B example and `made_up_demo.py` to test without scroll data.
- Includes `AGENTS.md`, instructions for AI coding helpers.
