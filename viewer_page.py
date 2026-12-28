#!/usr/bin/env python3
# Copyright (c) 2026 Matthew Gonzalez. MIT License, see LICENSE.
"""Show Second Look's extra places in HerculeX's own viewer, on a new page of their own. Run second_look.py herculex first.
  viewer_page.py SCAN_FOLDER second-look.json SHEET_PAGE_FOLDER
SHEET_PAGE_FOLDER is the page HerculeX published for this scan: OUTPUTS/website/sheets/NAME.
It writes only a new page, NAME-second-look (index.html and a one line note saying this script made it). When NAME is a link,
as "./run.sh unwrap" makes it, the new page sits beside the real one and gets a link of its own next to NAME. HerculeX's
pages, its own list and your marks are not changed. Then start HerculeX's server and open
http://localhost:8765/sheets/NAME-second-look/index.html. Press N and P to step through the places. HerculeX keeps the marks
you draw there: with your other marks on this scan if NAME is a plain folder, in a record of their own if NAME is a link."""
import json, sys
from pathlib import Path

START, END, NOTE = 'const M = ', ',\n            TOP = 32,', 'made-by-second-look.txt'


def main():
    if len(sys.argv) != 4: raise SystemExit(__doc__)
    level, found, shown = map(Path, sys.argv[1:]); level = level.resolve(); shown = shown.absolute(); shown = shown.parent.resolve() / shown.name; source = shown.resolve()
    try: data = json.loads(found.read_text())
    except (OSError, ValueError): raise SystemExit(f'cannot read {found}. Give the second-look.json that second_look.py wrote')
    places = data.get('second_look', [])
    if data.get('mode') != 'herculex': raise SystemExit('this needs a result from "second_look.py herculex"')
    if not places: raise SystemExit('Second Look found no extra places')
    if shown.parent.name != 'sheets': raise SystemExit('give a page folder directly inside OUTPUTS/website/sheets')
    if not (source / 'index.html').exists(): raise SystemExit(f'no index.html in {source}. Publish the scan in HerculeX first')
    html = (source / 'index.html').read_text()
    a = html.find(START) + len(START); b = html.find(END, a)
    if a < len(START) or b < 0: raise SystemExit('this page is not laid out the way this script expects (HerculeX may have changed). Nothing was written')
    page = json.loads(html[a:b]); want = f'level/{level.parent.name}/{level.name}'
    if page.get('scan') != want: raise SystemExit(f'that page shows {page.get("scan")}, but the scan folder is {want}. Nothing was written')
    page['boxes'] = [dict(x=r['x_mm'], y=r['y_mm'], w=r['width_mm'], h=r['height_mm'],
                          **({k: r[k] for k in ('shape', 'why', 'warning') if k in r and r[k]} if any(k in r for k in ('shape', 'checks')) else {}))
                     for r in places]   # N and P follow these, best first
    for layer in page['layers']:
        if not layer['path'].startswith(('/', '../')): layer['path'] = f'../{shown.name}/{layer["path"]}'       # reuse the pictures already made
    page['title'] += ' · second look'
    new = source.with_name(source.name + '-second-look'); out = new / 'index.html'; link = shown.with_name(shown.name + '-second-look')
    if link != new and (link.exists() or link.is_symlink()) and not (link.is_symlink() and link.resolve() == new.resolve()): raise SystemExit(f'{link} already exists and was not made by this script. Nothing was written')
    if new.exists() and not (new / NOTE).exists(): raise SystemExit(f'{new} already exists and was not made by this script. Nothing was written')
    new.mkdir(exist_ok=True); (new / NOTE).write_text('This page was made by second-look viewer_page.py. Running it again replaces index.html.\n')
    text = json.dumps(page, ensure_ascii=False, separators=(',', ':')).replace('</', '<\\/')
    out.write_text(html[:a] + text + html[b:])
    if link != new and not link.is_symlink(): link.symlink_to(new)      # HerculeX's server only looks in OUTPUTS/website/sheets
    shapes = sorted({f"{r['width_mm']}x{r['height_mm']} mm" for r in places})
    print(f'wrote {out}: {len(places)} places ({", ".join(shapes)}). Open /sheets/{link.name}/index.html on HerculeX\'s server and press N/P to jump through each crop')


if __name__ == '__main__':
    main()
