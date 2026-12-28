#!/usr/bin/env python3
# Copyright (c) 2026 Matthew Gonzalez. MIT License, see LICENSE.
"""Turn the result file into one small table.  python summary.py 0009b.json > table.csv"""
import json, statistics as st, sys
L = 'all labels'; print('surface,pieces,average_or_middle,labelled_ink_on_skipped_pieces,todays_list,todays_area_cm2,with_second_look,with_second_look_area_cm2,chance_for_that_area,cuts_gaining_over_5_points,cuts_where_today_offers_nothing,extra_places,extra_places_without_labelled_ink')
for f in sys.argv[1:]:
    d = json.load(open(f)); n = d['name']
    for t, size in (('main', '40 mm'), ('pieces_30mm', '30 mm'), ('pieces_60mm', '60 mm')):
        r = d['tests'][t]; old, new = [q['first40']['today'] for q in r], [q['first40']['second'] for q in r]; e = [p for q in r for p in q['places'] if not p['today']]
        for name, m in (('average', st.mean), ('middle', st.median)):
            v = [m([q['lost'][L] for q in r]), m([o[L] for o in old]), m([o['cm2'] for o in old]), m([o[L] for o in new]), m([o['cm2'] for o in new])]
            print(n, size, name, *[f'{x:.2f}' for x in v], f"{v[-1] / d['papyrus_cm2']:.2f}", f"{sum(b[L] - a[L] > .05 for a, b in zip(old, new))} of {len(r)}", f"{sum(q['today'] == 0 for q in r)} of {len(r)}", len(e), sum(p['labelled_ink'] == 0 for p in e), sep=',')
