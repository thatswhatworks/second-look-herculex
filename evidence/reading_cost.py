#!/usr/bin/env python3
# Copyright (c) 2026 Matthew Gonzalez. MIT License, see LICENSE.
"""What the simulation's extra places cost to read, from the bundled result file. No scroll data is needed.
  reading_cost.py evidence/0009b.json --out FOLDER
Writes reading-cost.csv, empty-layouts.csv and extra-places.csv.
"Expected from area alone" is the inspected area divided by all the papyrus. It is arithmetic, not a second program's result."""
import argparse, csv, json, statistics as st
from pathlib import Path

L = 'all labels'; SIZES = (('main', 40), ('pieces_30mm', 30), ('pieces_60mm', 60))
ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); ap.add_argument('results', type=Path, nargs='+'); ap.add_argument('--out', type=Path, required=True); a = ap.parse_args(); a.out.mkdir(parents=True, exist_ok=True)
data = [json.loads(p.read_text()) for p in a.results]; cost, empty, extra = [], [], []
for d in data:
    for test, mm in SIZES:
        r = d['tests'][test]
        for n, name in ((1, 'first 1'), (2, 'first 2'), (3, 'first 3'), (40, 'whole list')):
            v = {k: (st.mean(q[f'first{n}'][k][L] for q in r), st.mean(q[f'first{n}'][k]['cm2'] for q in r)) for k in ('today', 'second')}
            cost.append(dict(surface=d['name'], piece_mm=mm, places_read=name, normal_ink=f"{v['today'][0]:.3f}", normal_cm2=f"{v['today'][1]:.2f}", normal_expected_from_area=f"{v['today'][1] / d['papyrus_cm2']:.3f}", combined_ink=f"{v['second'][0]:.3f}", combined_cm2=f"{v['second'][1]:.2f}", combined_expected_from_area=f"{v['second'][1] / d['papyrus_cm2']:.3f}"))
        for q in r:
            if q['today'] == 0: empty.append(dict(surface=d['name'], piece_mm=mm, layout='%d-%d' % tuple(q['cut']), extra_places=q['more'], first_place_ink=f"{q['first1']['second'][L]:.3f}", first_place_cm2=f"{q['first1']['second']['cm2']:.2f}", whole_list_ink=f"{q['first40']['second'][L]:.3f}", whole_list_cm2=f"{q['first40']['second']['cm2']:.2f}", first_place_corner_y_x='%d %d' % tuple(q['places'][0]['at'][:2]) if q['places'] else ''))
        e = [p for q in r for p in q['places'] if not p['today']]; none = [p for p in e if p['labelled_ink'] == 0]; low = [p for p in e if p['share'] < .07]
        extra.append(dict(surface=d['name'], piece_mm=mm, extra_places=len(e), with_labelled_ink=len(e) - len(none), labelled_and_no_ink=sum(p['known'] > 0 for p in none), unlabelled_so_unscored=sum(p['known'] == 0 for p in none), share_below_007=len(low), of_those_with_labelled_ink=sum(p['labelled_ink'] > 0 for p in low)))
for name, rows in (('reading-cost', cost), ('empty-layouts', empty), ('extra-places', extra)):
    with open(a.out / f'{name}.csv', 'w', newline='') as f: w = csv.DictWriter(f, list(rows[0]), lineterminator='\n'); w.writeheader(); w.writerows(rows)
print(f'wrote {len(cost)}, {len(empty)} and {len(extra)} rows to {a.out}')
