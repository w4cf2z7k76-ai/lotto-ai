# LOTTO AI – 6 aus 49

Statistik zu jeder 6-aus-49-Ziehung seit 1955: Zufallstests, Backtest der Strategie „heiße Zahlen“
und ein Live-Test, der mit jeder neuen Ziehung wächst. **Analyse, keine Vorhersage:** Bisher zeigt
nichts, dass die Ziehungen vom fairen Zufall abweichen, und kein Tipp schlägt einen Zufallstipp.

**App:** https://w4cf2z7k76-ai.github.io/lotto-ai/ (auf dem Handy über „Zum Home-Bildschirm“ installierbar)

## Automatische Aktualisierung
Der Workflow `.github/workflows/aktualisieren.yml` läuft donnerstags und sonntags (06:17 und 18:17 UTC),
also nach den Ziehungen am Mittwoch und Samstag:

1. `app/aktualisieren.py` holt das Archiv von [daowa89/lottery-archive](https://github.com/daowa89/lottery-archive),
   prüft, dass alle vorhandenen Ziehungen dort exakt gleich stehen (sonst Abbruch ohne Änderung), und hängt neue an.
2. Nur bei neuen Ziehungen: `app/analyse.py` rechnet alles neu (100.000 Simulationen, ~2 Min.)
   und schreibt die App-Daten nach `site/daten/`.
3. Die Änderungen werden committet und `site/` wird auf GitHub Pages veröffentlicht.

Von Hand starten: Reiter **Actions → „Ziehungen holen und App veröffentlichen“ → Run workflow**.

## Ordner
- `site/` – die App (index.html, Service Worker, Icons) und ihre Daten in `site/daten/`
- `daten/` – alle Ziehungen als CSV, Prüfbericht
- `zufallstests/` – Häufigkeiten, Chi², Abstände, Monte Carlo
- `backtest/` – Walk-forward-Backtest „heiße Zahlen“ gegen Zufallstipp
- `app/` – Skripte für Aktualisierung und Analyse

Lokal: `pip install -r requirements.txt`, dann `python3 -I app/aktualisieren.py daten/lotto_6aus49_1955-2026.csv`
und `python3 -I app/analyse.py`.
