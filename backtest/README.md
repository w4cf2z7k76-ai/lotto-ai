# LOTTO AI – Backtest heiße Zahlen (Version 1)

Gerüst für den Backtest nach dem Projektplan (PDF S. 4).

## Start
    pip install numpy pandas scipy
    python run_backtest.py --csv <pfad/zur/ziehungen.csv> --out ergebnisse
    python run_backtest.py --simulate --out ergebnisse_simulation   # Selbsttest mit fairen Zufallsdaten

## Aufbau
- `lotto_backtest/data.py` – CSV laden, Datenprüfung, faire Simulation
- `lotto_backtest/models.py` – Strategien: heiße Zahlen, kalte Zahlen (Gegenprobe), Zufallstipp
- `lotto_backtest/stats.py` – Hypergeometrische Referenz (E = 36/49 ≈ 0,735), z-Test, Chi², Holm
- `lotto_backtest/backtest.py` – Walk-forward, pro Ziehung nur Vergangenheit
- `run_backtest.py` – Protokoll: Training → Validierung (Modellwahl) → Test 2021–2025 → Final 2026

Neue Strategie: Klasse mit `predict(history) -> 6 Zahlen` in models.py anlegen und in `run_backtest.py` zu den Kandidaten hinzufügen.

Annahmen A1–A7 stehen am Ende jedes Berichts (`bericht.md`).
