"""Datenimport und Datenprüfung.

ANNAHME A1: Die CSV hat eine Datumsspalte und sechs Spalten mit den Gewinnzahlen.
Erkannt werden Spaltennamen wie datum/date und z1..z6, zahl1..zahl6, n1..n6 oder
die ersten sechs rein numerischen Spalten nach dem Datum. Superzahl/Zusatzzahl
werden ignoriert.
ANNAHME A2: Die Datei enthält ausschließlich 6-aus-49-Ziehungen (keine
Mittwochs-Ziehungen „7 aus 38“ vor 1982). Das prüft der Daten-Thread.
"""
from __future__ import annotations

import re
import numpy as np
import pandas as pd

N_MAX = 49
K = 6


def _find_number_columns(df: pd.DataFrame, date_col: str) -> list[str]:
    patterns = [r"^z(ahl)?_?([1-6])$", r"^n(r|um)?_?([1-6])$", r"^gewinnzahl_?([1-6])$",
                r"^lz_?([1-6])$", r"^([1-6])$", r"^ball_?([1-6])$"]
    lower = {c: c.lower().strip() for c in df.columns}
    for pat in patterns:
        cols = [c for c in df.columns if re.match(pat, lower[c])]
        if len(cols) == 6:
            return sorted(cols, key=lambda c: int(re.findall(r"([1-6])$", lower[c])[0]))
    numeric = [c for c in df.columns if c != date_col and pd.api.types.is_numeric_dtype(df[c])]
    if len(numeric) >= 6:
        return numeric[:6]
    raise ValueError(f"Konnte sechs Zahlenspalten nicht erkennen: {list(df.columns)}")


def load_draws(path: str) -> pd.DataFrame:
    """Liest die CSV und gibt DataFrame mit Spalten datum, z1..z6 (sortiert) zurück."""
    with open(path, encoding="utf-8-sig") as fh:
        head = fh.readline()
    sep = ";" if head.count(";") > head.count(",") else ","
    df = pd.read_csv(path, sep=sep, encoding="utf-8-sig")
    date_col = next((c for c in df.columns if c.lower().strip() in ("datum", "date", "ziehungsdatum")), df.columns[0])
    num_cols = _find_number_columns(df, date_col)
    out = pd.DataFrame({"datum": pd.to_datetime(df[date_col], dayfirst=(sep == ";"), errors="coerce")})
    nums = np.sort(df[num_cols].to_numpy(dtype=int), axis=1)
    for i in range(K):
        out[f"z{i+1}"] = nums[:, i]
    return out.sort_values("datum", kind="stable").reset_index(drop=True)


def validate(df: pd.DataFrame) -> list[str]:
    """Liefert eine Liste von Befunden. Leere Liste = keine Auffälligkeiten."""
    issues = []
    nums = df[[f"z{i}" for i in range(1, 7)]].to_numpy()
    if df["datum"].isna().any():
        issues.append(f"{int(df['datum'].isna().sum())} Zeilen ohne gültiges Datum")
    if ((nums < 1) | (nums > N_MAX)).any():
        issues.append("Zahlen außerhalb 1..49")
    dup_in_row = (np.diff(np.sort(nums, axis=1), axis=1) == 0).any(axis=1)
    if dup_in_row.any():
        issues.append(f"{int(dup_in_row.sum())} Ziehungen mit doppelter Zahl")
    if df["datum"].duplicated().any():
        issues.append(f"{int(df['datum'].duplicated().sum())} doppelte Ziehungsdaten")
    gaps = df["datum"].diff().dt.days
    if (gaps > 8).any():
        issues.append(f"{int((gaps > 8).sum())} Lücken > 8 Tage zwischen Ziehungen")
    return issues


def to_matrix(df: pd.DataFrame) -> np.ndarray:
    """Binäre Matrix (Ziehungen × 49), 1 = Zahl gezogen."""
    m = np.zeros((len(df), N_MAX), dtype=np.int8)
    nums = df[[f"z{i}" for i in range(1, 7)]].to_numpy() - 1
    m[np.arange(len(df))[:, None], nums] = 1
    return m


def simulate_fair(start="1955-10-09", end="2026-12-05", seed=12345) -> pd.DataFrame:
    """Faire Ersatzdaten (Sa + ab 1982 Mi) – nur zum Testen des Gerüsts."""
    rng = np.random.default_rng(seed)
    days = pd.date_range(start, end, freq="D")
    days = days[(days.dayofweek == 5) | ((days.dayofweek == 2) & (days.year >= 1982))]
    nums = np.sort(np.array([rng.choice(N_MAX, K, replace=False) + 1 for _ in days]), axis=1)
    df = pd.DataFrame({"datum": days})
    for i in range(K):
        df[f"z{i+1}"] = nums[:, i]
    return df
