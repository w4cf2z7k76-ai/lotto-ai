"""Weitere Verfahren aus dem Projektplan: Markov-Ketten, Bayes-Statistik, neuronales Netz, KI-Modell.

Jedes Verfahren gibt für jede Ziehung t eine Bewertung aller Zahlen ab und sieht dabei NUR die Ziehungen
vor t (walk-forward). Das neuronale Netz wird einmal auf der Trainingszeit gelernt und danach eingefroren.
Getippt werden die k am besten bewerteten Zahlen (Gleichstand: kleinere Zahl).

Verglichen wird ehrlich gegen den Zufall (Erwartung k²/n Richtige) im Testzeitraum, mit Holm-Korrektur,
weil mehrere Verfahren gleichzeitig geprüft werden. Dazu schreibt das Skript:
  site/daten[/ej]/modelle.json   Vergleich + nächster Tipp je Verfahren
  stand.json  -> tipps.ki        KI-Tipp für die nächste Ziehung (mit Superzahl bzw. Eurozahlen)
  live.json   -> ki_*-Felder     KI-Tipp je Ziehung seit dem Stichtag
Läuft nach analyse.py bzw. ej_analyse.py.

Aufruf: python3 -I modelle.py lotto|ej
"""
import csv, json, sys, warnings
from pathlib import Path
import numpy as np
from scipy import stats
from sklearn.exceptions import ConvergenceWarning
from sklearn.neural_network import MLPClassifier

ROOT = Path(__file__).resolve().parents[1]
SPIELE = {
    'lotto': dict(csv='daten/lotto_6aus49_1955-2026.csv', out='site/daten', n=49, k=6, spalten=6,
                  training_bis='2015-12-31', test=('2016-01-01', '2025-12-31'), final=('2026-01-01', '2026-12-05')),
    'ej': dict(csv='daten/eurojackpot_2012-2026.csv', out='site/daten/ej', n=50, k=5, spalten=5,
               training_bis='2018-12-31', test=('2019-01-01', '2025-12-31'), final=('2026-01-01', '2026-12-08')),
}
FENSTER_HEISS = 25
FENSTER_NN = 10
ZERFALL = 0.99      # Bayes: Gewicht einer Ziehung nimmt je Ziehung um 1 % ab
PRIOR = 20.0        # Bayes: Stärke des Vorwissens „jede Zahl gleich wahrscheinlich“ (in Ziehungen)
SEED = 20261209

NAMEN = {
    'markov': ('Markov-Kette', 'Welche Zahlen folgten bisher am häufigsten auf die Zahlen der letzten Ziehung'),
    'bayes': ('Bayes-Statistik', 'Wahrscheinlichkeit je Zahl aus Vorwissen „alle gleich“ plus gewichteter Vergangenheit'),
    'nn': ('Neuronales Netz', 'Lernt aus den letzten 10 Ziehungen, trainiert nur auf der Trainingszeit'),
    'zyklus': ('Zyklus („fällig“)', 'Zahlen, die am längsten nicht gezogen wurden'),
    'ki': ('KI-Modell', 'Kombiniert heiße Zahlen, Markov, Bayes, neuronales Netz und Zyklus zu einer Bewertung'),
}


def lade(g):
    rows = list(csv.DictReader(open(ROOT / g['csv'], encoding='utf-8')))
    Z = np.array([[int(r[f'z{i}']) for i in range(1, g['spalten'] + 1)] for r in rows])
    m = np.zeros((len(rows), g['n']), dtype=bool)
    m[np.arange(len(rows))[:, None], Z - 1] = True
    return rows, m


def scores(m, train_end):
    """Bewertungsmatrizen S[name] (T+1 x n): Zeile t nutzt nur Ziehungen 0..t-1; Zeile T = nächste Ziehung."""
    T, n = m.shape
    mf = m.astype(float)
    cs = np.vstack([np.zeros(n), np.cumsum(mf, axis=0)])
    S = {}
    lo = np.maximum(np.arange(T + 1) - FENSTER_HEISS, 0)
    S['heiss'] = cs - cs[lo]
    # Markov: Übergänge Zahl i (Ziehung t-1) -> Zahl j (Ziehung t)
    C, occ = np.zeros((n, n)), np.zeros(n)
    mk = np.zeros((T + 1, n))
    for t in range(1, T + 1):
        if t >= 2:
            prev, cur = m[t - 2], m[t - 1]
            C[prev] += cur
            occ[prev] += 1
        last = m[t - 1]
        mk[t] = (C[last] / np.maximum(occ[last], 1)[:, None]).sum(axis=0)
    S['markov'] = mk
    # Bayes: Beta-Posterior-Mittel je Zahl mit exponentiell gewichteter Vergangenheit
    p0 = m.sum(axis=1).mean() / n
    w, W = np.zeros(n), 0.0
    by = np.zeros((T + 1, n))
    by[0] = p0
    for t in range(1, T + 1):
        w = ZERFALL * w + mf[t - 1]
        W = ZERFALL * W + 1
        by[t] = (PRIOR * p0 + w) / (PRIOR + W)
    S['bayes'] = by
    # Zyklus: Ziehungen seit dem letzten Auftreten (lange Pause = hohe Bewertung)
    seit = np.zeros((T + 1, n))
    cur = np.zeros(n)
    for t in range(1, T + 1):
        cur = np.where(m[t - 1], 0, cur + 1)
        seit[t] = cur
    S['zyklus'] = seit
    # Neuronales Netz: Eingabe = letzte 10 Ziehungen, Ausgabe = 49/50 Wahrscheinlichkeiten
    X = np.zeros((T + 1, FENSTER_NN * n))
    for t in range(FENSTER_NN, T + 1):
        X[t] = mf[t - FENSTER_NN:t].ravel()
    tr = np.arange(FENSTER_NN, train_end)
    nn = MLPClassifier(hidden_layer_sizes=(64,), alpha=1e-3, max_iter=60, random_state=SEED)
    with warnings.catch_warnings():
        warnings.simplefilter('ignore', ConvergenceWarning)
        nn.fit(X[tr], m[tr])
    S['nn'] = np.vstack([np.full((FENSTER_NN, n), 1.0 / n), nn.predict_proba(X[FENSTER_NN:])])
    # KI-Modell: Mittel der Rangplätze (0..1) aller Verfahren
    rk = lambda A: (np.argsort(np.argsort(A, axis=1, kind='stable'), axis=1, kind='stable')) / (n - 1)
    S['ki'] = np.mean([rk(S[x]) for x in ('heiss', 'markov', 'bayes', 'nn', 'zyklus')], axis=0)
    return S


def tipps(A, k):
    o = np.argsort(-A, axis=1, kind='stable')[:, :k] + 1
    return np.sort(o, axis=1)


def treffer(tp, m):
    return np.array([m[t, tp[t] - 1].sum() for t in range(len(m))])


def bewerte(h, n, k):
    ew = k * k / n
    sd = np.sqrt(k * (k / n) * ((n - k) / n) * ((n - k) / (n - 1)))
    mu = float(h.mean()); se = sd / np.sqrt(len(h))
    return {'ziehungen': int(len(h)), 'mittel': round(mu, 4), 'erwartet': round(ew, 4),
            'ki_unten': round(mu - 1.96 * se, 4), 'ki_oben': round(mu + 1.96 * se, 4),
            'p': round(float(stats.norm.sf((mu - ew) / se)), 4)}


def zusatz_ki(rows, spiel):
    """Superzahl bzw. Eurozahlen für den KI-Tipp: Bayes-Bewertung der Zusatzzahlen, je Ziehung nur Vergangenheit."""
    T = len(rows)
    out = []
    if spiel == 'lotto':
        w = np.zeros(10)
        for t in range(T + 1):
            out.append(str(int(np.argmax(w))) if w.sum() else '')
            if t < T and rows[t]['superzahl'] != '':
                w = ZERFALL * w; w[int(rows[t]['superzahl'])] += 1
    else:
        w = np.zeros(12)
        for t in range(T + 1):
            bereich = int(rows[t]['euro_bereich']) if t < T else 12
            sel = np.argsort(-w[:bereich], kind='stable')[:2] + 1
            out.append(' '.join(map(str, sorted(sel.tolist()))))
            if t < T:
                w = ZERFALL * w
                for c in ('e1', 'e2'):
                    w[int(rows[t][c]) - 1] += 1
    return out


def main():
    spiel = sys.argv[1]
    g = SPIELE[spiel]
    rows, m = lade(g)
    daten = [r['datum'] for r in rows]
    T, n, k = len(rows), g['n'], g['k']
    train_end = sum(d <= g['training_bis'] for d in daten)
    S = scores(m, train_end)
    TP = {x: tipps(S[x], k) for x in ('markov', 'bayes', 'nn', 'zyklus', 'ki')}
    idx = lambda von, bis: np.array([i for i, d in enumerate(daten) if von <= d <= bis])
    it, ifn = idx(*g['test']), idx(*g['final'])
    res = []
    for x, tp in TP.items():
        h = treffer(tp[:T], m)
        res.append({'id': x, 'strategie': NAMEN[x][0], 'beschreibung': NAMEN[x][1],
                    'test': bewerte(h[it], n, k), 'final': bewerte(h[ifn], n, k),
                    'naechster_tipp': ' '.join(map(str, TP[x][T]))})
    p = np.array([r['test']['p'] for r in res])
    o = np.argsort(p)
    holm = np.empty_like(p)
    holm[o] = np.minimum(1, np.maximum.accumulate(p[o] * (len(p) - np.arange(len(p)))))
    for r, ph in zip(res, holm):
        r['test']['p_holm'] = round(float(ph), 4)
    out = ROOT / g['out']
    tv, tb = g['test']
    json.dump({'rows': res, 'meta': [{'label': 'modelle.py', 'value': Path(__file__).read_text(), 'type': 'code', 'lang': 'python'},
                                      {'label': 'Eingabe', 'value': f"{g['csv']}; Training bis {g['training_bis']}, Test {tv}–{tb}, Final {g['final'][0]}–{g['final'][1]}"}],
               'test_von': tv, 'test_bis': tb, 'training_bis': g['training_bis']},
              open(out / 'modelle.json', 'w'), ensure_ascii=False, indent=0)

    # KI-Tipp in stand.json und live.json eintragen
    zk = zusatz_ki(rows, spiel)
    stand = json.load(open(out / 'stand.json'))
    s = stand['rows'][0]
    s.setdefault('tipps', {})['ki'] = {'zahlen': ' '.join(map(str, TP['ki'][T])),
                                        ('superzahl' if spiel == 'lotto' else 'euro'): zk[T]}
    json.dump(stand, open(out / 'stand.json', 'w'), ensure_ascii=False, indent=0)
    live = json.load(open(out / 'live.json'))
    pos = {d: i for i, d in enumerate(daten)}
    for r in live['rows']:
        i = pos[r['datum']]
        tp = TP['ki'][i]
        r['ki_tipp'] = ' '.join(map(str, tp))
        r['ki_treffer'] = int(m[i, tp - 1].sum())
        if spiel == 'lotto':
            r['ki_sz_tipp'] = zk[i]
            r['ki_sz_treffer'] = int(zk[i] != '' and zk[i] == rows[i]['superzahl'])
        else:
            r['ki_eu_tipp'] = zk[i]
            r['ki_eu_treffer'] = len(set(zk[i].split()) & {rows[i]['e1'], rows[i]['e2']})
    json.dump(live, open(out / 'live.json', 'w'), ensure_ascii=False, indent=0)
    print(f'fertig Modelle {spiel}: Training bis {g["training_bis"]} ({train_end} Ziehungen), Test {len(it)}, Final {len(ifn)}')
    for r in res:
        print(f"  {r['strategie']:<18} Test Ø {r['test']['mittel']:.3f} (Zufall {r['test']['erwartet']:.3f}) p={r['test']['p']:.3f} Holm={r['test']['p_holm']:.3f} | Final Ø {r['final']['mittel']:.3f} | nächster {r['naechster_tipp']}")
    print('  KI nächster Tipp', s['tipps']['ki'])


if __name__ == '__main__':
    main()
