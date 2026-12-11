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
    'woche': ('Wochenmuster', 'Zahlen, die in derselben Kalenderwoche früherer Jahre am häufigsten kamen'),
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


def kw(datum):
    import datetime as dt
    return dt.date.fromisoformat(datum).isocalendar()[1]


def wochenmuster(m, daten, naechste):
    """Zählt je Ziehung t, wie oft jede Zahl in derselben Kalenderwoche früherer Ziehungen kam (nur Vergangenheit).
    Zeile T = nächste Ziehung."""
    T, n = m.shape
    W = np.zeros((T + 1, n))
    acc = {}
    for t in range(T + 1):
        w = kw(daten[t] if t < T else naechste)
        W[t] = acc.get(w, np.zeros(n))
        if t < T:
            acc[w] = W[t] + m[t]
    return W


def wochen_zusatz(rows, spiel, naechste):
    """Superzahl bzw. Eurozahlen nach demselben Wochenmuster; Liste 0..T als Text."""
    T = len(rows)
    acc, out = {}, []
    for t in range(T + 1):
        d = rows[t]['datum'] if t < T else naechste
        w = kw(d)
        c = acc.get(w, np.zeros(12 if spiel == 'ej' else 10))
        if spiel == 'lotto':
            out.append(str(int(np.argmax(c))) if c.sum() else '')
        else:
            b = int(rows[t]['euro_bereich']) if t < T else 12
            out.append(' '.join(str(int(j) + 1) for j in np.sort(np.argsort(-c[:b], kind='stable')[:2])) if c.sum() else '')
        if t < T:
            c = c.copy()
            if spiel == 'lotto':
                if rows[t]['superzahl'] != '':
                    c[int(rows[t]['superzahl'])] += 1
            else:
                c[int(rows[t]['e1']) - 1] += 1; c[int(rows[t]['e2']) - 1] += 1
            acc[w] = c
    return out


WOCHE_AB = '2026-12-11'    # „Wochenmuster“ eingeführt; Live-Test zählt danach
SELTEN_AB = '2026-12-10'   # „Seltene Kombination“ eingeführt; Live-Test zählt danach
BELIEBT = {7, 9, 11, 13, 17, 19, 3}   # in Umfragen und Auswertungen besonders oft getippte „Glückszahlen“


def selten(n, k, cols, letzte, heiss, datum, euro_bereich=None):
    """„Seltene Kombination“: gleiche Gewinnchance wie jeder Tipp, aber ein Muster, das wenige Leute spielen.

    Wer gewinnt, teilt den Gewinn mit allen, die dieselben Zahlen haben. Darum meidet dieser Tipp, was
    erfahrungsgemäß viele tippen: Geburtstage (Zahlen bis 31), Glückszahlen wie 7, Reihen (1-2-3, 5-10-15),
    gerade Linien auf dem Tippschein, die Zahlen der letzten Ziehung und die veröffentlichten heißen Zahlen.
    Zufall mit Seed = Ziehungsdatum, also vorher festgelegt und nachprüfbar.
    """
    rng = np.random.default_rng(int(datum.replace('-', '')) + 7)
    for _ in range(100000):
        z = np.sort(rng.choice(n, k, replace=False) + 1)
        if (z > 31).sum() < k - 2:                     # höchstens 2 „Geburtstagszahlen“
            continue
        if len(set(z) & BELIEBT) > 0 or len(set(z) & set(letzte)) > 0 or len(set(z) & set(heiss)) > 1:
            continue
        d = np.diff(z)
        if (d == 1).sum() > 1 or any(d[i] == d[i + 1] for i in range(len(d) - 1)):   # keine Reihen/Abstände
            continue
        reihe, spalte = (z - 1) // cols, (z - 1) % cols
        if np.bincount(reihe).max() > 2 or np.bincount(spalte).max() > 2:            # keine Linien auf dem Schein
            continue
        if len(set(z % 10)) < k - 1:                    # nicht lauter gleiche Endziffern
            continue
        break
    eu = ''
    if euro_bereich:
        for _ in range(1000):
            e = np.sort(rng.choice(euro_bereich, 2, replace=False) + 1)
            if e.max() >= 9 and e[1] - e[0] != 1 and 7 not in e:   # viele nehmen kleine Zahlen und die 7
                break
        eu = ' '.join(map(str, e))
    return z, eu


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


def zusatz(rows, spiel, training_bis):
    """Superzahl (0–9) bzw. Eurozahlen (2 aus 8/10/12) mit denselben Verfahren wie die Hauptzahlen.

    Die Zusatzzahlen werden als eigene kleine Ziehungsreihe behandelt (bei Lotto erst ab 1991, als es die
    Superzahl gibt) und mit scores() bewertet. Ergebnis: je Verfahren eine Liste mit dem Tipp für jede
    Ziehung 0..T (Index T = nächste Ziehung), als Text; '' wenn es noch keine Zusatzzahl gab.
    """
    T = len(rows)
    if spiel == 'lotto':
        idx = [i for i, r in enumerate(rows) if r['superzahl'] != '']
        mz = np.zeros((len(idx), 10), dtype=bool)
        mz[np.arange(len(idx)), [int(rows[i]['superzahl']) for i in idx]] = True
        kz, label = 1, lambda j: str(j)          # Spalte j = Superzahl j
        bereich = lambda t: 10
    else:
        idx = list(range(T))
        mz = np.zeros((T, 12), dtype=bool)
        for i in idx:
            mz[i, [int(rows[i]['e1']) - 1, int(rows[i]['e2']) - 1]] = True
        kz, label = 2, lambda j: str(j + 1)
        bereich = lambda t: int(rows[t]['euro_bereich']) if t < T else 12
    tr_end = sum(rows[i]['datum'] <= training_bis for i in idx)
    Sz = scores(mz, tr_end)
    pos = np.searchsorted(idx, np.arange(T + 1))     # Zeile in Sz = Anzahl Zusatz-Ziehungen vor t
    out = {}
    for x in ('heiss', 'markov', 'bayes', 'nn', 'zyklus', 'ki'):
        tips = []
        for t in range(T + 1):
            if pos[t] == 0:
                tips.append(''); continue
            sc = Sz[x][pos[t]][:bereich(t)] if spiel == 'ej' else Sz[x][pos[t]]
            sel = np.sort(np.argsort(-sc, kind='stable')[:kz])
            tips.append(' '.join(label(int(j)) for j in sel))
        out[x] = tips
    return out


def zusatz_treffer(tip, rows, t, spiel):
    if tip == '':
        return None
    if spiel == 'lotto':
        return None if rows[t]['superzahl'] == '' else int(tip == rows[t]['superzahl'])
    return len(set(tip.split()) & {rows[t]['e1'], rows[t]['e2']})


def main():
    spiel = sys.argv[1]
    g = SPIELE[spiel]
    rows, m = lade(g)
    daten = [r['datum'] for r in rows]
    T, n, k = len(rows), g['n'], g['k']
    train_end = sum(d <= g['training_bis'] for d in daten)
    S = scores(m, train_end)
    TP = {x: tipps(S[x], k) for x in ('markov', 'bayes', 'nn', 'zyklus', 'ki')}
    naechste = json.load(open(ROOT / g['out'] / 'stand.json'))['rows'][0]['naechste_ziehung']
    TP['woche'] = tipps(wochenmuster(m, daten, naechste), k)
    idx = lambda von, bis: np.array([i for i, d in enumerate(daten) if von <= d <= bis])
    it, ifn = idx(*g['test']), idx(*g['final'])
    ZK = zusatz(rows, spiel, g['training_bis'])
    ZK['woche'] = wochen_zusatz(rows, spiel, naechste)
    def zus_stat(x, ii):
        h = [zusatz_treffer(ZK[x][i], rows, i, spiel) for i in ii]
        h = [v for v in h if v is not None]
        if spiel == 'lotto':
            ew = 0.1
        else:
            ew = float(np.mean([4 / int(rows[i]['euro_bereich']) for i in ii]))
        return {'mittel': round(float(np.mean(h)), 4) if h else None, 'erwartet': round(ew, 4)}
    res = []
    for x, tp in TP.items():
        h = treffer(tp[:T], m)
        res.append({'id': x, 'strategie': NAMEN[x][0], 'beschreibung': NAMEN[x][1],
                    'test': bewerte(h[it], n, k), 'final': bewerte(h[ifn], n, k),
                    'zusatz_test': zus_stat(x, it),
                    'naechster_tipp': ' '.join(map(str, TP[x][T])), 'naechster_zusatz': ZK[x][T]})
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

    # Seltene Kombination je Ziehung (braucht nur Vergangenheit: letzte Ziehung, heiße Zahlen)
    cols = 7 if spiel == 'lotto' else 10
    HT = tipps(S['heiss'], k)
    def sel(t):
        d = daten[t] if t < T else naechste
        eb = (int(rows[t]['euro_bereich']) if t < T else 12) if spiel == 'ej' else None
        letzte = np.flatnonzero(m[t - 1]) + 1 if t > 0 else []
        return selten(n, k, cols, letzte, HT[t], d, eb)

    # KI-Tipp in stand.json und live.json eintragen
    zk = ZK['ki']
    stand = json.load(open(out / 'stand.json'))
    s = stand['rows'][0]
    naechste = s['naechste_ziehung']
    s.setdefault('tipps', {})['ki'] = {'zahlen': ' '.join(map(str, TP['ki'][T])),
                                        ('superzahl' if spiel == 'lotto' else 'euro'): zk[T]}
    s['tipps']['woche'] = {'zahlen': ' '.join(map(str, TP['woche'][T])),
                           ('superzahl' if spiel == 'lotto' else 'euro'): ZK['woche'][T]}
    sz_, se_ = sel(T)
    s['tipps']['selten'] = {'zahlen': ' '.join(map(str, sz_)), ('superzahl' if spiel == 'lotto' else 'euro'): se_}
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
        for f in ('selten_tipp', 'selten_treffer', 'selten_eu_tipp', 'selten_eu_treffer',
                  'woche_tipp', 'woche_treffer', 'woche_sz_tipp', 'woche_sz_treffer', 'woche_eu_tipp', 'woche_eu_treffer'):
            r.pop(f, None)
        if r['datum'] >= WOCHE_AB:   # Tipp seit 11.12. morgens sichtbar, also zählt schon die EJ-Ziehung am 11.12.
            wt, wz = TP['woche'][i], ZK['woche'][i]
            r['woche_tipp'] = ' '.join(map(str, wt))
            r['woche_treffer'] = int(m[i, wt - 1].sum())
            zf = 'sz' if spiel == 'lotto' else 'eu'
            r[f'woche_{zf}_tipp'] = wz
            r[f'woche_{zf}_treffer'] = zusatz_treffer(wz, rows, i, spiel) or 0
        if r['datum'] <= SELTEN_AB:   # erst ab Einführung zählen: vorher wurde der Tipp nicht angezeigt
            continue
        st, se = sel(i)
        r['selten_tipp'] = ' '.join(map(str, st))
        r['selten_treffer'] = int(m[i, st - 1].sum())
        if spiel == 'ej':
            r['selten_eu_tipp'] = se
            r['selten_eu_treffer'] = len(set(se.split()) & {rows[i]['e1'], rows[i]['e2']})
    json.dump(live, open(out / 'live.json', 'w'), ensure_ascii=False, indent=0)
    print(f'fertig Modelle {spiel}: Training bis {g["training_bis"]} ({train_end} Ziehungen), Test {len(it)}, Final {len(ifn)}')
    for r in res:
        print(f"  {r['strategie']:<18} Zusatz {r['naechster_zusatz']} (Test Ø {r['zusatz_test']['mittel']} vs {r['zusatz_test']['erwartet']})")
        print(f"  {r['strategie']:<18} Test Ø {r['test']['mittel']:.3f} (Zufall {r['test']['erwartet']:.3f}) p={r['test']['p']:.3f} Holm={r['test']['p_holm']:.3f} | Final Ø {r['final']['mittel']:.3f} | nächster {r['naechster_tipp']}")
    print('  KI nächster Tipp', s['tipps']['ki'])
    print('  Seltene Kombination', s['tipps']['selten'])
    print('  Wochenmuster', s['tipps']['woche'])


if __name__ == '__main__':
    main()
