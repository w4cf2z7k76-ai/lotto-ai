"""Eurojackpot-Analyse nach demselben Prinzip wie 6 aus 49.

Schreibt nach site/daten/ej/ dieselben Dateien wie die Lotto-Analyse, damit die App beide Spiele
gleich anzeigt: stand.json, je_zahl.json, tests.json, backtest.json, live.json, ziehungen.csv.

- Zufallstests (Monte Carlo mit fairen 5-aus-50-Ziehungen): Häufigkeiten (Chi²), stärkste Einzelzahl
  (max |z|), Einzelzahlen nach Holm, Abstände zwischen Auftritten (Summe Chi²), längste Pause;
  dazu Eurozahlen je Regelzeitraum (2 aus 8 / 10 / 12, Chi² mit Korrekturfaktor (M-1)/(M-k)).
- Backtest: dieselbe Strategie wie bei Lotto (heiße Zahlen, 25 Ziehungen; nicht neu ausgewählt),
  walk-forward je Abschnitt gegen Zufallstipp. Erwartung 25/50 = 0,5 Richtige.
- Drei Tipps (heiß, kalt, Zufall mit Seed = Ziehungsdatum) mit Eurozahlen, Live-Test ab Stichtag.
Keine Vorhersage: Jede Kombination hat dieselbe Chance.

Aufruf: python3 -I ej_analyse.py [--sims 10000]
"""
import csv, datetime as dt, json, shutil, sys
from pathlib import Path
import numpy as np
from scipy import stats

ROOT = Path(__file__).resolve().parents[1]
CSV = ROOT / 'daten/eurojackpot_2012-2026.csv'
OUT = ROOT / 'site/daten/ej'
STICHTAG = '2026-12-08'   # letzte Ziehung vor dem Einbau; danach zählt der Live-Test
FENSTER = 25
N, K = 50, 5
GAP_BINS = 20
SEED = 20261209
ABSCHNITTE = [('Training 2012–2020', '2012-01-01', '2020-12-31'),
              ('Test 2021–2025', '2021-01-01', '2025-12-31'),
              ('Final 2026', '2026-01-01', STICHTAG)]


def lade():
    rows = list(csv.DictReader(open(CSV, encoding='utf-8')))
    Z = np.array([[int(r[f'z{k}']) for k in range(1, 6)] for r in rows])
    E = np.array([[int(r['e1']), int(r['e2'])] for r in rows])
    B = np.array([int(r['euro_bereich']) for r in rows])
    return rows, Z, E, B


def matrix(Z, n):
    m = np.zeros((len(Z), n), dtype=bool)
    for i, z in enumerate(Z):
        m[i, z - 1] = True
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


def gaps(m):
    """Abstände je Zahl (in Ziehungen) und längste Pause inkl. offener Pause am Ende."""
    T = m.shape[0]
    hist = np.zeros((m.shape[1], GAP_BINS + 1))
    longest = np.zeros(m.shape[1])
    for j in range(m.shape[1]):
        idx = np.flatnonzero(m[:, j])
        g = np.diff(idx)
        hist[j] = np.bincount(np.minimum(g, GAP_BINS + 1) - 1, minlength=GAP_BINS + 1)[:GAP_BINS + 1]
        ends = [idx[0] + 1, T - idx[-1]] if len(idx) else [T]
        longest[j] = max([*g, *ends])
    return hist, longest


def gap_chi2(hist, p):
    k = np.arange(1, GAP_BINS + 1)
    probs = np.append(p * (1 - p) ** (k - 1), (1 - p) ** GAP_BINS)
    n = hist.sum(axis=1, keepdims=True)
    e = n * probs
    return ((hist - e) ** 2 / e).sum(axis=1)


def chi2_korr(counts, draws, n, k):
    e = draws * k / n
    x2 = float(((counts - e) ** 2 / e).sum()) * (n - 1) / (n - k)
    return x2, float(stats.chi2.sf(x2, n - 1))


def holm(p):
    o = np.argsort(p)
    adj = np.empty_like(p)
    adj[o] = np.minimum(1, np.maximum.accumulate(p[o] * (len(p) - np.arange(len(p)))))
    return adj


def meta(inputs):
    return [{'label': 'ej_analyse.py', 'value': Path(__file__).read_text(), 'type': 'code', 'lang': 'python'},
            {'label': 'Eingabe', 'value': inputs}]


def write(name, rows, inputs):
    json.dump({'rows': rows, 'meta': meta(inputs)}, open(OUT / name, 'w'), ensure_ascii=False, indent=0)


def bewerte(hits):
    hits = np.asarray(hits, float)
    ew = K * K / N
    sd = np.sqrt(K * (K / N) * ((N - K) / N) * ((N - K) / (N - 1)))   # hypergeometrisch
    mu = float(hits.mean()) if len(hits) else float('nan')
    se = sd / np.sqrt(len(hits)) if len(hits) else float('nan')
    p = float(stats.norm.sf((mu - ew) / se)) if len(hits) else float('nan')
    r = lambda x: None if not np.isfinite(x) else round(float(x), 4)
    return {'ziehungen': int(len(hits)), 'mittel': r(mu), 'erwartet': ew,
            'ki_unten': r(mu - 1.96 * se), 'ki_oben': r(mu + 1.96 * se), 'p': r(p)}


def main():
    sims = int(sys.argv[sys.argv.index('--sims') + 1]) if '--sims' in sys.argv else 10000
    OUT.mkdir(parents=True, exist_ok=True)
    rows, Z, E, B = lade()
    T = len(rows)
    daten = [r['datum'] for r in rows]
    m = matrix(Z, N)
    P = K / N
    cnt = m.sum(axis=0)
    e = T * P
    sd = np.sqrt(T * P * (1 - P))
    z = (cnt - e) / sd
    x2 = float(((cnt - e) ** 2 / e).sum())
    gh, longest = gaps(m)
    gc = gap_chi2(gh, P)

    # Monte Carlo: faire 5-aus-50-Ziehungsreihen gleicher Länge
    rng = np.random.default_rng(SEED)
    s_x2, s_mz, s_gap, s_long = (np.empty(sims) for _ in range(4))
    s_long_j = np.empty((sims, N))
    for s in range(sims):
        sm = np.zeros((T, N), dtype=bool)
        sm[np.arange(T)[:, None], np.argsort(rng.random((T, N)), axis=1)[:, :K]] = True
        c = sm.sum(axis=0)
        s_x2[s] = ((c - e) ** 2 / e).sum()
        s_mz[s] = np.abs((c - e) / sd).max()
        h, lg = gaps(sm)
        s_gap[s] = gap_chi2(h, P).sum()
        s_long_j[s] = lg
        s_long[s] = lg.max()
    mc = lambda sim, obs: float((1 + (sim >= obs).sum()) / (sims + 1))
    p_holm = holm(np.minimum(1, 2 * stats.norm.sf(np.abs(z))))
    j_long = int(np.argmax(longest))

    # je Zahl
    zrows = []
    for j in range(N):
        idx = np.flatnonzero(m[:, j])
        zrows.append({'zahl': j + 1, 'anzahl': int(cnt[j]), 'erwartet': round(e, 1), 'z': round(float(z[j]), 3),
                      'p_holm': round(float(p_holm[j]), 4), 'zuletzt': daten[idx[-1]],
                      'ziehungen_seit': int(T - 1 - idx[-1]), 'laengste_pause': int(longest[j]),
                      'p_laengste_pause': round(float((1 + (s_long_j[:, j] >= longest[j]).sum()) / (sims + 1)), 4)})
    write('je_zahl.json', zrows, 'daten/' + CSV.name)

    # Tests
    bew = lambda p: 'unauffällig' if p >= 0.05 else 'auffällig (p < 0,05)'
    t = [('haeufigkeit', 'Häufigkeiten aller 50 Zahlen (Chi², Monte Carlo)', x2, mc(s_x2, x2)),
         ('einzelzahl', f'Stärkste Einzelzahl (Zahl {int(np.argmax(np.abs(z))) + 1}, max. |z|, Monte Carlo)', float(np.abs(z).max()), mc(s_mz, np.abs(z).max())),
         ('einzelzahl_holm', 'Einzelzahlen, Holm-korrigiert (kleinstes p)', None, float(p_holm.min())),
         ('abstaende', 'Abstände zwischen Auftritten (Summe Chi², Monte Carlo)', float(gc.sum()), mc(s_gap, gc.sum())),
         ('laengste_pause', f'Längste Pause: {int(longest[j_long])} Ziehungen (Zahl {j_long + 1})', float(longest[j_long]), mc(s_long, longest[j_long]))]
    for bmax, name in ((8, '2012–2014, 2 aus 8'), (10, '2014–2022, 2 aus 10'), (12, 'seit 2022, 2 aus 12')):
        sel = B == bmax
        w, p = chi2_korr(np.bincount(E[sel].ravel() - 1, minlength=bmax), int(sel.sum()), bmax, 2)
        t.append((f'euro_{bmax}', f'Eurozahlen {name} ({int(sel.sum())} Ziehungen, Chi²)', w, p))
    write('tests.json', [{'id': i, 'test': n, 'wert': None if w is None else round(w, 2), 'p': round(p, 4), 'bewertung': bew(p)}
                         for i, n, w, p in t], f'{sims} Simulationen, Seed {SEED}')

    # Backtest + Live (alles walk-forward: Tipp nur aus Ziehungen davor)
    alle = {}
    for i in range(FENSTER, T):
        tp = tipps(m[:i], E[:i], int(B[i]), daten[i])
        g, ge = set(Z[i].tolist()), set(E[i].tolist())
        alle[i] = {k: (a, b, len(set(a) & g), len(set(b) & ge)) for k, (a, b) in tp.items()}
    brows = []
    for name, von, bis in ABSCHNITTE:
        ii = [i for i in alle if von <= daten[i] <= bis]
        for k, sname in (('heiss', 'Heiße Zahlen (25)'), ('zufall', 'Zufallstipp')):
            brows.append({'abschnitt': name, 'strategie': sname, **bewerte([alle[i][k][2] for i in ii])})
    live = []
    for i in [i for i in alle if daten[i] > STICHTAG]:
        row = {'datum': daten[i], 'gezogen': ' '.join(map(str, Z[i])), 'eu_gezogen': ' '.join(map(str, E[i]))}
        for k, (a, b, tr, te) in alle[i].items():
            pre = '' if k == 'heiss' else k + '_'
            row.update({pre + 'tipp': ' '.join(map(str, a)), pre + 'treffer': tr,
                        pre + 'eu_tipp': ' '.join(map(str, b)), pre + 'eu_treffer': te})
        live.append(row)
    if live:
        brows.append({'abschnitt': f'Live seit {dt.date.fromisoformat(STICHTAG):%d.%m.%Y}', 'strategie': 'Heiße Zahlen (25)',
                      **bewerte([r['treffer'] for r in live])})
    write('backtest.json', brows, 'heiss_25 wie bei 6 aus 49, walk-forward')
    write('live.json', live, f'je Ziehung nur Vergangenheit; Stichtag {STICHTAG}')

    nz = naechste(daten[-1])
    nt = tipps(m, E, 12, nz)
    last = rows[-1]
    stand = [{'ziehungen': T, 'von': daten[0], 'bis': daten[-1], 'wochentag': last['wochentag'],
              'zahlen': ' '.join(map(str, Z[-1])), 'euro': ' '.join(map(str, E[-1])),
              'neu_seit_stichtag': len(live), 'modell': 'heiss_25',
              'naechster_tipp_modell': ' '.join(map(str, nt['heiss'][0])), 'naechste_ziehung': nz,
              'tipps': {k: {'zahlen': ' '.join(map(str, a)), 'euro': ' '.join(map(str, b))} for k, (a, b) in nt.items()},
              'berechnet': dt.datetime.now(dt.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'), 'simulationen': sims}]
    write('stand.json', stand, 'daten/' + CSV.name)
    shutil.copy(CSV, OUT / 'ziehungen.csv')
    print('fertig Eurojackpot:', T, 'Ziehungen bis', daten[-1], '| live', len(live))
    for r in t:
        print(f'  {r[1]}: p = {r[3]:.4f}')
    for r in brows:
        print(' ', r['abschnitt'], r['strategie'], r['mittel'], r['p'])


if __name__ == '__main__':
    main()
