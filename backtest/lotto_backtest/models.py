"""Tipp-Strategien. Jede Strategie sieht nur die Ziehungen VOR dem Testzeitpunkt.

predict(history) erhält die binäre Matrix aller bisher bekannten Ziehungen
(Zeilen chronologisch) und gibt sechs Zahlen (1..49) zurück.
ANNAHME A3: Gleichstände werden zugunsten der kleineren Zahl aufgelöst
(deterministisch, reproduzierbar).
"""
from __future__ import annotations

import numpy as np


class Strategy:
    name = "basis"

    def predict(self, history: np.ndarray) -> np.ndarray:
        raise NotImplementedError


def _top6(scores: np.ndarray) -> np.ndarray:
    # stabile Sortierung: bei Gleichstand gewinnt die kleinere Zahl
    order = np.argsort(-scores, kind="stable")
    return np.sort(order[:6] + 1)


class HotNumbers(Strategy):
    """Die sechs häufigsten Zahlen der letzten `window` Ziehungen (None = alle)."""

    def __init__(self, window: int | None = None):
        self.window = window
        self.name = f"heiss_{window if window else 'alle'}"

    def predict(self, history):
        h = history if self.window is None else history[-self.window:]
        return _top6(h.sum(axis=0).astype(float))


class ColdNumbers(Strategy):
    """Die sechs seltensten Zahlen der letzten `window` Ziehungen (Gegenprobe)."""

    def __init__(self, window: int | None = None):
        self.window = window
        self.name = f"kalt_{window if window else 'alle'}"

    def predict(self, history):
        h = history if self.window is None else history[-self.window:]
        return _top6(-h.sum(axis=0).astype(float))


class RandomTip(Strategy):
    """Zufallstipp mit festem Seed (Referenz)."""

    def __init__(self, seed: int = 2026):
        self.rng = np.random.default_rng(seed)
        self.name = "zufall"

    def predict(self, history):
        return np.sort(self.rng.choice(49, 6, replace=False) + 1)
