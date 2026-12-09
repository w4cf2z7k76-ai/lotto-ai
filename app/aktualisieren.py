"""Holt neue 6-aus-49-Ziehungen und hängt sie an die Projekt-CSV an.

Quelle: daowa89/lottery-archive (GitHub, wird dort an jedem Ziehungstag per GitHub Actions
aktualisiert; Upstream lottozahlenonline.de). Sicherung: Alle bereits vorhandenen Ziehungen
müssen in der Quelle exakt gleich sein, sonst bricht das Skript ab und ändert nichts.

Aufruf: python3 -I aktualisieren.py <projekt-csv> [--quelle <lokale results.csv>]
Ausgabe (stdout, letzte Zeile): NEU=<anzahl>
"""
import csv, datetime as dt, os, shutil, subprocess, sys, tempfile

URL = "https://raw.githubusercontent.com/daowa89/lottery-archive/main/de/lotto_6aus49/results.csv"
WT = ['Mo', 'Di', 'Mi', 'Do', 'Fr', 'Sa', 'So']


def regel(day):
    if day < dt.date(1965, 9, 4):
        return 'sonntag', [6]
    if day < dt.date(2000, 12, 6):
        return 'samstag', [5]
    return 'mittwoch_samstag', [2, 5]


def main():
    ziel = sys.argv[1]
    quelle = sys.argv[sys.argv.index('--quelle') + 1] if '--quelle' in sys.argv else None
    tmp = tempfile.mkdtemp(prefix='lotto_dl_')
    if quelle is None:
        quelle = os.path.join(tmp, 'results.csv')
        subprocess.run(['curl', '-sSf', '--max-time', '60', '-o', quelle, URL], check=True)
    alt = list(csv.DictReader(open(ziel, encoding='utf-8')))
    src = {r['date']: r for r in csv.DictReader(open(quelle, encoding='utf-8'))}

    # 1. Abgleich: jede vorhandene Ziehung muss in der Quelle identisch sein
    fehler = []
    for r in alt:
        s = src.get(r['datum'])
        if s is None:
            fehler.append(f"{r['datum']}: fehlt in Quelle"); continue
        a = [int(r[f'z{k}']) for k in range(1, 7)]
        b = sorted(int(s[f'n{k}']) for k in range(1, 7))
        if a != b or (r['superzahl'] or '') != (s['superzahl'] or ''):
            fehler.append(f"{r['datum']}: {a}/{r['superzahl']} vs {b}/{s['superzahl']}")
    if fehler:
        print('ABBRUCH, Quelle weicht ab:', *fehler[:10], sep='\n  ')
        print('NEU=0'); sys.exit(2)

    # 2. Neue Ziehungen nach dem letzten Datum
    letzt = max(r['datum'] for r in alt)
    neu = sorted(d for d in src if d > letzt)
    rows = []
    nr = int(alt[-1]['ziehung_nr'])
    for d in neu:
        s = src[d]
        nums = sorted(int(s[f'n{k}']) for k in range(1, 7))
        sz = s['superzahl']
        day = dt.date.fromisoformat(d)
        assert day <= dt.date.today(), f'Datum in der Zukunft: {d}'
        assert len(set(nums)) == 6 and all(1 <= n <= 49 for n in nums), d
        assert sz == '' or 0 <= int(sz) <= 9, d
        rg, reg = regel(day)
        nr += 1
        rows.append({'ziehung_nr': nr, 'datum': d, 'wochentag': WT[day.weekday()],
                     **{f'z{k}': nums[k - 1] for k in range(1, 7)}, 'superzahl': sz,
                     'regel_ziehungstag': rg, 'verschoben': int(day.weekday() not in reg)})
        print(f"neu: {d} {WT[day.weekday()]} {nums} SZ {sz}")
    if rows:
        shutil.copy(ziel, ziel + '.vorher')
        with open(ziel, 'a', newline='', encoding='utf-8') as f:
            csv.DictWriter(f, fieldnames=list(alt[0])).writerows(rows)
    print(f'NEU={len(rows)}')


if __name__ == '__main__':
    main()
