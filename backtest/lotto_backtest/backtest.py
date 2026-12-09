"""Walk-forward-Backtest mit strikt chronologischer Trennung."""
from __future__ import annotations

import numpy as np
import pandas as pd

from .data import to_matrix
from .models import Strategy

# Aufteilung laut Projektplan (PDF S. 4)
PERIODS = {
    "training": ("1955-01-01", "2015-12-31"),
    "validierung": ("2016-01-01", "2020-12-31"),
    "test": ("2021-01-01", "2025-12-31"),
    "final_2026": ("2026-01-01", "2026-12-31"),
}


def run(df: pd.DataFrame, strategy: Strategy, period: str) -> pd.DataFrame:
    """Für jede Ziehung im Zeitraum: Tipp aus allen VORHERIGEN Ziehungen, dann Treffer zählen.

    ANNAHME A4: Das Modell darf die gesamte Historie vor dem Testzeitpunkt nutzen
    (expandierendes Fenster, also auch frühere Validierungs-/Testdaten). Gelernt
    wird aber nichts aus dem jeweiligen Testzeitraum selbst, außer dem, was zum
    Zeitpunkt der Ziehung bereits bekannt war.
    """
    start, end = (pd.Timestamp(x) for x in PERIODS[period])
    m = to_matrix(df)
    idx = np.where((df["datum"] >= start) & (df["datum"] <= end))[0]
    rows = []
    for i in idx:
        if i == 0:
            continue
        tip = strategy.predict(m[:i])
        hits = int(m[i, tip - 1].sum())
        rows.append({"datum": df["datum"].iat[i], "tipp": " ".join(map(str, tip)), "treffer": hits})
    return pd.DataFrame(rows)
