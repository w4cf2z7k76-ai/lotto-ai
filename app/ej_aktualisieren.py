"""Holt Eurojackpot-Ziehungen (5 aus 50 + 2 Eurozahlen) und hängt neue an die Projekt-CSV an.

Hauptquelle: dev-baris/lottery-archive (GitHub, täglich per Actions aktualisiert; Upstream eurojackpot-zahlen.eu).
Gegenprobe: lottopredictions/lottery-results. Steht eine Ziehung in beiden, muss sie gleich sein.
Sicherung: Alle vorhandenen Ziehungen müssen in der Hauptquelle exakt gleich stehen, sonst Abbruch ohne Änderung.

Aufruf: python3 -I ej_aktualisieren.py <projekt-csv> [--neu-anlegen]
Ausgabe (stdout, letzte Zeile): NEU=<anzahl>
"""
import csv, datetime as dt, os, subprocess, sys, tempfile

QUELLE = "https://raw.githubusercontent.com/dev-baris/lottery-archive/main/eu/eurojackpot/results.csv"
GEGEN = "https://raw.githubusercontent.com/lottopredictions/lottery-results/main/data/eurojackpot-results.csv"
WT = ['Mo', 'Di', 'Mi', 'Do', 'Fr', 'Sa', 'So']
FELDER = ['ziehung_nr', 'datum', 'wochentag', 'z1', 'z2', 'z3', 'z4', 'z5', 'e1', 'e2', 'euro_bereich']


def euro_bereich(day):
    """Eurozahlen: 2 aus 8 bis 09.10.2014, 2 aus 10 bis 24.03.2022, seitdem 2 aus 12."""
    if day < dt.date(2014, 10, 10):
        return 8
    if day < dt.date(2022, 3, 25):
        return 10
    return 12


def laden(url, tmp, name):
    ziel = os.path.join(tmp, name)
    subprocess.run(['curl', '-sSf', '--max-time', '60', '-o', ziel, url], check=True)
    return ziel


def lesen_quelle(pfad):
    out = {}
    for r in csv.DictReader(open(pfad, encoding='utf-8')):
        d = r.get('date') or r.get('draw_date')
        z = sorted(int(r[f'n{k}']) for k in range(1, 6))
        e = sorted(int(r.get(f'e{k}') or r.get(f'euro{k}')) for k in (1, 2))
        out[d] = (z, e)
    return out


def main():
    ziel = sys.argv[1]
    tmp = tempfile.mkdtemp(prefix='ej_dl_')
    src = lesen_quelle(laden(QUELLE, tmp, 'q.csv'))
    try:
        gegen = lesen_quelle(laden(GEGEN, tmp, 'g.csv'))
    except Exception as ex:  # Gegenprobe ist Zusatz; fehlt sie, zählt die Hauptquelle allein
        print('Hinweis: Gegenprobe nicht erreichbar:', ex)
        gegen = {}

    alt = list(csv.DictReader(open(ziel, encoding='utf-8'))) if os.path.exists(ziel) else []
    fehler = []
    for r in alt:
        s = src.get(r['datum'])
        a = ([int(r[f'z{k}']) for k in range(1, 6)], [int(r['e1']), int(r['e2'])])
        if s is None or s != a:
            fehler.append(f"{r['datum']}: {a} vs {s}")
    if fehler:
        print('ABBRUCH, Quelle weicht ab:', *fehler[:10], sep='\n  ')
        print('NEU=0'); sys.exit(2)

    letzt = max((r['datum'] for r in alt), default='0000')
    rows, nr = [], int(alt[-1]['ziehung_nr']) if alt else 0
    for d in sorted(x for x in src if x > letzt):
        z, e = src[d]
        if d in gegen and gegen[d] != (z, e):
            print(f'ABBRUCH, Gegenprobe weicht ab: {d} {z}/{e} vs {gegen[d]}')
            print('NEU=0'); sys.exit(2)
        day = dt.date.fromisoformat(d)
        eb = euro_bereich(day)
        assert day <= dt.date.today(), f'Datum in der Zukunft: {d}'
        assert len(set(z)) == 5 and all(1 <= n <= 50 for n in z), d
        assert len(set(e)) == 2 and all(1 <= n <= eb for n in e), d
        nr += 1
        rows.append({'ziehung_nr': nr, 'datum': d, 'wochentag': WT[day.weekday()],
                     **{f'z{k}': z[k - 1] for k in range(1, 6)}, 'e1': e[0], 'e2': e[1], 'euro_bereich': eb})
        if alt:
            print(f"neu: {d} {WT[day.weekday()]} {z} Euro {e}")
    if rows:
        neu_datei = not alt
        with open(ziel, 'a' if alt else 'w', newline='', encoding='utf-8') as f:
            w = csv.DictWriter(f, fieldnames=FELDER)
            if neu_datei:
                w.writeheader()
            w.writerows(rows)
    if not alt:
        print(f'Datei angelegt mit {len(rows)} Ziehungen')
    print(f'NEU={len(rows) if alt else 0}')


if __name__ == '__main__':
    main()
