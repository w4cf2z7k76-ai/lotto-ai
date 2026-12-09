"""Baut lotto_6aus49_1955-2026.csv aus zwei unabhaengigen Archiven und gleicht sie ab.
Aufruf: python3 -I build_csv.py <draws.json (enoks/LottOrakel-Data)> <results.csv (daowa89/lottery-archive)> <ausgabe.csv>"""
import json, csv, sys, datetime as dt
src_a, src_b, out = sys.argv[1:4]
A = json.load(open(src_a))
B = {r['date']: r for r in csv.DictReader(open(src_b))}
assert len(A) == len(B), 'Anzahl Ziehungen weicht ab'
WT = ['Mo', 'Di', 'Mi', 'Do', 'Fr', 'Sa', 'So']
rows = []
for i, d in enumerate(A, 1):
    b = B[d['date']]
    nums = sorted(d['numbers'])
    assert nums == sorted(int(b[f'n{k}']) for k in range(1, 7)), d['date']
    sz = d['superzahl']
    assert (str(sz) if sz is not None else '') == b['superzahl'], d['date']
    assert len(set(nums)) == 6 and all(1 <= n <= 49 for n in nums)
    day = dt.date.fromisoformat(d['date'])
    wd = day.weekday()
    if day < dt.date(1965, 9, 4):
        regel = 'sonntag'
    elif day < dt.date(2000, 12, 6):
        regel = 'samstag'
    else:
        regel = 'mittwoch_samstag'
    regulaer = {'sonntag': [6], 'samstag': [5], 'mittwoch_samstag': [2, 5]}[regel]
    rows.append({
        'ziehung_nr': i, 'datum': d['date'], 'wochentag': WT[wd],
        **{f'z{k}': nums[k - 1] for k in range(1, 7)},
        'superzahl': '' if sz is None else sz,
        'regel_ziehungstag': regel,
        'verschoben': int(wd not in regulaer),
    })
with open(out, 'w', newline='') as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0]))
    w.writeheader(); w.writerows(rows)
print(len(rows), 'Ziehungen geschrieben,', sum(r['verschoben'] for r in rows), 'verschoben')
