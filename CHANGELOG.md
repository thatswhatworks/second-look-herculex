# Second Look for HerculeX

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
