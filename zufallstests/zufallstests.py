"""Zufallstests für LOTTO 6 aus 49: Häufigkeiten, Chi-Quadrat mit Holm, Gap-Analyse,
jeweils kalibriert gegen eine Monte-Carlo-Simulation fairer Ziehungen.

Aufruf: python3 zufallstests.py <csv> <ausgabeordner> [--sims 10000] [--seed 20261209]
Die CSV braucht eine Datumsspalte und sechs Spalten mit den Gewinnzahlen (1..49).
"""
import argparse, json, os, sys
from multiprocessing import Pool
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

K, M = 6, 49
P = K / M
GAP_BINS = 20  # Gaps 1..20 einzeln, >20 als ein Bin


# ---------------------------------------------------------------- Daten
def load(path):
    """Nutzt den Loader des Backtest-Moduls, damit beide Auswertungen dieselbe Einlese-Logik haben."""
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "backtest"))
    from lotto_backtest.data import load_draws, validate
    df = load_draws(path)
    for befund in validate(df):
        print("Datenprüfung:", befund, file=sys.stderr)
    df = df.dropna(subset=["datum"]).reset_index(drop=True)
    X = df[[f"z{i}" for i in range(1, 7)]].to_numpy(int)
    assert X.min() >= 1 and X.max() <= M, "Zahl außerhalb 1..49"
    assert all(len(set(r)) == K for r in X), "Doppelte Zahl in einer Ziehung"
    return df["datum"], X


def indicator(X):
    I = np.zeros((len(X), M), dtype=bool)
    I[np.repeat(np.arange(len(X)), K), X.ravel() - 1] = True
    return I


# ---------------------------------------------------------------- Statistiken
def chi2_freq(counts, n):
    e = n * P
    return ((counts - e) ** 2 / e).sum()


def gap_stats(I):
    """Je Zahl: Chi-Quadrat der Gap-Verteilung gegen Geometrisch(p), längster Gap,
    plus gepooltes Gap-Histogramm."""
    n = len(I)
    probs = P * (1 - P) ** np.arange(GAP_BINS)  # g = 1..20
    probs = np.append(probs, (1 - P) ** GAP_BINS)  # g > 20
    chi = np.empty(M); maxgap = np.empty(M); pooled = np.zeros(GAP_BINS + 1)
    for j in range(M):
        idx = np.flatnonzero(I[:, j])
        g = np.diff(idx)
        h = np.bincount(np.minimum(g, GAP_BINS + 1) - 1, minlength=GAP_BINS + 1)
        exp = probs * len(g)
        chi[j] = ((h - exp) ** 2 / exp).sum()
        # längster Abstand inkl. Rand (vor erstem / nach letztem Auftreten)
        maxgap[j] = max(g.max(initial=0), idx[0] + 1 if len(idx) else n, n - idx[-1] if len(idx) else n)
        pooled += h
    return chi, maxgap, pooled


def simulate(args):
    n, sims, seed = args
    rng = np.random.default_rng(seed)
    out = {"chi2": np.empty(sims), "counts": np.empty((sims, M)), "gapchi": np.empty((sims, M)),
           "maxgap": np.empty((sims, M)), "pooled": np.zeros(GAP_BINS + 1)}
    for s in range(sims):
        I = np.zeros((n, M), dtype=bool)
        pick = np.argpartition(rng.random((n, M)), K, axis=1)[:, :K]
        np.put_along_axis(I, pick, True, axis=1)
        c = I.sum(0)
        out["counts"][s] = c
        out["chi2"][s] = chi2_freq(c, n)
        gc, mg, pl = gap_stats(I)
        out["gapchi"][s] = gc; out["maxgap"][s] = mg; out["pooled"] += pl
    return out


def run_mc(n, sims, seed, workers=4):
    ss = np.random.SeedSequence(seed)
    chunks = [sims // workers + (i < sims % workers) for i in range(workers)]
    seeds = [int(c.generate_state(1)[0]) for c in ss.spawn(workers)]
    with Pool(workers) as pool:
        parts = pool.map(simulate, [(n, c, s) for c, s in zip(chunks, seeds)])
    return {k: (sum(p[k] for p in parts) if k == "pooled" else np.concatenate([p[k] for p in parts]))
            for k in parts[0]}


def holm(p):
    p = np.asarray(p); order = np.argsort(p); m = len(p)
    adj = np.empty(m); running = 0
    for r, i in enumerate(order):
        running = max(running, min(1, (m - r) * p[i])); adj[i] = running
    return adj


def mc_p(obs, sim_vals, upper=True):
    sim_vals = np.asarray(sim_vals)
    k = (sim_vals >= obs).sum() if upper else (sim_vals <= obs).sum()
    return (k + 1) / (len(sim_vals) + 1)


# ---------------------------------------------------------------- Analyse
def analyse(dates, X, sims, seed):
    n = len(X); I = indicator(X)
    counts = I.sum(0); e = n * P; sd = np.sqrt(n * P * (1 - P))
    z = (counts - e) / sd
    # exakter Zweiseiten-Binomialtest je Zahl (Randverteilung exakt Bin(n, 6/49))
    p_bin = np.array([stats.binomtest(int(c), n, P).pvalue for c in counts])
    p_holm = holm(p_bin)

    chi = chi2_freq(counts, n)
    # Korrektur für Abhängigkeit innerhalb einer Ziehung: X² * 48/43 ~ chi²(48)
    p_chi_asym = stats.chi2.sf(chi * (M - 1) / (M - K), M - 1)

    gapchi, maxgap, pooled = gap_stats(I)
    p_gap_num = stats.chi2.sf(gapchi, GAP_BINS)
    p_gap_holm = holm(p_gap_num)

    mc = run_mc(n, sims, seed)
    res = {
        "n_ziehungen": n, "von": str(dates.iloc[0].date()), "bis": str(dates.iloc[-1].date()),
        "erwartung_je_zahl": e, "sd_je_zahl": sd,
        "chi2": chi, "p_chi2_asymptotisch_korrigiert": p_chi_asym,
        "p_chi2_mc": mc_p(chi, mc["chi2"]),
        "min_p_holm_haeufigkeit": float(p_holm.min()),
        "max_abs_z": float(np.abs(z).max()),
        "p_max_abs_z_mc": mc_p(np.abs(z).max(), np.abs((mc["counts"] - e) / sd).max(1)),
        "gap_chi2_summe": float(gapchi.sum()), "p_gap_summe_mc": mc_p(gapchi.sum(), mc["gapchi"].sum(1)),
        "min_p_holm_gap": float(p_gap_holm.min()),
        "p_gap_max_einzel_mc": mc_p(gapchi.max(), mc["gapchi"].max(1)),
        "laengster_gap": float(maxgap.max()), "zahl_laengster_gap": int(maxgap.argmax() + 1),
        "p_laengster_gap_mc": mc_p(maxgap.max(), mc["maxgap"].max(1)),
        "sims": sims, "seed": seed,
    }
    per = pd.DataFrame({
        "zahl": np.arange(1, M + 1), "anzahl": counts, "z": z, "p_binomial": p_bin, "p_holm": p_holm,
        "mc_p025": np.percentile(mc["counts"], 2.5, axis=0), "mc_p975": np.percentile(mc["counts"], 97.5, axis=0),
        "gap_chi2": gapchi, "p_gap": p_gap_num, "p_gap_holm": p_gap_holm, "laengster_gap": maxgap,
        "p_laengster_gap_mc": [mc_p(maxgap[j], mc["maxgap"][:, j]) for j in range(M)],
    })
    return res, per, mc, pooled


def periods(dates, X):
    rows = []
    for lab, a, b in [("1955–2015", 1955, 2015), ("2016–2020", 2016, 2020),
                      ("2021–2025", 2021, 2025), ("2026", 2026, 2026)]:
        m = (dates.dt.year >= a) & (dates.dt.year <= b)
        if m.sum() < 50: continue
        c = indicator(X[m.to_numpy()]).sum(0); n = int(m.sum())
        chi = chi2_freq(c, n)
        rows.append({"zeitraum": lab, "ziehungen": n, "chi2": chi,
                     "p_korrigiert": stats.chi2.sf(chi * (M - 1) / (M - K), M - 1)})
    return pd.DataFrame(rows)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("csv"); ap.add_argument("out")
    ap.add_argument("--sims", type=int, default=10000); ap.add_argument("--seed", type=int, default=20261209)
    a = ap.parse_args()
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    dates, X = load(a.csv)
    res, per, mc, pooled = analyse(dates, X, a.sims, a.seed)
    per.to_csv(out / "je_zahl.csv", index=False)
    periods(dates, X).to_csv(out / "zeitraeume.csv", index=False)
    np.savez_compressed(out / "mc.npz", **mc, pooled_obs=pooled)
    (out / "ergebnis.json").write_text(json.dumps(res, indent=2, ensure_ascii=False, default=float))
    print(json.dumps(res, indent=2, ensure_ascii=False, default=float))
