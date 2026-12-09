"""Eurojackpot-Analyse nach demselben Prinzip wie 6 aus 49. Schreibt site/daten/eurojackpot.json.

- Zufallstests: Häufigkeit der 50 Hauptzahlen (Chi², Monte Carlo), stärkste Einzelzahl (max |z|, Monte Carlo),
  Eurozahlen je Regelzeitraum (2 aus 8 / 10 / 12; Chi² mit Korrekturfaktor, siehe 6-aus-49-Bericht).
- Backtest: heiße Zahlen (25 Ziehungen) walk-forward ab 2016 gegen Erwartung 0,5 Treffer.
- Drei Tipps für die nächste Ziehung (heiß, kalt, Zufall mit Seed = Datum) plus Eurozahlen; Live-Test ab Stichtag.
Keine Vorhersage: jede Kombination hat dieselbe Chance.

Aufruf: python3 -I ej_analyse.py [--sims 20000]
"""
import csv, datetime as dt, json, sys
from pathlib import Path
import numpy as np
from scipy import stats

ROOT = Path(__file__).resolve().parents[1]
CSV = ROOT / 'daten/eurojackpot_2012-2026.csv'
OUT = ROOT / 'site/daten/eurojackpot.json'
STICHTAG = '2026-12-08'   # letzte Ziehung vor dem Einbau; danach zählt der Live-Test
FENSTER = 25
N, K = 50, 5


def lade():
    rows = list(csv.DictReader(open(CSV, encoding='utf-8')))
    Z = np.array([[int(r[f'z{k}']) for k in range(1, 6)] for r in rows])
    E = np.array([[int(r['e1']), int(r['e2'])] for r in rows])
    B = np.array([int(r['euro_bereich']) for r in rows])
    return rows, Z, E, B


def matrix(Z, n):
    m = np.zeros((len(Z), n), dtype=np.int8)
    for i, z in enumerate(Z):
        m[i, z - 1] = 1
    return m


def top(scores, k, kalt=False):
    order = np.argsort(scores if kalt else -scores, kind='stable')   # Gleichstand: kleinere Zahl
    return sorted(int(x) + 1 for x in order[:k])


def tipps(m_hist, e_hist, b_now, datum):
    h = m_hist[-FENSTER:].sum(axis=0).astype(float)
    eh = np.zeros(b_now)
    for e in e_hist[-FENSTER:]:
        for x in e:
            if x <= b_now:
                eh[x - 1] += 1
    rng = np.random.default_rng(int(datum.replace('-', '')))
    return {'heiss': (top(h, 5), top(eh, 2)),
            'kalt': (top(h, 5, kalt=True), top(eh, 2, kalt=True)),
            'zufall': (sorted(int(x) + 1 for x in rng.choice(N, 5, replace=False)),
                       sorted(int(x) + 1 for x in rng.choice(b_now, 2, replace=False)))}


def naechste(letzte):
    d = dt.date.fromisoformat(letzte) + dt.timedelta(days=1)
    while d.weekday() not in (1, 4):   # Di, Fr
        d += dt.timedelta(days=1)
    return d.isoformat()


def chi2_korr(counts, draws, n, k):
    e = draws * k / n
    x2 = float(((counts - e) ** 2 / e).sum()) * (n - 1) / (n - k)
    return x2, float(stats.chi2.sf(x2, n - 1))


def main():
    sims = int(sys.argv[sys.argv.index('--sims') + 1]) if '--sims' in sys.argv else 20000
    rows, Z, E, B = lade()
    T = len(rows)
    m = matrix(Z, N)
    cnt = m.sum(axis=0)
    e = T * K / N
    sd = np.sqrt(T * (K / N) * (1 - K / N))
    z = (cnt - e) / sd
    x2 = float(((cnt - e) ** 2 / e).sum())
    # Monte Carlo: faire 5-aus-50-Ziehungen
    rng = np.random.default_rng(20261209)
    x2s, mz = np.empty(sims), np.empty(sims)
    for s in range(sims):
        c = np.bincount(np.argsort(rng.random((T, N)), axis=1)[:, :K].ravel(), minlength=N)
        x2s[s] = ((c - e) ** 2 / e).sum(); mz[s] = np.abs((c - e) / sd).max()
    p_x2 = float((1 + (x2s >= x2).sum()) / (sims + 1))
    p_mz = float((1 + (mz >= np.abs(z).max()).sum()) / (sims + 1))
    p_einzel = np.minimum(1, 2 * stats.norm.sf(np.abs(z)))
    holm = np.minimum(1, np.maximum.accumulate(np.sort(p_einzel) * (N - np.arange(N))))
    bew = lambda p: 'unauffällig' if p >= 0.05 else 'auffällig (p < 0,05)'
    tests = [{'test': 'Häufigkeiten der 50 Zahlen (Chi², Monte Carlo)', 'wert': round(x2, 2), 'p': round(p_x2, 4)},
             {'test': f'Stärkste Einzelzahl (Zahl {int(np.argmax(np.abs(z))) + 1}, max. |z|, Monte Carlo)', 'wert': round(float(np.abs(z).max()), 2), 'p': round(p_mz, 4)},
             {'test': 'Einzelzahlen, Holm-korrigiert (kleinstes p)', 'wert': None, 'p': round(float(holm[0]), 4)}]
    for bmax, name in ((8, '2012–2014, 2 aus 8'), (10, '2014–2022, 2 aus 10'), (12, 'seit 2022, 2 aus 12')):
        sel = B == bmax
        c = np.bincount(E[sel].ravel() - 1, minlength=bmax)
        w, p = chi2_korr(c, int(sel.sum()), bmax, 2)
        tests.append({'test': f'Eurozahlen {name} ({int(sel.sum())} Ziehungen, Chi²)', 'wert': round(w, 2), 'p': round(p, 4)})
    for t in tests:
        t['bewertung'] = bew(t['p'])

    # Backtest heiße Zahlen walk-forward ab 2016 (nur Vergangenheit)
    daten = [r['datum'] for r in rows]
    start = next(i for i, d in enumerate(daten) if d >= '2016-01-01')
    bt = {'heiss': [], 'zufall': []}
    for i in range(start, T):
        tp = tipps(m[:i], E[:i], int(B[i]), daten[i])
        g = set(Z[i].tolist())
        for k in bt:
            bt[k].append(len(set(tp[k][0]) & g))
    ew = K * K / N
    sdh = np.sqrt(K * (K / N) * ((N - K) / N) * ((N - K) / (N - 1)))   # hypergeometrisch
    backtest = []
    for k, name in (('heiss', 'Heiße Zahlen (25)'), ('zufall', 'Zufallstipp')):
        h = np.array(bt[k]); mu = float(h.mean()); se = sdh / np.sqrt(len(h))
        backtest.append({'strategie': name, 'ziehungen': len(h), 'mittel': round(mu, 4), 'erwartet': ew,
                         'ki_unten': round(mu - 1.96 * se, 4), 'ki_oben': round(mu + 1.96 * se, 4),
                         'p': round(float(stats.norm.sf((mu - ew) / se)), 4)})

    # Live-Test
    live = []
    for i in [i for i, d in enumerate(daten) if d > STICHTAG]:
        tp = tipps(m[:i], E[:i], int(B[i]), daten[i]); g = set(Z[i].tolist()); ge = set(E[i].tolist())
        row = {'datum': daten[i], 'gezogen': ' '.join(map(str, Z[i])), 'euro_gezogen': ' '.join(map(str, E[i]))}
        for k, (tz, te) in tp.items():
            row[k] = {'tipp': ' '.join(map(str, tz)), 'euro': ' '.join(map(str, te)),
                      'treffer': len(set(tz) & g), 'euro_treffer': len(set(te) & ge)}
        live.append(row)
    nz = naechste(daten[-1])
    nt = tipps(m, E, 12, nz)
    letzte = rows[-1]
    out = {'stand': {'ziehungen': T, 'von': daten[0], 'bis': daten[-1], 'wochentag': letzte['wochentag'],
                     'zahlen': ' '.join(map(str, Z[-1])), 'euro': ' '.join(map(str, E[-1])),
                     'naechste_ziehung': nz, 'stichtag': STICHTAG, 'simulationen': sims,
                     'berechnet': dt.datetime.now(dt.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')},
           'tipps': {k: {'zahlen': ' '.join(map(str, a)), 'euro': ' '.join(map(str, b))} for k, (a, b) in nt.items()},
           'tests': tests, 'backtest': backtest, 'live': live,
           'verlauf': [{'datum': r['datum'], 'wochentag': r['wochentag'], 'zahlen': ' '.join(r[f'z{k}'] for k in range(1, 6)),
                        'euro': f"{r['e1']} {r['e2']}"} for r in rows[::-1][:30]],
           'quelle': 'dev-baris/lottery-archive (Gegenprobe lottopredictions/lottery-results)'}
    OUT.parent.mkdir(parents=True, exist_ok=True)
    json.dump(out, open(OUT, 'w'), ensure_ascii=False, indent=0)
    print('fertig Eurojackpot:', T, 'Ziehungen bis', daten[-1], '| live', len(live))
    for t in tests: print(' ', t['test'], t['p'])
    for b in backtest: print(' ', b)
    print('  Tipps', out['tipps'])


if __name__ == '__main__':
    main()
