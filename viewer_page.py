#!/usr/bin/env python3
# Copyright (c) 2026 Matthew Gonzalez. MIT License, see LICENSE.
"""Show Second Look's extra places in HerculeX's own viewer, on a new page of their own. Run second_look.py herculex first.
  viewer_page.py SCAN_FOLDER second-look.json SHEET_PAGE_FOLDER [--source-run PATH] [--allow-unverified-layout] [--allow-unbound]
SHEET_PAGE_FOLDER is the page HerculeX published for this scan: OUTPUTS/website/sheets/NAME.
It writes only a new page, NAME-second-look (index.html and a one line note saying this script made it). When NAME is a link,
as "./run.sh unwrap" makes it, the new page sits beside the real one and gets a link of its own next to NAME. HerculeX's
pages, its own list and your marks are not changed. Then start HerculeX's server and open
http://localhost:8765/sheets/NAME-second-look/index.html. Press N and P to step through the places. HerculeX keeps the marks
you draw there: with your other marks on this scan if NAME is a plain folder, in a record of their own if NAME is a link."""
import argparse
import hashlib
import html as html_lib
import json
import re
import sys
import tempfile
from pathlib import Path

START, END, NOTE = 'const M = ', ',\n            TOP = 32,', 'made-by-second-look.txt'
HEX64_RE = re.compile(r'^[0-9a-fA-F]{64}$')


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _sha256_file(path: Path) -> str:
    return _sha256_bytes(path.read_bytes())


def _is_hex64(value) -> bool:
    return isinstance(value, str) and bool(HEX64_RE.fullmatch(value))


def _is_finite_num(v) -> bool:
    try:
        return type(v) in (int, float) and v == v and abs(float(v)) != float('inf')
    except OverflowError:
        return False


def _load_layout(level: Path):
    layout_path = level / 'sheet' / 'layout.json'
    if not layout_path.is_file():
        return None, None, None, 'scan folder has no sheet/layout.json'
    raw = layout_path.read_bytes()
    digest = _sha256_bytes(raw)
    try:
        parsed = json.loads(raw.decode('utf-8'))
    except (UnicodeDecodeError, ValueError):
        raise SystemExit(f'cannot read {layout_path.name} in the scan folder. Nothing was written')
    if not isinstance(parsed, dict):
        return digest, None, None, 'sheet/layout.json is not a JSON object'
    pieces = parsed.get('pieces')
    if not isinstance(pieces, list) or not pieces:
        return digest, None, None, 'sheet/layout.json has no usable pieces list'
    by_key = {}
    group_bounds = {}
    for p in pieces:
        if isinstance(p, dict) and 'unit' in p and 'piece' in p and not isinstance(p['piece'], bool):
            try:
                key = (str(p['unit']), int(p['piece']))
            except (TypeError, ValueError):
                continue
            by_key[key] = p
            if _is_finite_num(p.get('x_mm')) and _is_finite_num(p.get('width_mm')) and float(p['width_mm']) > 0:
                moved = float(round(float(p.get('moved_from_joint_mm') or 0)))
                gkey = (json.dumps(p.get('group')), moved)
                px = float(p['x_mm'])
                pw = float(p['width_mm'])
                g = group_bounds.get(gkey)
                if g is None:
                    group_bounds[gkey] = {'left': px, 'right': px + pw}
                else:
                    g['left'] = min(g['left'], px)
                    g['right'] = max(g['right'], px + pw)
    if not by_key:
        return digest, None, None, 'sheet/layout.json has no usable piece records'
    return digest, by_key, group_bounds, None


def _check_pieces_in_layout(places: list, layout_pieces, group_bounds, layout_err=None):
    if layout_pieces is None:
        raise SystemExit(
            f'{layout_err or "sheet/layout.json is missing or unusable"}; cannot verify piece placement. Nothing was written'
        )
    for idx, r in enumerate(places, 1):
        if 'unit' not in r or 'piece' not in r or isinstance(r.get('piece'), bool):
            raise SystemExit(
                f'place #{idx} is missing unit/piece metadata required to verify against sheet/layout.json. Nothing was written'
            )
        try:
            key = (str(r['unit']), int(r['piece']))
        except (TypeError, ValueError):
            raise SystemExit(f'place #{idx} has an invalid piece identifier. Nothing was written')
        if key not in layout_pieces:
            raise SystemExit(
                f'place #{idx} ({key[0]} piece {key[1]}) is not in this scan\'s sheet/layout.json. Nothing was written'
            )
        p = layout_pieces[key]
        req_nums = ('x_mm', 'y_mm', 'width_mm', 'height_mm', 'um', 'stride')
        if not all(_is_finite_num(p.get(k)) for k in req_nums):
            raise SystemExit(
                f'place #{idx} ({key[0]} piece {key[1]}) has an unusable piece record in sheet/layout.json. Nothing was written'
            )
        px, py = float(p['x_mm']), float(p['y_mm'])
        pw, ph = float(p['width_mm']), float(p['height_mm'])
        p_um, p_stride = float(p['um']), float(p['stride'])
        if pw <= 0 or ph <= 0 or p_um <= 0 or p_stride <= 0:
            raise SystemExit(
                f'place #{idx} ({key[0]} piece {key[1]}) has non-positive dimensions/scale in sheet/layout.json. Nothing was written'
            )
        if 'um' in r and r['um'] is not None:
            if not _is_finite_num(r['um']) or abs(float(r['um']) - p_um * 1000.0) > 0.5:
                raise SystemExit(
                    f'place #{idx} ({key[0]} piece {key[1]}) pixel size does not match sheet/layout.json. Nothing was written'
                )
        bx, by = r.get('x_mm'), r.get('y_mm')
        bw, bh = r.get('width_mm', 20), r.get('height_mm', 20)
        if not all(_is_finite_num(v) for v in (bx, by, bw, bh)) or float(bw) <= 0 or float(bh) <= 0:
            raise SystemExit(f'place #{idx} ({key[0]} piece {key[1]}) has invalid box coordinates or dimensions. Nothing was written')
        bx, by, bw, bh = float(bx), float(by), float(bw), float(bh)
        margin = 2.0 * p_um * p_stride
        tol = margin + 0.5
        cand_x = [px]
        if group_bounds is not None:
            moved = float(round(float(p.get('moved_from_joint_mm') or 0)))
            gkey = (json.dumps(p.get('group')), moved)
            g = group_bounds.get(gkey)
            if g is not None:
                cand_x.append(g['left'] + g['right'] - px - pw)
        fits_y = (by >= py - tol) and (by + bh <= py + ph + tol)
        fits_x = any((bx >= cx - tol) and (bx + bw <= cx + pw + tol) for cx in cand_x)
        if not (fits_x and fits_y):
            raise SystemExit(
                f'place #{idx} ({key[0]} piece {key[1]}) coordinates ({bx:g}, {by:g}, {bw:g}x{bh:g} mm) '
                f'contradict sheet/layout.json piece placement. Nothing was written'
            )


def _load_run_json(run_path: Path) -> dict:
    try:
        info = json.loads(run_path.read_text(encoding='utf-8'))
    except (OSError, ValueError):
        raise SystemExit(f'cannot read {run_path.name}; provenance metadata is unreadable. Nothing was written')
    if not isinstance(info, dict):
        raise SystemExit(f'{run_path.name} is not a valid JSON object. Nothing was written')
    if info.get('tool') != 'second-look' or info.get('mode') != 'herculex':
        raise SystemExit(f'{run_path.name} is not a Second Look herculex run record. Nothing was written')
    scroll = info.get('scroll')
    scan = info.get('scan')
    files = info.get('files')
    if not isinstance(scroll, str) or not scroll or not isinstance(scan, str) or not scan:
        raise SystemExit(f'{run_path.name} is missing scroll/scan metadata. Nothing was written')
    if not isinstance(files, dict) or not files:
        raise SystemExit(f'{run_path.name} is missing recorded file digests. Nothing was written')
    return info


def _verify_run_identity(info: dict, want_scan: str, layout_sha256, allow_unverified_layout: bool) -> bool:
    run_scan = f"level/{info['scroll']}/{info['scan']}"
    if run_scan != want_scan:
        raise SystemExit(
            f'that result was produced for {run_scan}, but the scan folder is {want_scan}. Nothing was written'
        )
    if 'layout_sha256' in info:
        recorded_layout = info['layout_sha256']
        if not _is_hex64(recorded_layout):
            raise SystemExit('run.json has a malformed layout_sha256 fingerprint. Nothing was written')
        if layout_sha256 is None:
            raise SystemExit(
                'scan folder has no sheet/layout.json to verify the layout_sha256 recorded in run.json. Nothing was written'
            )
        if recorded_layout.lower() != layout_sha256.lower():
            raise SystemExit(
                f'layout mismatch for {want_scan}: sheet/layout.json changed or belongs to a different scan with the same name. Nothing was written'
            )
        return True
    if not allow_unverified_layout:
        raise SystemExit(
            f'run.json for {want_scan} is an older record without a layout_sha256 fingerprint, so an unchanged layout cannot be verified. '
            'Re-run second_look.py, or pass --allow-unverified-layout after confirming the scan layout is unchanged. Nothing was written'
        )
    return False


def _row_place_key(r: dict):
    return (
        r.get('unit'),
        None if r.get('piece') is None else int(r['piece']),
        round(float(r['x_mm']), 4),
        round(float(r['y_mm']), 4),
        round(float(r.get('width_mm', 20)), 4),
        round(float(r.get('height_mm', 20)), 4),
        r.get('picture_x'),
        r.get('picture_y'),
        r.get('picture_side'),
        r.get('shape'),
    )


def _values_match(a, b) -> bool:
    if a is None or b is None:
        return a is b
    if isinstance(a, bool) or isinstance(b, bool):
        return a is b
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return abs(float(a) - float(b)) <= 1e-9
    return a == b


def _classify_input(data: dict) -> tuple[str, bool]:
    tool = data.get('tool')
    marked = (tool == 'second-look-review') or (data.get('private_shortlist') is True)
    if marked:
        if 'normal' in data or 'summary' in data:
            raise SystemExit('This file mixes a shortlist with a full result. Export a new shortlist. Nothing was written')
        if tool == 'second-look-review' and data.get('private_shortlist') is not True:
            raise SystemExit('malformed second-look-review export: private_shortlist must be true. Nothing was written')
        practice = data.get('practice', False)
        if not isinstance(practice, bool):
            raise SystemExit('malformed shortlist export: practice must be a boolean. Nothing was written')
        return 'marked_shortlist', practice
    if 'normal' in data or 'summary' in data:
        return 'full_result', False
    return 'legacy_subset', False


def _verify_shortlist_row_fields(idx: int, sr: dict, orig: dict, strict_reader_export: bool):
    if strict_reader_export:
        for req in ('unit', 'piece', 'width_mm', 'height_mm', 'picture_x', 'picture_y', 'picture_side', 'mirrored', 'upside_down'):
            if req not in sr:
                raise SystemExit(f'shortlist place #{idx} is missing required field "{req}". Nothing was written')
    if 'why' not in sr or not isinstance(sr['why'], str):
        raise SystemExit(f'shortlist place #{idx} is missing skip reason ("why"). Nothing was written')
    if sr['why'] != str(orig.get('why') or ''):
        raise SystemExit(
            f'shortlist place #{idx} has a different or missing skip reason compared to the source run. Nothing was written'
        )
    if 'warning' not in sr or not isinstance(sr['warning'], str):
        raise SystemExit(f'shortlist place #{idx} is missing warning field ("warning"). Nothing was written')
    if sr['warning'] != str(orig.get('warning') or ''):
        raise SystemExit(
            f'shortlist place #{idx} has a different or missing warning compared to the source run. Nothing was written'
        )
    if not _values_match(float(sr.get('width_mm', 20)), float(orig.get('width_mm', 20))) or \
       not _values_match(float(sr.get('height_mm', 20)), float(orig.get('height_mm', 20))):
        raise SystemExit(
            f'shortlist place #{idx} dimensions do not match the source run. Nothing was written'
        )
    for field in ('share', 'here', 'other', 'written', 'scrambled', 'mirrored', 'upside_down',
                  'picture_w', 'picture_h', 'checks', 'normal', 'um'):
        if field in sr and not _values_match(sr[field], orig.get(field)):
            raise SystemExit(
                f'shortlist place #{idx} field "{field}" does not match the source run. Nothing was written'
            )


def _verify_shortlist_subset(shortlist_places: list, source_places: list, strict_reader_export: bool = False):
    by_key = {}
    for oi, orig in enumerate(source_places):
        by_key.setdefault(_row_place_key(orig), []).append((oi, orig))
    used_indices = set()
    for idx, sr in enumerate(shortlist_places, 1):
        if not isinstance(sr, dict) or 'x_mm' not in sr or 'y_mm' not in sr:
            raise SystemExit(f'shortlist place #{idx} is missing coordinates. Nothing was written')
        if 'original_rank' in sr:
            rank = sr['original_rank']
            if isinstance(rank, bool) or not isinstance(rank, int) or rank < 1 or rank > len(source_places):
                raise SystemExit(
                    f'shortlist place #{idx} has invalid original_rank {rank!r} (expected 1..{len(source_places)}). Nothing was written'
                )
            oi = rank - 1
            if oi in used_indices:
                raise SystemExit(
                    f'shortlist place #{idx} duplicates source rank #{rank}. Nothing was written'
                )
            orig = source_places[oi]
            if _row_place_key(sr) != _row_place_key(orig):
                raise SystemExit(
                    f'shortlist place #{idx} does not match source run rank #{rank}. Nothing was written'
                )
            _verify_shortlist_row_fields(idx, sr, orig, strict_reader_export)
            used_indices.add(oi)
            continue

        key = _row_place_key(sr)
        candidates = by_key.get(key)
        if not candidates:
            raise SystemExit(
                f'shortlist place #{idx} does not match any place in the source run\'s second-look.json. Nothing was written'
            )
        matched = None
        for oi, orig in candidates:
            if oi in used_indices:
                continue
            _verify_shortlist_row_fields(idx, sr, orig, strict_reader_export)
            matched = oi
            break
        if matched is None:
            raise SystemExit(
                f'shortlist place #{idx} duplicates a place already used from the source run. Nothing was written'
            )
        used_indices.add(matched)


def _verify_provenance(found: Path, found_bytes: bytes, data: dict, places: list, want_scan: str,
                       layout_sha256, layout_pieces, group_bounds, layout_err,
                       source_run: Path | None, allow_unverified_layout: bool, allow_unbound: bool) -> str:
    found_digest = _sha256_bytes(found_bytes)
    input_kind, is_practice = _classify_input(data)

    if input_kind == 'marked_shortlist' and source_run is None:
        raise SystemExit(
            'marked shortlist exports (second-look-review / private_shortlist) always require --source-run PATH '
            'to verify against their source run, even with --allow-unbound. Nothing was written'
        )

    if source_run is not None:
        run_path = (source_run / 'run.json') if source_run.is_dir() else source_run
        if not run_path.is_file():
            raise SystemExit(f'cannot find source run record {run_path}. Nothing was written')
        info = _load_run_json(run_path)
        layout_verified = _verify_run_identity(info, want_scan, layout_sha256, allow_unverified_layout)
        src_digest_expected = info['files'].get('second-look.json')
        if not _is_hex64(src_digest_expected):
            raise SystemExit('source run.json has no valid digest for second-look.json. Nothing was written')
        src_results = run_path.parent / 'second-look.json'
        if not src_results.is_file():
            raise SystemExit('source second-look.json is missing next to the source run.json. Nothing was written')
        src_bytes = src_results.read_bytes()
        if _sha256_bytes(src_bytes) != src_digest_expected.lower():
            raise SystemExit('source second-look.json does not match the digest recorded in run.json. Nothing was written')
        if found_digest == src_digest_expected.lower():
            _check_pieces_in_layout(places, layout_pieces, group_bounds, layout_err)
            return (f'Verified run ({want_scan})' if layout_verified
                    else f'Old run ({want_scan}; layout unverified)')
        if input_kind == 'full_result':
            raise SystemExit(
                f'{found.name} carries full result data (normal/summary) whose digest does not match the source run\'s '
                'second-look.json; an edited full result cannot be accepted as a verified shortlist. Nothing was written'
            )
        try:
            src_data = json.loads(src_bytes.decode('utf-8'))
        except (UnicodeDecodeError, ValueError):
            raise SystemExit('source second-look.json could not be parsed. Nothing was written')
        src_places = src_data.get('second_look', [])
        _verify_shortlist_subset(places, src_places, strict_reader_export=(input_kind == 'marked_shortlist'))
        _check_pieces_in_layout(places, layout_pieces, group_bounds, layout_err)
        if input_kind == 'marked_shortlist':
            kind_label = 'practice shortlist' if is_practice else 'shortlist'
            if layout_verified:
                return f'Verified {kind_label} ({len(places)} of {len(src_places)}; {want_scan})'
            return f'{kind_label.capitalize()} ({len(places)} of {len(src_places)}; {want_scan}; layout unverified)'
        if layout_verified:
            return f'Verified shortlist (legacy subset; {len(places)} of {len(src_places)}; {want_scan})'
        return f'Shortlist (legacy subset; {len(places)} of {len(src_places)}; {want_scan}; layout unverified)'

    sibling_run = found.parent / 'run.json'
    if sibling_run.exists():
        info = _load_run_json(sibling_run)
        recorded = info['files'].get(found.name)
        if recorded is None:
            raise SystemExit(
                f'{found.name} is not recorded in {sibling_run.name}. '
                'If this is a shortlist export, pass --source-run PATH to verify it against its source run. Nothing was written'
            )
        if not _is_hex64(recorded):
            raise SystemExit(f'{sibling_run.name} has a malformed digest for {found.name}. Nothing was written')
        if found_digest != recorded.lower():
            raise SystemExit(
                f'{found.name} does not match the digest recorded in {sibling_run.name} (result file was modified or tampered with). Nothing was written'
            )
        layout_verified = _verify_run_identity(info, want_scan, layout_sha256, allow_unverified_layout)
        _check_pieces_in_layout(places, layout_pieces, group_bounds, layout_err)
        return (f'Verified run ({want_scan})' if layout_verified
                else f'Old run ({want_scan}; layout unverified)')

    if not allow_unbound:
        raise SystemExit(
            f'no run.json next to {found.name}; provenance cannot be verified. '
            'Re-run second_look.py, pass --source-run PATH for a shortlist or relocated result, '
            'or pass --allow-unbound for an old unbound file. Nothing was written'
        )
    _check_pieces_in_layout(places, layout_pieces, group_bounds, layout_err)
    return f'Unverified provenance (unbound file; {want_scan})'


def _published_placements(places, page, source, level):
    """A page-specific list takes precedence over the full scan. Group extents can hide holes."""
    names = ('placed.json', 'placed-taught.json')
    local = any((source / n).exists() for n in names)
    folder = source if local else level / 'sheet'
    layers = page.get('layers') or []
    if not isinstance(layers, list) or any(not isinstance(x, dict) for x in layers):
        raise SystemExit('Cannot identify the layers on this page. Rebuild the page. Nothing was written')
    taught = any(str(layer.get('path', '')).rstrip('/').split('/')[-1] in ('taught', 'taught-scan')
                 for layer in layers)
    preferred = 'placed-taught.json' if taught else 'placed.json'
    path = folder / preferred
    if not path.exists():
        if local:
            raise SystemExit(f'This partial page lacks {preferred}. Rebuild the page. Nothing was written')
        return False
    try:
        records = json.loads(path.read_text(encoding='utf-8'))['pieces']
        if not isinstance(records, list) or not records:
            raise ValueError
        index, groups = {}, set()
        for piece in records:
            if not isinstance(piece, dict) or isinstance(piece.get('piece'), bool):
                raise ValueError
            key = (str(piece['unit']), int(piece['piece']))
            if key in index:
                raise ValueError
            index[key] = piece
            g = piece.get('group')
            groups.add((json.dumps(int(g) if isinstance(g, bool) else g, sort_keys=True),
                        round(float(piece.get('moved_from_joint_mm') or 0))))
    except (OSError, ValueError, TypeError, KeyError, OverflowError):
        raise SystemExit(f'Cannot verify the published pieces in {preferred}. Rebuild the page. Nothing was written')
    # These coordinates already reflect the published orientation. Never mirror a second time.
    for idx, row in enumerate(places, 1):
        try:
            _check_pieces_in_layout([row], index, None)
        except SystemExit:
            raise SystemExit(
                f"place #{idx} ({row.get('unit')} piece {row.get('piece')}) is missing from or "
                f"disagrees with {preferred}. Rebuild the full page in HerculeX. Nothing was written"
            ) from None
    nav = page.get('places')
    if not isinstance(nav, list) or len(nav) != 200 or len(groups) <= 200:
        return False
    # Only treat the navigation list as truncated if the display can show every target.
    shelves = page.get('shelves')
    if not isinstance(shelves, list) or not shelves:
        return False
    for row in places:
        cx = row['x_mm'] + row.get('width_mm', 20) / 2
        cy = row['y_mm'] + row.get('height_mm', 20) / 2
        if not any(isinstance(s, dict) and all(_is_finite_num(s.get(k)) for k in ('x','w','h'))
                   and s['x'] <= cx < s['x'] + s['w'] and 0 <= cy < s['h'] for s in shelves):
            return False
    return True


def _check_page_coverage(places: list, page: dict, truncated=False) -> str:
    """Compare source boxes in unfolded mm against reliable M.places coverage.
    Never confuses M.area or raw M.shelves width with unfolded horizontal extent,
    never silently drops a bad row, and never claims tile pixel freshness is verified."""
    if 'places' not in page or page['places'] is None:
        return 'page coverage unverified (no M.places); tile freshness unverified'
    raw_places = page['places']
    if not isinstance(raw_places, list):
        raise SystemExit('page metadata M.places is malformed; coverage cannot be verified. Nothing was written')
    if not raw_places:
        raise SystemExit(
            'that page has an empty M.places list (no covered area). '
            'Republish the full scan page in HerculeX before generating a Second Look companion page. Nothing was written'
        )
    rects = []
    for rp in raw_places:
        if isinstance(rp, dict) and all(_is_finite_num(rp.get(k)) for k in ('x', 'y', 'w', 'h')):
            px, py, pw, ph = float(rp['x']), float(rp['y']), float(rp['w']), float(rp['h'])
            if pw > 0 and ph > 0:
                rects.append((px, py, px + pw, py + ph))
    if not rects:
        return 'page coverage unverified (no usable {x,y,w,h} in M.places); tile freshness unverified'

    min_x = min(r[0] for r in rects)
    max_x = max(r[2] for r in rects)
    min_y = min(r[1] for r in rects)
    max_y = max(r[3] for r in rects)
    eps = 1e-6
    for idx, r in enumerate(places, 1):
        bx = float(r['x_mm'])
        by = float(r['y_mm'])
        bw = float(r.get('width_mm', 20))
        bh = float(r.get('height_mm', 20))
        bx2, by2 = bx + bw, by + bh
        overlaps = any(
            bx < px2 - eps and px < bx2 - eps and by < py2 - eps and py < by2 - eps
            for px, py, px2, py2 in rects
        )
        if not overlaps and not truncated:
            who = f"{r.get('unit', '?')} piece {r.get('piece', '?')}"
            raise SystemExit(
                f'place #{idx} ({who}, unfolded box x={bx:g}..{bx2:g} mm, y={by:g}..{by2:g} mm) '
                f'is disjoint from this page\'s M.places coverage (x={min_x:g}..{max_x:g} mm, y={min_y:g}..{max_y:g} mm). '
                'This page may have been published for only part of the scan or an older layout; '
                'republish the full scan page in HerculeX (and re-run second_look.py if the scan layout changed). Nothing was written'
            )
    if truncated:
        return 'Placement checked. Navigation limited. Tiles and freshness unverified'
    return 'Group bounds checked. Tiles and freshness unverified'


def _build_box(r: dict) -> dict:
    box = dict(
        x=r['x_mm'],
        y=r['y_mm'],
        w=r.get('width_mm', 20),
        h=r.get('height_mm', 20),
    )
    for k in ('shape', 'why', 'warning'):
        val = r.get(k)
        if isinstance(val, str) and val:
            box[k] = val
    return box


def _format_place_meta(r: dict) -> str:
    parts = []
    if 'piece' in r and r['piece'] is not None:
        parts.append(f"piece {r['piece']}")
    parts.append(f"({r['x_mm']}, {r['y_mm']}) mm")
    parts.append(f"{r.get('width_mm', 20)}×{r.get('height_mm', 20)} mm")
    if r.get('shape'):
        parts.append(str(r['shape']))
    return ' · '.join(parts)


def _render_legend_html(places: list, provenance_label: str) -> str:
    esc = lambda s: html_lib.escape(str(s), quote=True)
    items = []
    for idx, r in enumerate(places):
        num = idx + 1
        meta_text = esc(_format_place_meta(r))
        why_val = r.get('why')
        warn_val = r.get('warning')
        why_html = (
            f'<div class="sl-why"><span class="sl-label">Why skipped:</span> {esc(why_val)}</div>'
            if isinstance(why_val, str) and why_val else ''
        )
        warn_html = (
            f'<div class="sl-warning" role="note"><span class="sl-label">Warning:</span> {esc(warn_val)}</div>'
            if isinstance(warn_val, str) and warn_val else ''
        )
        items.append(
            f'<li class="sl-item" data-place-index="{idx}" tabindex="0">'
            f'<div class="sl-head"><span class="sl-num">#{num}</span> <span class="sl-meta">{meta_text}</span></div>'
            f'{why_html}{warn_html}'
            f'</li>'
        )
    count_label = f'{len(places)} {"place" if len(places) == 1 else "places"}'
    init_status = f'No place selected yet — {count_label}'
    return (
        '\n<!-- second-look-legend -->\n'
        '<style id="second-look-legend-style">\n'
        '#second-look-legend{position:fixed;right:12px;bottom:12px;z-index:9999;width:min(420px,calc(100vw - 24px));'
        'max-height:48vh;display:flex;flex-direction:column;background:#16181d;color:#f3f4f6;'
        'border:1px solid #3a404c;border-radius:8px;box-shadow:0 8px 24px rgba(0,0,0,.45);'
        'font:13px/1.45 -apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,sans-serif;}\n'
        '#second-look-legend .sl-bar{display:flex;align-items:center;justify-content:space-between;gap:8px;'
        'padding:8px 10px;border-bottom:1px solid #2b303b;background:#1e222a;border-radius:8px 8px 0 0;flex:0 0 auto;}\n'
        '#second-look-legend .sl-title{font-weight:600;font-size:13px;}\n'
        '#second-look-legend .sl-prov{display:block;font-size:11px;color:#b8c0cc;font-weight:400;}\n'
        '#second-look-legend button{background:#2c3240;color:#f3f4f6;border:1px solid #4b5565;border-radius:4px;'
        'padding:3px 8px;font:inherit;font-size:12px;cursor:pointer;flex:0 0 auto;}\n'
        '#second-look-legend button:focus-visible,#second-look-legend .sl-item:focus-visible{outline:2px solid #fbbf24;outline-offset:1px;}\n'
        '#second-look-active{padding:6px 10px;font-size:12px;background:#12151a;border-bottom:1px solid #2b303b;'
        'color:#e5e7eb;max-height:18vh;overflow-y:auto;overflow-wrap:anywhere;word-break:break-word;flex:0 1 auto;}\n'
        '#second-look-active .sl-active-pos{font-weight:600;color:#f3f4f6;}\n'
        '#second-look-active .sl-active-why{margin-top:2px;color:#e5e7eb;}\n'
        '#second-look-active .sl-active-warning{margin-top:4px;padding:4px 6px;border-left:3px solid #f59e0b;'
        'background:#2b2112;color:#fde68a;border-radius:0 4px 4px 0;}\n'
        '#second-look-active .sl-active-status{color:#cbd5e1;}\n'
        '#second-look-legend-list{list-style:none;margin:0;padding:6px;overflow:auto;display:flex;flex-direction:column;gap:6px;min-height:0;flex:1 1 auto;}\n'
        '#second-look-legend-list[hidden]{display:none;}\n'
        '#second-look-legend .sl-item{padding:7px 8px;border:1px solid #2d3340;border-radius:6px;background:#1b1f27;cursor:pointer;}\n'
        '#second-look-legend.sl-static .sl-item{cursor:default;}\n'
        '#second-look-legend .sl-item.sl-current{border-color:#f59e0b;background:#242016;}\n'
        '#second-look-legend .sl-head{display:flex;flex-wrap:wrap;gap:6px;align-items:baseline;}\n'
        '#second-look-legend .sl-num{font-weight:700;color:#fbbf24;}\n'
        '#second-look-legend .sl-meta{color:#d1d5db;font-size:12px;}\n'
        '#second-look-legend .sl-why{margin-top:3px;color:#f3f4f6;}\n'
        '#second-look-legend .sl-warning{margin-top:4px;padding:4px 6px;border-left:3px solid #f59e0b;'
        'background:#2b2112;color:#fde68a;border-radius:0 4px 4px 0;}\n'
        '#second-look-legend .sl-label{font-weight:600;}\n'
        '@media (max-width: 640px){\n'
        '  #second-look-legend{left:8px;right:8px;bottom:8px;width:auto;max-height:30vh;}\n'
        '  #second-look-legend.sl-expanded{max-height:54vh;}\n'
        '  #second-look-legend .sl-bar{padding:6px 8px;}\n'
        '  #second-look-active{max-height:20vh;padding:5px 8px;}\n'
        '}\n'
        '@media(min-width:641px) and (min-height:540px){\n'
        '  #second-look-active{flex-shrink:0;max-height:max(110px,18vh);}\n'
        '}\n'
        '@media(max-width:640px){\n'
        '  #second-look-legend .sl-bar{padding:3px 6px;line-height:1.2;}\n'
        '  #second-look-legend .sl-prov{overflow-wrap:anywhere;line-height:1.15;}\n'
        '  #second-look-active{padding:4px 6px;line-height:1.25;max-height:23vh;}\n'
        '  #second-look-legend.sl-expanded #second-look-active{flex-shrink:0;}\n'
        '  #second-look-legend:not(.sl-expanded) .sl-active-pos{font-weight:500;}\n'
        '  #second-look-active .sl-active-warning{padding:2px 4px;margin-top:2px;}\n'
        '}\n'
        '</style>\n'
        '<aside id="second-look-legend" role="region" data-sl-state="uninitialized" aria-label="Second Look places, skip reasons and warnings">\n'
        '<div class="sl-bar">'
        f'<div><span class="sl-title">Second Look ({count_label})</span>'
        f'<span class="sl-prov">{esc(provenance_label)}</span></div>'
        '<button type="button" id="second-look-toggle" aria-expanded="true" aria-controls="second-look-legend-list">Hide</button>'
        '</div>\n'
        f'<div id="second-look-active" aria-live="polite"><div class="sl-active-status">{esc(init_status)}</div></div>\n'
        f'<ol id="second-look-legend-list">{"".join(items)}</ol>\n'
        '</aside>\n'
        '<script id="second-look-legend-script">\n'
        '(function(){\n'
        '  var legend = document.getElementById("second-look-legend");\n'
        '  var list = document.getElementById("second-look-legend-list");\n'
        '  var btn = document.getElementById("second-look-toggle");\n'
        '  var active = document.getElementById("second-look-active");\n'
        '  if (!legend || !list || !btn || !active) return;\n'
        '  var items = Array.prototype.slice.call(list.querySelectorAll(".sl-item"));\n'
        '  function setExpanded(open) {\n'
        '    btn.setAttribute("aria-expanded", String(open));\n'
        '    btn.textContent = open ? "Hide" : "Show";\n'
        '    list.hidden = !open;\n'
        '    legend.classList.toggle("sl-expanded", open);\n'
        '  }\n'
        '  var isNarrow = (typeof window.matchMedia === "function" && window.matchMedia("(max-width: 640px)").matches) || window.innerWidth <= 640;\n'
        '  setExpanded(!isNarrow);\n'
        '  window.addEventListener("resize", function(){\n'
        '    var narrow = window.innerWidth <= 640;\n'
        '    if (narrow !== isNarrow) setExpanded(!narrow);\n'
        '    isNarrow = narrow;\n'
        '  });\n'
        '  btn.addEventListener("click", function() {\n'
        '    var open = btn.getAttribute("aria-expanded") === "true";\n'
        '    setExpanded(!open);\n'
        '  });\n'
        '  function clearSelection() {\n'
        '    legend.removeAttribute("data-sl-index");\n'
        '    items.forEach(function(el) {\n'
        '      el.classList.remove("sl-current");\n'
        '      el.removeAttribute("aria-current");\n'
        '    });\n'
        '  }\n'
        '  function setStatus(state, msg) {\n'
        '    clearSelection();\n'
        '    legend.setAttribute("data-sl-state", state);\n'
        '    active.textContent = "";\n'
        '    var d = document.createElement("div");\n'
        '    d.className = "sl-active-status";\n'
        '    d.textContent = msg;\n'
        '    active.appendChild(d);\n'
        '  }\n'
        '  function setSelected(idx) {\n'
        '    if (idx < 0 || idx >= items.length) return;\n'
        '    legend.setAttribute("data-sl-state", "selected");\n'
        '    legend.setAttribute("data-sl-index", String(idx));\n'
        '    items.forEach(function(el, i) {\n'
        '      if (i === idx) { el.classList.add("sl-current"); el.setAttribute("aria-current", "step"); }\n'
        '      else { el.classList.remove("sl-current"); el.removeAttribute("aria-current"); }\n'
        '    });\n'
        '    var cur = items[idx];\n'
        '    active.textContent = "";\n'
        '    var pos = document.createElement("div");\n'
        '    pos.className = "sl-active-pos";\n'
        '    var meta = cur.querySelector(".sl-meta");\n'
        '    pos.textContent = "Place " + (idx + 1) + " of " + items.length + (meta ? " — " + meta.textContent : "");\n'
        '    active.appendChild(pos);\n'
        '    var why = cur.querySelector(".sl-why");\n'
        '    if (why) {\n'
        '      var wEl = document.createElement("div");\n'
        '      wEl.className = "sl-active-why";\n'
        '      wEl.textContent = why.textContent;\n'
        '      active.appendChild(wEl);\n'
        '    }\n'
        '    var warn = cur.querySelector(".sl-warning");\n'
        '    if (warn) {\n'
        '      var wnEl = document.createElement("div");\n'
        '      wnEl.className = "sl-active-warning";\n'
        '      wnEl.setAttribute("role", "note");\n'
        '      wnEl.textContent = warn.textContent;\n'
        '      active.appendChild(wnEl);\n'
        '    }\n'
        '    if (!list.hidden && cur.scrollIntoView) { cur.scrollIntoView({block: "nearest"}); }\n'
        '  }\n'
        '  var regionEl = document.getElementById("region");\n'
        '  var hasViewerGo = !!(window.viewer && typeof window.viewer.go === "function");\n'
        '  if (!regionEl || !hasViewerGo) {\n'
        '    legend.classList.add("sl-static");\n'
        '    items.forEach(function(el) { el.removeAttribute("tabindex"); });\n'
        '    setStatus("static", "Static list (viewer controls unavailable) — " + items.length + (items.length === 1 ? " place" : " places"));\n'
        '    return;\n'
        '  }\n'
        '  var hasSeenSelection = false;\n'
        '  function syncFromRegion() {\n'
        '    var raw = (regionEl.textContent || "").trim();\n'
        '    if (!raw) {\n'
        '      if (!hasSeenSelection) {\n'
        '        setStatus("uninitialized", "No place selected yet (overview) — press N or choose a place");\n'
        '      } else {\n'
        '        setStatus("overview", "Overview (no box selected) — press N or choose a place");\n'
        '      }\n'
        '      return;\n'
        '    }\n'
        '    var m = raw.match(/^(\\d+)\\s*\\/\\s*(\\d+)$/);\n'
        '    if (m) {\n'
        '      var num = parseInt(m[1], 10);\n'
        '      var total = parseInt(m[2], 10);\n'
        '      hasSeenSelection = true;\n'
        '      if (total === items.length && num >= 1 && num <= items.length) {\n'
        '        setSelected(num - 1);\n'
        '      } else {\n'
        '        setStatus("unknown", "Viewer state unknown (" + raw + ") — Second Look selection inactive");\n'
        '      }\n'
        '      return;\n'
        '    }\n'
        '    hasSeenSelection = true;\n'
        '    if (/^suggested\\s+\\d+\\s*\\/\\s*\\d+$/i.test(raw)) {\n'
        '      setStatus("other-list", "Viewing another list (" + raw + ") — Second Look selection inactive");\n'
        '      return;\n'
        '    }\n'
        '    setStatus("unknown", "Viewer state unknown (" + raw + ") — Second Look selection inactive");\n'
        '  }\n'
        '  items.forEach(function(el, i) {\n'
        '    el.addEventListener("click", function() {\n'
        '      if (window.viewer && typeof window.viewer.go === "function") window.viewer.go(i);\n'
        '    });\n'
        '    el.addEventListener("keydown", function(e) {\n'
        '      if (e.key === "Enter" || e.key === " ") {\n'
        '        e.preventDefault();\n'
        '        e.stopPropagation();\n'
        '        if (window.viewer && typeof window.viewer.go === "function") window.viewer.go(i);\n'
        '      }\n'
        '    });\n'
        '  });\n'
        '  if (typeof MutationObserver !== "undefined") {\n'
        '    var obs = new MutationObserver(syncFromRegion);\n'
        '    obs.observe(regionEl, { childList: true, characterData: true, subtree: true });\n'
        '  }\n'
        '  syncFromRegion();\n'
        '  if (typeof requestAnimationFrame === "function") {\n'
        '    requestAnimationFrame(syncFromRegion);\n'
        '  }\n'
        '})();\n'
        '</script>\n'
    )


def _inject_legend(html_text: str, legend_html: str) -> str:
    match = re.search(r'</body\s*>', html_text, flags=re.IGNORECASE)
    if match:
        pos = match.start()
        return html_text[:pos] + legend_html + html_text[pos:]
    return html_text + legend_html


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('level', type=Path, help='HerculeX scan folder: .../unwrapping/level/SCROLL/SCAN')
    ap.add_argument('found', type=Path, help='second-look.json (or shortlist JSON with --source-run)')
    ap.add_argument('shown', type=Path, help='published HerculeX sheet page folder: OUTPUTS/website/sheets/NAME')
    ap.add_argument('--source-run', type=Path, default=None,
                    help='path to the original run.json (or its folder) to verify a shortlist export or relocated result')
    ap.add_argument('--allow-unverified-layout', action='store_true',
                    help='explicitly accept an older run.json that has valid scroll/scan/digest but lacks layout_sha256')
    ap.add_argument('--allow-unbound', action='store_true',
                    help='explicitly accept an old unbound second-look.json with no run.json (refused if a run.json exists or any mismatch is found)')
    args = ap.parse_args()

    level = args.level.resolve()
    found = args.found
    shown = args.shown.absolute()
    shown = shown.parent.resolve() / shown.name
    source = shown.resolve()

    try:
        found_bytes = found.read_bytes()
        data = json.loads(found_bytes.decode('utf-8'))
    except (OSError, UnicodeDecodeError, ValueError):
        raise SystemExit(f'cannot read {found}. Give the second-look.json that second_look.py wrote')

    if not isinstance(data, dict) or not isinstance(data.get('second_look'), list):
        raise SystemExit('Expected a result with a list of places. Nothing was written')
    places = data['second_look']
    for idx, row in enumerate(places, 1):
        if not isinstance(row, dict):
            raise SystemExit(f'Invalid place #{idx}. Nothing was written')
        if type(row.get('piece')) is not int or not isinstance(row.get('unit'), str):
            raise SystemExit(f'Invalid unit or piece number at place #{idx}. Nothing was written')
        for field in ('x_mm', 'y_mm', 'width_mm', 'height_mm'):
            if field not in row and field in ('width_mm', 'height_mm'):
                continue
            if not _is_finite_num(row.get(field)):
                raise SystemExit(f'Invalid {field} at place #{idx}. Nothing was written')
        for field in ('picture_x', 'picture_y', 'picture_side'):
            if field in row and type(row[field]) is not int:
                raise SystemExit(f'Invalid {field} at place #{idx}. Nothing was written')
        if 'shape' in row and not isinstance(row['shape'], str):
            raise SystemExit(f'Invalid shape at place #{idx}. Nothing was written')
    if data.get('mode') != 'herculex':
        raise SystemExit('this needs a result from "second_look.py herculex"')
    if not places:
        raise SystemExit('Second Look found no extra places')
    if shown.parent.name != 'sheets':
        raise SystemExit('give a page folder directly inside OUTPUTS/website/sheets')
    if not (source / 'index.html').exists():
        raise SystemExit(f'no index.html in {source}. Publish the scan in HerculeX first')

    html_text = (source / 'index.html').read_text(encoding='utf-8')
    a = html_text.find(START) + len(START)
    b = html_text.find(END, a)
    if a < len(START) or b < 0:
        raise SystemExit('this page is not laid out the way this script expects (HerculeX may have changed). Nothing was written')

    page = json.loads(html_text[a:b])
    want = f'level/{level.parent.name}/{level.name}'
    if page.get('scan') != want:
        raise SystemExit(f'that page shows {page.get("scan")}, but the scan folder is {want}. Nothing was written')

    layout_sha256, layout_pieces, group_bounds, layout_err = _load_layout(level)
    provenance_label = _verify_provenance(
        found=found,
        found_bytes=found_bytes,
        data=data,
        places=places,
        want_scan=want,
        layout_sha256=layout_sha256,
        layout_pieces=layout_pieces,
        group_bounds=group_bounds,
        layout_err=layout_err,
        source_run=args.source_run,
        allow_unverified_layout=args.allow_unverified_layout,
        allow_unbound=args.allow_unbound,
    )
    truncated = _published_placements(places, page, source, level)
    coverage_note = _check_page_coverage(places, page, truncated)
    provenance_label = f'{provenance_label} · {coverage_note}'

    page['boxes'] = [_build_box(r) for r in places]   # N and P follow these, best first
    for layer in page['layers']:
        if not layer['path'].startswith(('/', '../')):
            layer['path'] = f'../{shown.name}/{layer["path"]}'       # reuse the pictures already made
    page['title'] += ' · second look'

    new = source.with_name(source.name + '-second-look')
    out = new / 'index.html'
    link = shown.with_name(shown.name + '-second-look')
    if link != new and (link.exists() or link.is_symlink()) and not (link.is_symlink() and link.resolve() == new.resolve()):
        raise SystemExit(f'{link} already exists and was not made by this script. Nothing was written')
    if new.exists() and not (new / NOTE).exists():
        raise SystemExit(f'{new} already exists and was not made by this script. Nothing was written')

    text = json.dumps(page, ensure_ascii=False, separators=(',', ':')).replace('</', '<\\/')
    rendered = html_text[:a] + text + html_text[b:]
    rendered = _inject_legend(rendered, _render_legend_html(places, provenance_label))
    # Stage on the destination filesystem. A failed render or interrupted
    # write must never replace a working page with an incomplete one.
    if new.is_symlink() or (new / NOTE).is_symlink() or out.is_symlink():
        raise SystemExit('Unexpected link inside the companion output. Nothing was written')
    try:
        with tempfile.TemporaryDirectory(prefix='.second-look-', dir=new.parent) as temp:
            staged = Path(temp) / 'page'
            staged.mkdir()
            (staged / 'index.html').write_text(rendered, encoding='utf-8')
            if new.exists():
                if not (new / NOTE).is_file():
                    raise SystemExit(f'{new} already exists and was not made by this script. Nothing was written')
                (staged / 'index.html').replace(out)
            else:
                (staged / NOTE).write_text(
                    'This page was made by second-look viewer_page.py. Running it again replaces index.html.\n',
                    encoding='utf-8',
                )
                staged.rename(new)
    except OSError as error:
        raise SystemExit(f'Could not save the companion page: {error}. Check the destination and retry.') from error
    if link != new and not link.is_symlink():
        try:
            link.symlink_to(new)
        except OSError as error:
            raise SystemExit(f'Page saved at {out}, but its viewer link failed: {error}. Check the link and retry.') from error

    shapes = sorted({f"{r.get('width_mm', 20)}x{r.get('height_mm', 20)} mm" for r in places})
    print(f'wrote {out}: {len(places)} places ({", ".join(shapes)}). Open /sheets/{link.name}/index.html on HerculeX\'s server and press N/P to jump through each crop')


if __name__ == '__main__':
    main()
