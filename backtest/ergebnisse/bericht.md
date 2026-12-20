# LOTTO AI – Backtest heiße Zahlen

Erstellt: 20.12.2026 · Datenquelle: /home/runner/work/lotto-ai/lotto-ai/daten/lotto_6aus49_1955-2026.csv  
Ziehungen gesamt: 5074 (09.10.1955 bis 19.12.2026)

## 1. Datenprüfung

- 2 Lücken > 8 Tage zwischen Ziehungen

## 2. Training 1955–2015: Häufigkeiten gegen fairen Zufall

3929 Ziehungen, Chi² = 54,7, p (Monte-Carlo, 2000 Simulationen) = 0,106. Größte Abweichung nach oben: Zahl 6 (z = 2,53), nach unten: Zahl 13 (z = -3,17).

## 3. Validierung 2016–2020: Modellauswahl

Erwartung pro Tipp bei fairem Zufall: 0,7347 Treffer. Einseitiger z-Test (mehr Treffer als Zufall), Holm-korrigiert über alle 14 Kandidaten.

| Modell | Ziehungen | Ø Treffer | 95 %-KI | p | p (Holm) |
|---|---:|---:|---|---:|---:|
| heiss_10 | 522 | 0,6897 | 0,624 – 0,755 | 0,912 | 1,000 |
| heiss_25 | 522 | 0,7835 | 0,718 – 0,849 | 0,071 | 0,995 |
| heiss_50 | 522 | 0,7433 | 0,678 – 0,808 | 0,398 | 1,000 |
| heiss_100 | 522 | 0,7701 | 0,705 – 0,835 | 0,143 | 1,000 |
| heiss_250 | 522 | 0,7548 | 0,690 – 0,820 | 0,273 | 1,000 |
| heiss_500 | 522 | 0,7433 | 0,678 – 0,808 | 0,398 | 1,000 |
| heiss_alle | 522 | 0,7337 | 0,669 – 0,799 | 0,512 | 1,000 |
| kalt_10 | 522 | 0,6916 | 0,626 – 0,757 | 0,903 | 1,000 |
| kalt_25 | 522 | 0,7050 | 0,640 – 0,770 | 0,814 | 1,000 |
| kalt_50 | 522 | 0,7222 | 0,657 – 0,787 | 0,646 | 1,000 |
| kalt_100 | 522 | 0,7778 | 0,713 – 0,843 | 0,098 | 1,000 |
| kalt_250 | 522 | 0,7433 | 0,678 – 0,808 | 0,398 | 1,000 |
| kalt_500 | 522 | 0,7739 | 0,709 – 0,839 | 0,119 | 1,000 |
| kalt_alle | 522 | 0,6897 | 0,624 – 0,755 | 0,912 | 1,000 |

Gewählt (höchster Ø auf Validierung): **heiss_25**. Die Wahl des Besten unter 14 Kandidaten ist selbst ein Mehrfachtest; deshalb zählt nur das Ergebnis auf den folgenden, unberührten Zeiträumen.

## 4. Test 2021–2025 und Final 2026

| Zeitraum | Modell | Ziehungen | Ø Treffer | 95 %-KI | p einseitig | Anteil ≥ 3 (erw. 1,86 %) | Verteilung 0–6 |
|---|---|---:|---:|---|---:|---:|---|
| test | heiss_25 | 522 | 0,8027 | 0,737 – 0,868 | 0,020 | 3,45 % | [210, 223, 71, 18, 0, 0, 0] |
| test | zufall | 522 | 0,6437 | 0,578 – 0,709 | 0,997 | 0,57 % | [249, 213, 57, 3, 0, 0, 0] |
| final_2026 | heiss_25 | 101 | 0,8515 | 0,703 – 1,000 | 0,061 | 2,97 % | [41, 37, 20, 3, 0, 0, 0] |
| final_2026 | zufall | 101 | 0,7327 | 0,584 – 0,881 | 0,511 | 1,98 % | [42, 46, 11, 2, 0, 0, 0] |

## 5. Bewertung

Auf dem Testzeitraum liegt das gewählte Modell signifikant über der Zufallserwartung (p < 0,05). Das muss im Final-Zeitraum und mit unabhängigen Daten bestätigt werden.

## 6. Gegenprobe: gewähltes Modell im Trainingszeitraum

heiss_25 auf 1955–2015 (walk-forward, 3928 Ziehungen): Ø 0,7128 Treffer, 95 %-KI 0,689 – 0,737, p einseitig = 0,964. Ein echter, stabiler Effekt müsste auch hier sichtbar sein. Diese Gegenprobe wurde erst nach dem Testlauf ergänzt und ist daher explorativ.

## Annahmen (erste Version)

- A1: CSV-Format: Datumsspalte + sechs Zahlenspalten; Superzahl/Zusatzzahl ignoriert.
- A2: Datei enthält nur 6-aus-49-Ziehungen (So bis 1965, dann Sa, ab Dez. 2000 zusätzlich Mi; kein altes Mittwochslotto).
- A3: Gleichstände bei Häufigkeiten → kleinere Zahl gewinnt.
- A4: Expandierendes Fenster: pro Ziehung wird alles davor Bekannte genutzt.
- A5: Kandidaten: heiße und kalte Zahlen mit Fenstern 10, 25, 50, 100, 250, 500 und alle Ziehungen.
- A6: Ein Tipp pro Ziehung; Superzahl, Gewinnklassen und Geldwerte nicht bewertet.
- A7: Mittelwert-Test per Normalapproximation (bei > 500 Ziehungen unkritisch); Verteilung per Chi² mit Klassen 0, 1, 2, ≥ 3.
