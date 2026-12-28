# Design notes: the Second Look product page (`docs/index.html`)

This is a maintenance note for the standalone product page served by GitHub Pages
from `/docs`. It is not shown on the website or on the page itself. It records the
visual system so the page can be edited later without losing the look. Derived from
the shipped `docs/index.html`, December 28 2026.

## What the page is

The distribution link (`https://thatswhatworks.github.io/second-look-herculex/`) opens
as a branded, one-page product page for Second Look for HerculeX: a hero, the existing
"where would you look" picker, the honest result, how it works, the limits, how to run
it, and the credits. It is one self-contained HTML file with inline CSS and JS. No
external web requests: fonts are system stacks, images are local, no trackers.

## The one idea (POV)

The **amber inspection square** is the running motif. It is the logo's mark (the amber
square framing one owl eye in the banner), the picker's mark (the amber square on the
place Second Look suggests), the shape of the primary button's glyph, the step markers,
and the small square on the limits labels and the key-result callout. Brand = mechanism.
The square is kept for those mechanism moments only; secondary list markers use a quiet
terracotta square instead, so the amber square keeps its "look here" meaning.

## Palette (sampled from the banner art, `.github/banner.png`)

| Token | Value | Use |
|---|---|---|
| `--ground` | `#0a0a0b` | near-black page ground (the page's own world, committed dark) |
| `--panel` / `--panel-2` | `#141417` / `#1b1b1f` | raised panels (limits section, code blocks, cards) |
| `--ink` | `#e8e2d6` | soft ivory body text |
| `--ink-bright` | `#fdf6ea` | headings and emphasis |
| `--ink-dim` | `#a79f91` | muted, warm secondary text |
| `--amber` | `#f2a100` | brand accent = the inspection square |
| `--amber-soft` | `#ffc24d` | hover amber |
| `--terracotta` | `#c76a39` | secondary accent / secondary list markers |
| `--papyrus` | `#d6a979` | warm scroll tone (the lower scoreboard bar) |
| `--silver` / `--hair` | `#c7cbd1` / `rgba(199,203,209,.16)` | X-ray hairlines and dividers |

The hero band sits on pure `#000` so the edge-to-edge banner (which is black) blends in.

## The interactive picker is unchanged, on purpose

The "where would you look" picker keeps its filed behaviour, colours, structure, IDs,
image dimensions, aria and JavaScript exactly as the live demo had them. Do not restyle
its internals:

- Your pick: **solid blue** `--mine: #37a7ff`. Second Look's suggestion: **dashed amber**
  `--tool: #ff9600`. These stay distinct from the brand amber so the two squares are
  distinguishable where they coincide. Do not change these two values.
- Preserved exactly: keyboard selection (focus the picture, Enter centres, arrows move),
  reveal-without-pick, reset, focus moves to the result heading, aria labels restored on
  reset, the `.piece` / `.box` / `.tool` / `.key` rules, the box geometry
  (47.57% × 48.09%, suggestion at left 23.61% top 0), and the two scan JPEGs at
  1000 × 989.
- Every scientific sentence, number, limit and credit is reused **verbatim** from the
  filed copy. Only plain framing (headlines, step labels, button and link text, the
  kicker) was added. Add no new scientific claim. The prize entry is already filed.

Two layout additions sit outside the picker's own rules and script: on short windows the
two pictures shrink (same shape, same square positions), and after the reveal the page
scrolls only if the picture, key and result heading are not all on screen.

## Type

- Headings: a system serif stack (`"Iowan Old Style", "Palatino Linotype", Palatino,
  "Book Antiqua", Georgia, "Times New Roman", serif`) that complements the banner's
  serif wordmark. Body: `system-ui` sans. Code: `ui-monospace` mono (used for code only).
- Hero H1 `clamp(2.5rem, 7.2vw, 4.25rem)`; section H2 `clamp(1.7rem, 4.2vw, 2.5rem)`;
  body `1.0625rem/1.65`. Section headings carry a short 2.5rem amber rule underneath,
  echoing the amber rules beside "for HerculeX" in the banner.

## Motion

One authored moment: the amber suggestion square snaps in (`sqSnap`, a brief scale +
fade) when the result is revealed. Everything respects `prefers-reduced-motion`; smooth
scroll is turned off under reduced motion. Do not add further entrance animations.

## Layout

- Content column `max-width: 46rem`, centred, `1.25rem` side padding. The banner hero is
  full-bleed.
- How it works: a three-step sequence (amber square markers joined by a silver hairline
  on desktop, stacked on mobile), not a card grid.
- Limits: a raised trust panel, three columns of short verbatim points with terracotta
  square markers, plus the key-result callout marked with the amber square. Framed as
  "the limits are the point", not fine print.
- Ending: four action links (download, docs, evidence, report) with a trailing arrow that
  slides on hover.

## How it was verified

- Offline, signed-out browser test at 1280px and 375px: exact overlap of the two squares,
  distinguishable solid-blue vs dashed-amber, lock after reveal, reset, corner clamp,
  reveal with no pick, keyboard-only pick, both pictures at 1000 × 989, no sideways
  scroll, no page errors, no storage used, no outside/network requests.
- The impeccable mechanical detector reports no findings.
- Desktop and mobile screenshots reviewed in both the initial and revealed states.

## Assets

- `docs/second-look-banner.webp` (~176 KB) and `docs/second-look-banner.jpg` (~250 KB):
  compressed exports of `.github/banner.png` (2000 × 667), shown with `<picture>` so the
  smaller WebP is used when supported, the JPEG as fallback.
- `docs/846B-piece-4504-ink.jpg`, `docs/846B-piece-4504-papyrus.jpg`: the filed scan
  pictures, unchanged.
