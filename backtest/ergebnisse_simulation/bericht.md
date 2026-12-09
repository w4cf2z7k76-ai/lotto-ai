# LOTTO AI – Backtest heiße Zahlen

Erstellt: 09.12.2026 · Datenquelle: SIMULIERTE faire Ersatzdaten  
Ziehungen gesamt: 6057 (15.10.1955 bis 05.12.2026)

> **Achtung:** Dies ist ein Lauf auf simulierten fairen Ziehungen. Er prüft nur, ob das Gerüst richtig rechnet. Aussagen über echte Lottoziehungen sind daraus nicht möglich.

## 1. Datenprüfung

Keine Auffälligkeiten.

## 2. Training 1955–2015: Häufigkeiten gegen fairen Zufall

4916 Ziehungen, Chi² = 47,9, p (Monte-Carlo, 2000 Simulationen) = 0,278. Größte Abweichung nach oben: Zahl 23 (z = 2,26), nach unten: Zahl 44 (z = -2,22).

## 3. Validierung 2016–2020: Modellauswahl

Erwartung pro Tipp bei fairem Zufall: 0,7347 Treffer. Einseitiger z-Test (mehr Treffer als Zufall), Holm-korrigiert über alle 14 Kandidaten.

| Modell | Ziehungen | Ø Treffer | 95 %-KI | p | p (Holm) |
|---|---:|---:|---|---:|---:|
| heiss_10 | 522 | 0,6820 | 0,617 – 0,747 | 0,943 | 1,000 |
| heiss_25 | 522 | 0,7452 | 0,680 – 0,810 | 0,376 | 1,000 |
| heiss_50 | 522 | 0,7337 | 0,669 – 0,799 | 0,512 | 1,000 |
| heiss_100 | 522 | 0,7644 | 0,699 – 0,830 | 0,186 | 1,000 |
| heiss_250 | 522 | 0,7644 | 0,699 – 0,830 | 0,186 | 1,000 |
| heiss_500 | 522 | 0,7318 | 0,667 – 0,797 | 0,535 | 1,000 |
| heiss_alle | 522 | 0,7548 | 0,690 – 0,820 | 0,273 | 1,000 |
| kalt_10 | 522 | 0,7471 | 0,682 – 0,812 | 0,354 | 1,000 |
| kalt_25 | 522 | 0,7126 | 0,647 – 0,778 | 0,746 | 1,000 |
| kalt_50 | 522 | 0,7318 | 0,667 – 0,797 | 0,535 | 1,000 |
| kalt_100 | 522 | 0,7375 | 0,672 – 0,803 | 0,466 | 1,000 |
| kalt_250 | 522 | 0,7241 | 0,659 – 0,789 | 0,625 | 1,000 |
| kalt_500 | 522 | 0,7739 | 0,709 – 0,839 | 0,119 | 1,000 |
| kalt_alle | 522 | 0,6839 | 0,619 – 0,749 | 0,937 | 1,000 |

Gewählt (höchster Ø auf Validierung): **kalt_500**. Die Wahl des Besten unter 14 Kandidaten ist selbst ein Mehrfachtest; deshalb zählt nur das Ergebnis auf den folgenden, unberührten Zeiträumen.

## 4. Test 2021–2025 und Final 2026

| Zeitraum | Modell | Ziehungen | Ø Treffer | 95 %-KI | p einseitig | Anteil ≥ 3 (erw. 1,86 %) | Verteilung 0–6 |
|---|---|---:|---:|---|---:|---:|---|
| test | kalt_500 | 522 | 0,7356 | 0,670 – 0,801 | 0,489 | 2,11 % | [234, 203, 74, 11, 0, 0, 0] |
| test | zufall | 522 | 0,7146 | 0,649 – 0,780 | 0,728 | 3,07 % | [232, 224, 50, 15, 1, 0, 0] |
| final_2026 | kalt_500 | 97 | 0,6392 | 0,488 – 0,790 | 0,892 | 0,00 % | [44, 44, 9, 0, 0, 0, 0] |
| final_2026 | zufall | 97 | 0,7216 | 0,570 – 0,873 | 0,567 | 2,06 % | [44, 38, 13, 2, 0, 0, 0] |

## 5. Bewertung

Auf dem Testzeitraum zeigt das gewählte Modell keinen signifikanten Vorteil gegenüber der Zufallserwartung von 0,735 Treffern. Die Nullhypothese fairer, unabhängiger Ziehungen bleibt bestehen.

## Annahmen (erste Version)

- A1: CSV-Format: Datumsspalte + sechs Zahlenspalten; Superzahl/Zusatzzahl ignoriert.
- A2: Datei enthält nur 6-aus-49-Ziehungen (Mittwoch erst ab 1982 als 6 aus 49).
- A3: Gleichstände bei Häufigkeiten → kleinere Zahl gewinnt.
- A4: Expandierendes Fenster: pro Ziehung wird alles davor Bekannte genutzt.
- A5: Kandidaten: heiße und kalte Zahlen mit Fenstern 10, 25, 50, 100, 250, 500 und alle Ziehungen.
- A6: Ein Tipp pro Ziehung; Superzahl, Gewinnklassen und Geldwerte nicht bewertet.
- A7: Mittelwert-Test per Normalapproximation (bei > 500 Ziehungen unkritisch); Verteilung per Chi² mit Klassen 0, 1, 2, ≥ 3.
