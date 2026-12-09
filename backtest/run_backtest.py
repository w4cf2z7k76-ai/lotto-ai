"""LOTTO AI – Backtest heiße Zahlen (erste Version).

Aufruf:
  python run_backtest.py --csv ../daten/lotto.csv      # echte Daten
  python run_backtest.py --simulate                   # faire Ersatzdaten zum Testen

Ablauf (vorab festgelegt, PDF S. 4):
  1. Daten laden und prüfen
  2. Training 1955–2015: Häufigkeiten gegen faire Simulation (globaler Test)
  3. Validierung 2016–2020: alle Kandidaten-Modelle, Holm-Korrektur, bestes wählen
  4. Test 2021–2025: NUR das gewählte Modell + Zufallsreferenz
  5. Final 2026: dito, einmalig, ohne Rückkopplung in die Modellwahl
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os

import numpy as np
import pandas as pd

from lotto_backtest import data, models, stats, backtest

WINDOWS = [10, 25, 50, 100, 250, 500, None]   # ANNAHME A5: Kandidaten-Fenster
SEED = 2026


def frequency_test(m: np.ndarray, n_sim: int = 2000, seed: int = SEED) -> dict:
    """Globaler Test: Streuung der 49 Häufigkeiten gegen faire Monte-Carlo-Ziehungen.

    Die Statistik ist die Chi-Quadrat-Summe; kalibriert per Simulation, weil die
    Zahlen innerhalb einer Ziehung abhängig sind (ohne Zurücklegen).
    """
    n = m.shape[0]
    exp = n * 6 / 49
    obs_counts = m.sum(axis=0)
    stat = float(((obs_counts - exp) ** 2 / exp).sum())
    rng = np.random.default_rng(seed)
    sims = np.empty(n_sim)
    for s in range(n_sim):
        # n Ziehungen 6 aus 49 ohne Zurücklegen: argsort von Zufallswerten
        draws = np.argpartition(rng.random((n, 49)), 6, axis=1)[:, :6]
        c = np.bincount(draws.ravel(), minlength=49)
        sims[s] = ((c - exp) ** 2 / exp).sum()
    p = float((np.sum(sims >= stat) + 1) / (n_sim + 1))
    z = (obs_counts - exp) / np.sqrt(n * 6 / 49 * 43 / 49)
    return {"n_ziehungen": n, "chi2": stat, "p_monte_carlo": p, "n_sim": n_sim,
            "max_z": float(z.max()), "zahl_max_z": int(z.argmax() + 1),
            "min_z": float(z.min()), "zahl_min_z": int(z.argmin() + 1)}


def fmt(x, d=4):
    return f"{x:.{d}f}".replace(".", ",")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--csv")
    ap.add_argument("--simulate", action="store_true")
    ap.add_argument("--out", default="ergebnisse")
    ap.add_argument("--n-sim", type=int, default=2000)
    a = ap.parse_args()
    if not a.csv and not a.simulate:
        ap.error("--csv oder --simulate angeben")

    df = data.simulate_fair() if a.simulate else data.load_draws(a.csv)
    quelle = "SIMULIERTE faire Ersatzdaten" if a.simulate else os.path.abspath(a.csv)
    issues = data.validate(df)
    os.makedirs(a.out, exist_ok=True)

    # 2. Training / explorativ
    tr_start, tr_end = (pd.Timestamp(x) for x in backtest.PERIODS["training"])
    tr = df[(df.datum >= tr_start) & (df.datum <= tr_end)]
    freq = frequency_test(data.to_matrix(tr), a.n_sim)

    # 3. Validierung
    cands = [models.HotNumbers(w) for w in WINDOWS] + [models.ColdNumbers(w) for w in WINDOWS]
    val = []
    for c in cands:
        hits = backtest.run(df, c, "validierung")["treffer"].to_numpy()
        val.append({"modell": c.name, **stats.evaluate_hits(hits)})
    adj = stats.holm([v["p_einseitig"] for v in val])
    for v, p in zip(val, adj):
        v["p_holm"] = p
    best = max(range(len(cands)), key=lambda i: val[i]["mittel_treffer"])
    chosen = cands[best]

    # 4./5. Test und Final – nur gewähltes Modell + Zufallsreferenz
    results = {}
    for period in ("test", "final_2026"):
        for strat in (chosen, models.RandomTip(SEED)):
            res = backtest.run(df, strat, period)
            if res.empty:
                continue
            res.to_csv(os.path.join(a.out, f"treffer_{period}_{strat.name}.csv"), index=False)
            results[(period, strat.name)] = stats.evaluate_hits(res["treffer"].to_numpy())

    # Bericht
    L = []
    L.append("# LOTTO AI – Backtest heiße Zahlen\n")
    L.append(f"Erstellt: {dt.date.today():%d.%m.%Y} · Datenquelle: {quelle}  ")
    L.append(f"Ziehungen gesamt: {len(df)} ({df.datum.min():%d.%m.%Y} bis {df.datum.max():%d.%m.%Y})\n")
    if a.simulate:
        L.append("> **Achtung:** Dies ist ein Lauf auf simulierten fairen Ziehungen. Er prüft nur, "
                 "ob das Gerüst richtig rechnet. Aussagen über echte Lottoziehungen sind daraus nicht möglich.\n")
    L.append("## 1. Datenprüfung\n")
    L.append("Keine Auffälligkeiten.\n" if not issues else "\n".join(f"- {i}" for i in issues) + "\n")
    L.append("## 2. Training 1955–2015: Häufigkeiten gegen fairen Zufall\n")
    L.append(f"{freq['n_ziehungen']} Ziehungen, Chi² = {fmt(freq['chi2'],1)}, "
             f"p (Monte-Carlo, {freq['n_sim']} Simulationen) = {fmt(freq['p_monte_carlo'],3)}. "
             f"Größte Abweichung nach oben: Zahl {freq['zahl_max_z']} (z = {fmt(freq['max_z'],2)}), "
             f"nach unten: Zahl {freq['zahl_min_z']} (z = {fmt(freq['min_z'],2)}).\n")
    L.append("## 3. Validierung 2016–2020: Modellauswahl\n")
    L.append(f"Erwartung pro Tipp bei fairem Zufall: {fmt(stats.EXPECTED)} Treffer. "
             "Einseitiger z-Test (mehr Treffer als Zufall), Holm-korrigiert über alle "
             f"{len(cands)} Kandidaten.\n")
    L.append("| Modell | Ziehungen | Ø Treffer | 95 %-KI | p | p (Holm) |")
    L.append("|---|---:|---:|---|---:|---:|")
    for v in val:
        L.append(f"| {v['modell']} | {v['n_ziehungen']} | {fmt(v['mittel_treffer'])} | "
                 f"{fmt(v['ki95_unten'],3)} – {fmt(v['ki95_oben'],3)} | {fmt(v['p_einseitig'],3)} | {fmt(v['p_holm'],3)} |")
    L.append(f"\nGewählt (höchster Ø auf Validierung): **{chosen.name}**. "
             "Die Wahl des Besten unter 14 Kandidaten ist selbst ein Mehrfachtest; "
             "deshalb zählt nur das Ergebnis auf den folgenden, unberührten Zeiträumen.\n")
    L.append("## 4. Test 2021–2025 und Final 2026\n")
    L.append("| Zeitraum | Modell | Ziehungen | Ø Treffer | 95 %-KI | p einseitig | Anteil ≥ 3 (erw. "
             f"{fmt(stats.PMF[3:].sum()*100,2)} %) | Verteilung 0–6 |")
    L.append("|---|---|---:|---:|---|---:|---:|---|")
    for (period, name), r in results.items():
        L.append(f"| {period} | {name} | {r['n_ziehungen']} | {fmt(r['mittel_treffer'])} | "
                 f"{fmt(r['ki95_unten'],3)} – {fmt(r['ki95_oben'],3)} | {fmt(r['p_einseitig'],3)} | "
                 f"{fmt(r['anteil_3plus']*100,2)} % | {r['verteilung']} |")
    L.append("\n## 5. Bewertung\n")
    tr_ = results.get(("test", chosen.name))
    if tr_:
        sig = tr_["p_einseitig"] < 0.05
        L.append(("Auf dem Testzeitraum liegt das gewählte Modell signifikant über der Zufallserwartung "
                  "(p < 0,05). Das muss im Final-Zeitraum und mit unabhängigen Daten bestätigt werden."
                  if sig else
                  "Auf dem Testzeitraum zeigt das gewählte Modell keinen signifikanten Vorteil gegenüber "
                  "der Zufallserwartung von 0,735 Treffern. Die Nullhypothese fairer, unabhängiger "
                  "Ziehungen bleibt bestehen.") + "\n")
    rob = stats.evaluate_hits(backtest.run(df, chosen, "training")["treffer"].to_numpy())
    L.append("## 6. Gegenprobe: gewähltes Modell im Trainingszeitraum\n")
    L.append(f"{chosen.name} auf 1955–2015 (walk-forward, {rob['n_ziehungen']} Ziehungen): "
             f"Ø {fmt(rob['mittel_treffer'])} Treffer, 95 %-KI {fmt(rob['ki95_unten'],3)} – "
             f"{fmt(rob['ki95_oben'],3)}, p einseitig = {fmt(rob['p_einseitig'],3)}. "
             "Ein echter, stabiler Effekt müsste auch hier sichtbar sein. Diese Gegenprobe "
             "wurde erst nach dem Testlauf ergänzt und ist daher explorativ.\n")
    L.append("## Annahmen (erste Version)\n")
    L.append("- A1: CSV-Format: Datumsspalte + sechs Zahlenspalten; Superzahl/Zusatzzahl ignoriert.\n"
             "- A2: Datei enthält nur 6-aus-49-Ziehungen (So bis 1965, dann Sa, ab Dez. 2000 zusätzlich Mi; kein altes Mittwochslotto).\n"
             "- A3: Gleichstände bei Häufigkeiten → kleinere Zahl gewinnt.\n"
             "- A4: Expandierendes Fenster: pro Ziehung wird alles davor Bekannte genutzt.\n"
             "- A5: Kandidaten: heiße und kalte Zahlen mit Fenstern 10, 25, 50, 100, 250, 500 und alle Ziehungen.\n"
             "- A6: Ein Tipp pro Ziehung; Superzahl, Gewinnklassen und Geldwerte nicht bewertet.\n"
             "- A7: Mittelwert-Test per Normalapproximation (bei > 500 Ziehungen unkritisch); "
             "Verteilung per Chi² mit Klassen 0, 1, 2, ≥ 3.\n")
    with open(os.path.join(a.out, "bericht.md"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(L))
    with open(os.path.join(a.out, "ergebnisse.json"), "w", encoding="utf-8") as fh:
        json.dump({"quelle": quelle, "datenpruefung": issues, "training": freq, "validierung": val,
                   "gewaehlt": chosen.name,
                   "test": {f"{p}|{n}": r for (p, n), r in results.items()}}, fh, indent=2, default=str)
    print("\n".join(L))


if __name__ == "__main__":
    main()
