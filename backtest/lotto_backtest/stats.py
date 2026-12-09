"""Statistik für Trefferzahlen unter der Nullhypothese fairer Ziehungen."""
from __future__ import annotations

import numpy as np
from scipy import stats

# Treffer K eines festen 6er-Tipps: hypergeometrisch(N=49, K=6, n=6)
HYPER = stats.hypergeom(49, 6, 6)
EXPECTED = HYPER.mean()          # 36/49 ≈ 0,7347
VARIANCE = HYPER.var()           # ≈ 0,5776
PMF = HYPER.pmf(np.arange(7))


def evaluate_hits(hits: np.ndarray) -> dict:
    """Vergleicht beobachtete Treffer mit der hypergeometrischen Erwartung.

    Unter H0 sind die Treffer je Ziehung unabhängig und identisch verteilt,
    egal welche Strategie den Tipp aus der Vergangenheit bildet.
    """
    n = len(hits)
    mean = float(hits.mean())
    se = float(np.sqrt(VARIANCE / n))
    z = (mean - EXPECTED) / se
    p_one_sided = float(stats.norm.sf(z))  # H1: mehr Treffer als Zufall
    counts = np.bincount(hits, minlength=7)
    # Klassen 3..6 zusammenfassen, damit erwartete Häufigkeiten nicht zu klein werden
    obs = np.array([counts[0], counts[1], counts[2], counts[3:].sum()])
    exp = n * np.array([PMF[0], PMF[1], PMF[2], PMF[3:].sum()])
    chi2, p_chi2 = stats.chisquare(obs, exp)
    return {
        "n_ziehungen": n,
        "mittel_treffer": mean,
        "erwartet": EXPECTED,
        "differenz": mean - EXPECTED,
        "ki95_unten": mean - 1.96 * se,
        "ki95_oben": mean + 1.96 * se,
        "z": z,
        "p_einseitig": p_one_sided,
        "chi2": float(chi2),
        "p_chi2": float(p_chi2),
        "verteilung": counts.tolist(),
        "anteil_3plus": float(counts[3:].sum() / n),
        "erwartet_3plus": float(PMF[3:].sum()),
    }


def holm(pvalues: list[float]) -> list[float]:
    """Holm-Bonferroni-adjustierte p-Werte."""
    p = np.asarray(pvalues)
    m = len(p)
    order = np.argsort(p)
    adj = np.empty(m)
    running = 0.0
    for rank, idx in enumerate(order):
        running = max(running, (m - rank) * p[idx])
        adj[idx] = min(1.0, running)
    return adj.tolist()
