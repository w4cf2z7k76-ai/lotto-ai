"""Rechnet die LOTTO-AI-Analyse neu und schreibt die Datendateien der App nach site/daten/.

Nutzt die bestehenden Skripte unverändert:
  zufallstests/zufallstests.py  (Häufigkeiten, Chi², Abstände, Monte Carlo)
  backtest/run_backtest.py      (Walk-forward heiße Zahlen, feste Zeiträume)
Neu hier: Live-Test – das im Backtest gewählte Modell (heiss_25) tippt jede Ziehung
nach dem Stichtag 05.12.2026 nur aus der Vergangenheit; so wächst ein echter Test.

Aufruf: python3 -I analyse.py [--sims 100000] [--nur-app  (nur App-Dateien aus vorhandenen Ergebnissen)]
"""
import json, os, shutil, subprocess, sys, datetime as dt
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]   # Wurzel des Repositorys
CSV = ROOT / 'daten/lotto_6aus49_1955-2026.csv'
OUT = ROOT / 'site/daten'   # wird per GitHub Pages ausgeliefert
STICHTAG = '2026-12-05'   # letzte Ziehung vor dem Bau der App; danach beginnt der Live-Test
sys.path.insert(0, str(ROOT / 'backtest'))
import numpy as np, pandas as pd
from lotto_backtest import data, models, stats


def code_meta(inputs):
    return [{'label': 'analyse.py', 'value': Path(__file__).read_text(), 'type': 'code', 'lang': 'python'},
            {'label': 'Eingabe', 'value': inputs}]


def write(name, rows, inputs):
    json.dump({'rows': rows, 'meta': code_meta(inputs)}, open(OUT / name, 'w'), ensure_ascii=False, indent=0)


def sz_tipp(sz, window):
    """Superzahl-Gegenstück zu „heiße Zahlen“: häufigste Superzahl der letzten `window` Ziehungen
    mit Superzahl, bei Gleichstand die kleinere. Nur Vergangenheit, wie beim Live-Test."""
    h = [int(x) for x in sz if x != ''][-window:]
    if not h:
        return ''
    c = np.bincount(h, minlength=10)
    return str(int(np.argmax(c)))


def sz_kalt(sz, window):
    """Seltenste Superzahl der letzten `window` Ziehungen mit Superzahl (Gegenprobe zu sz_tipp)."""
    h = [int(x) for x in sz if x != ''][-window:]
    if not h:
        return ''
    return str(int(np.argmin(np.bincount(h, minlength=10))))


def zufall_tipp(datum):
    """Zufallstipp, fest an das Ziehungsdatum gebunden (Seed = JJJJMMTT): vorher festgelegt, nachprüfbar."""
    rng = np.random.default_rng(int(datum.replace('-', '')))
    return np.sort(rng.choice(49, 6, replace=False) + 1), str(int(rng.integers(10)))


def drei_tipps(m, szs, window, datum):
    zf, zf_sz = zufall_tipp(datum)
    return {'heiss': (models.HotNumbers(window).predict(m), sz_tipp(szs, window)),
            'kalt': (models.ColdNumbers(window).predict(m), sz_kalt(szs, window)),
            'zufall': (zf, zf_sz)}


def naechste_ziehung(letzte):
    d = dt.date.fromisoformat(letzte) + dt.timedelta(days=1)
    while d.weekday() not in (2, 5):   # Mi, Sa
        d += dt.timedelta(days=1)
    return d.isoformat()


def num(x):
    x = float(x)
    return None if np.isnan(x) else x


def main():
    sims = int(sys.argv[sys.argv.index('--sims') + 1]) if '--sims' in sys.argv else 100000
    OUT.mkdir(parents=True, exist_ok=True)
    py = sys.executable
    zt = ROOT / 'zufallstests'
    if '--nur-app' not in sys.argv:
      subprocess.run([py, '-I', str(zt / 'zufallstests.py'), str(CSV), str(zt / 'ergebnisse'),
                    '--sims', str(sims), '--seed', '20261209'], check=True)
      subprocess.run([py, '-I', str(zt / 'grafiken.py'), str(zt / 'ergebnisse')], check=True)
      # ohne -I: run_backtest.py importiert sein Paket aus dem eigenen Ordner
      subprocess.run([py, str(ROOT / 'backtest/run_backtest.py'), '--csv', str(CSV),
                    '--out', str(ROOT / 'backtest/ergebnisse')], check=True, cwd=str(ROOT / 'backtest'))

    df = data.load_draws(str(CSV))
    raw = pd.read_csv(CSV, dtype={'superzahl': 'string'})
    m = data.to_matrix(df)
    n = len(df)
    erg = json.load(open(zt / 'ergebnisse/ergebnis.json'))
    jz = pd.read_csv(zt / 'ergebnisse/je_zahl.csv')

    # je Zahl
    rows = []
    for _, r in jz.iterrows():
        z = int(r.zahl)
        idx = np.where(m[:, z - 1] == 1)[0]
        rows.append({'zahl': z, 'anzahl': int(r.anzahl), 'erwartet': round(erg['erwartung_je_zahl'], 1),
                     'z': round(r.z, 3), 'p_holm': round(r.p_holm, 4),
                     'zuletzt': df.datum.iloc[idx[-1]].strftime('%Y-%m-%d'),
                     'ziehungen_seit': int(n - 1 - idx[-1]),
                     'laengste_pause': int(r.laengster_gap), 'p_laengste_pause': round(r.p_laengster_gap_mc, 4)})
    write('je_zahl.json', rows, 'zufallstests/ergebnisse/je_zahl.csv + daten/' + CSV.name)

    # Tests
    def bew(p):
        return 'unauffällig' if p >= 0.05 else 'auffällig (p < 0,05)'
    t = [
        ('haeufigkeit', 'Häufigkeiten aller 49 Zahlen (Chi², Monte Carlo)', erg['chi2'], erg['p_chi2_mc']),
        ('einzelzahl', 'Stärkste Einzelzahl (max. |z|, Monte Carlo)', erg['max_abs_z'], erg['p_max_abs_z_mc']),
        ('einzelzahl_holm', 'Einzelzahlen, Holm-korrigiert (kleinstes p)', None, erg['min_p_holm_haeufigkeit']),
        ('abstaende', 'Abstände zwischen Auftritten (Summe Chi², Monte Carlo)', erg['gap_chi2_summe'], erg['p_gap_summe_mc']),
        ('laengste_pause', f"Längste Pause: {int(erg['laengster_gap'])} Ziehungen (Zahl {erg['zahl_laengster_gap']})", erg['laengster_gap'], erg['p_laengster_gap_mc']),
    ]
    trows = [{'id': i, 'test': name, 'wert': None if w is None else round(w, 2), 'p': round(p, 4), 'bewertung': bew(p)} for i, name, w, p in t]
    for _, r in pd.read_csv(zt / 'ergebnisse/zeitraeume.csv').iterrows():
        trows.append({'id': 'zeitraum_' + r.zeitraum, 'test': f'Häufigkeiten {r.zeitraum} ({int(r.ziehungen)} Ziehungen)',
                      'wert': round(r.chi2, 2), 'p': round(r.p_korrigiert, 4), 'bewertung': bew(r.p_korrigiert)})
    write('tests.json', trows, f'zufallstests/ergebnisse/ergebnis.json, zeitraeume.csv ({sims} Simulationen, Seed 20261209)')

    # Backtest
    bt = json.load(open(ROOT / 'backtest/ergebnisse/ergebnisse.json'))
    chosen = bt['gewaehlt']
    namen = {'test': 'Test 2021–2025', 'final_2026': 'Final 2026'}
    brows = []
    for key, v in bt['test'].items():
        per, strat = key.split('|')
        brows.append({'abschnitt': namen[per], 'strategie': 'Heiße Zahlen (25)' if strat == chosen else 'Zufallstipp',
                      'ziehungen': v['n_ziehungen'], 'mittel': round(v['mittel_treffer'], 4), 'erwartet': round(v['erwartet'], 4),
                      'ki_unten': round(v['ki95_unten'], 4), 'ki_oben': round(v['ki95_oben'], 4), 'p': round(v['p_einseitig'], 4)})
    tr = bt['training']
    # Live-Test
    window = int(chosen.split('_')[1])
    strat = models.HotNumbers(window)
    assert len(raw) == len(df) and (pd.to_datetime(raw.datum) == df.datum).all(), 'Superzahl-Zuordnung'
    szs = raw.superzahl.fillna('').astype(str).tolist()
    live = []
    for i in np.where(df.datum > pd.Timestamp(STICHTAG))[0]:
        tipp = strat.predict(m[:i])
        gez = df.loc[i, ['z1', 'z2', 'z3', 'z4', 'z5', 'z6']].astype(int).tolist()
        d_i = df.datum.iloc[i].strftime('%Y-%m-%d')
        row = {'datum': d_i, 'gezogen': ' '.join(map(str, gez)), 'sz_gezogen': szs[i]}
        for k, (tp, st) in drei_tipps(m[:i], szs[:i], window, d_i).items():
            pre = '' if k == 'heiss' else k + '_'   # heiß behält die alten Feldnamen
            row.update({pre + 'tipp': ' '.join(map(str, tp)), pre + 'treffer': int(len(set(tp) & set(gez))),
                        pre + 'sz_tipp': st, pre + 'sz_treffer': int(st != '' and st == szs[i])})
        assert list(map(int, row['tipp'].split())) == list(tipp)
        live.append(row)
    nx = strat.predict(m)
    nz = naechste_ziehung(raw.datum.iloc[-1])
    tipps = drei_tipps(m, szs, window, nz)
    nx_sz = tipps['heiss'][1]
    if live:
        v = stats.evaluate_hits(np.array([r['treffer'] for r in live]))
        brows.append({'abschnitt': f'Live seit {dt.date.fromisoformat(STICHTAG):%d.%m.%Y}', 'strategie': 'Heiße Zahlen (25)',
                      'ziehungen': len(live), 'mittel': round(v['mittel_treffer'], 4), 'erwartet': round(v['erwartet'], 4),
                      'ki_unten': num(round(v['ki95_unten'], 4)), 'ki_oben': num(round(v['ki95_oben'], 4)), 'p': num(round(v['p_einseitig'], 4))})
    write('backtest.json', brows, 'backtest/ergebnisse/ergebnisse.json + Live-Rechnung')
    write('live.json', live, f'Modell {chosen}, je Ziehung nur Vergangenheit; Stichtag {STICHTAG}')

    last = raw.iloc[-1]
    stand = [{'ziehungen': n, 'von': raw.datum.iloc[0], 'bis': last.datum, 'wochentag': last.wochentag,
              'zahlen': ' '.join(str(int(last[f'z{k}'])) for k in range(1, 7)),
              'superzahl': '' if pd.isna(last.superzahl) else str(last.superzahl),
              'neu_seit_stichtag': len(live), 'modell': chosen, 'naechster_tipp_modell': ' '.join(map(str, nx)),
              'naechste_superzahl_modell': nx_sz, 'naechste_ziehung': nz,
              'tipps': {k: {'zahlen': ' '.join(map(str, tp)), 'superzahl': st} for k, (tp, st) in tipps.items()},
              'training_p': round(tr['p_monte_carlo'], 4),
              'berechnet': dt.datetime.now(dt.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'), 'simulationen': sims}]
    write('stand.json', stand, 'daten/' + CSV.name)
    shutil.copy(CSV, OUT / 'ziehungen.csv')
    print('fertig:', n, 'Ziehungen bis', last.datum, '| live', len(live))


if __name__ == '__main__':
    main()
