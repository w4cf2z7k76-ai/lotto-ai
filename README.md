# LOTTO AI – 6 aus 49 und Eurojackpot

Statistik zu jeder 6-aus-49-Ziehung seit 1955: Zufallstests, Backtest der Strategie „heiße Zahlen“
und ein Live-Test, der mit jeder neuen Ziehung wächst. **Analyse, keine Vorhersage:** Bisher zeigt
nichts, dass die Ziehungen vom fairen Zufall abweichen, und kein Tipp schlägt einen Zufallstipp.

**App:** https://w4cf2z7k76-ai.github.io/lotto-ai/ (auf dem Handy über „Zum Home-Bildschirm“ installierbar)

## Automatische Aktualisierung
Der Workflow `.github/workflows/aktualisieren.yml` läuft alle 3 Stunden und rechnet nur,
wenn es neue Ziehungen gibt (6 aus 49: Mi + Sa, Eurojackpot: Di + Fr):

1. `app/aktualisieren.py` holt das Archiv von [daowa89/lottery-archive](https://github.com/daowa89/lottery-archive),
   (Ersatzquelle [dev-baris/lottery-archive](https://github.com/dev-baris/lottery-archive), falls die erste eine Ziehung
   noch nicht hat; wo beide eine Ziehung haben, müssen sie übereinstimmen),
   prüft, dass alle vorhandenen Ziehungen dort exakt gleich stehen (sonst Abbruch ohne Änderung), und hängt neue an.
2. Nur bei neuen Ziehungen: `app/analyse.py` rechnet alles neu (100.000 Simulationen, ~2 Min.)
   und schreibt die App-Daten nach `site/daten/`.
3. Eurojackpot genauso: `app/ej_aktualisieren.py` holt [dev-baris/lottery-archive](https://github.com/dev-baris/lottery-archive)
   (Gegenprobe [lottopredictions/lottery-results](https://github.com/lottopredictions/lottery-results)),
   `app/ej_analyse.py` rechnet dieselben Auswertungen wie bei 6 aus 49 nach `site/daten/ej/`. In der App schaltet oben ein Schalter alle Seiten zwischen den Spielen um.
4. Danach `app/modelle.py lotto|ej`: Markov-Kette, Bayes-Statistik, neuronales Netz, Zyklus und das KI-Modell,
   das alle kombiniert. Jedes tippt nur aus der Vergangenheit und wird mit Holm-Korrektur gegen den Zufall geprüft
   (`modelle.json`); der KI-Tipp kommt als vierter Tipp in die App und in den Live-Test.
5. `app/status.py` schreibt nach jedem Lauf `site/daten/status.json` (auch bei Fehlern). Die App zeigt oben eine rote
   Meldung, wenn der letzte Lauf fehlschlug, die Daten älter als 5 Tage sind oder in der App selbst etwas schiefgeht;
   Details im Reiter Verlauf unter „Systemstatus“. Scheitert ein Spiel, läuft das andere trotzdem weiter.
6. Die Änderungen werden committet und `site/` wird auf GitHub Pages veröffentlicht.

Von Hand starten: Reiter **Actions → „Ziehungen holen und App veröffentlichen“ → Run workflow**.

## Ordner
- `site/` – die App (index.html, Service Worker, Icons) und ihre Daten in `site/daten/`
- `daten/` – alle Ziehungen als CSV (6 aus 49 seit 1955, Eurojackpot seit 2012), Prüfbericht
- `zufallstests/` – Häufigkeiten, Chi², Abstände, Monte Carlo
- `backtest/` – Walk-forward-Backtest „heiße Zahlen“ gegen Zufallstipp
- `app/` – Skripte für Aktualisierung und Analyse

Lokal: `pip install -r requirements.txt`, dann `python3 -I app/aktualisieren.py daten/lotto_6aus49_1955-2026.csv`
und `python3 -I app/analyse.py`.
