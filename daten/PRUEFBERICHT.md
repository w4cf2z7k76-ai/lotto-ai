# Lotto 6 aus 49 – Ziehungsdaten 1955–2026 (Version 1, Stand 09.12.2026)

Datei: `lotto_6aus49_1955-2026.csv` (5.070 Ziehungen, 09.10.1955 bis 05.12.2026)
Erzeugt mit: `build_csv.py`

## Spalten
| Spalte | Inhalt |
|---|---|
| ziehung_nr | laufende Nummer 1–5070, ohne Lücken |
| datum | ISO-Datum (Berlin) |
| wochentag | Mo … So |
| z1–z6 | die sechs Gewinnzahlen, **aufsteigend sortiert** (nicht Ziehungsreihenfolge) |
| superzahl | 0–9 ab 07.12.1991, davor leer |
| regel_ziehungstag | sonntag (bis 29.08.1965), samstag (ab 04.09.1965), mittwoch_samstag (ab 06.12.2000) |
| verschoben | 1 = Ziehung an einem Feiertags-Ersatztag (21 Fälle, Mo/Di 1956–1965, So 25.12.1966 und 01.01.1967) |

## Quellen und Abgleich
- **Das offizielle WestLotto-ZIP und lotto.de sind aus dieser Umgebung nicht direkt herunterladbar** (Proxy blockiert). Deshalb:
- Quelle A: GitHub `enoks/LottOrakel-Data` (bis 04.11.2026 aus JohannesFriedrich/LottoNumberArchive, danach aus der lotto.de-API).
- Quelle B: GitHub `daowa89/lottery-archive` (gescrapt von lottozahlenonline.de).
- A und B stimmen bei allen 5.070 Ziehungen überein (Datum, Zahlen, Superzahl).
- Stichproben gegen die **offizielle lotto.de-API**: 09.10.1955, 27.05.1962, 07.12.1991, 04.05.2013, 08.01.2020 – alle identisch. 05.12.2026 identisch mit WestLotto.de.

## Prüfungen
- Duplikate (Datum): keine. Ungültige Zahlen (doppelt, außerhalb 1–49, Superzahl außerhalb 0–9): keine.
- Lücken: jede Woche hat die erwartete Zahl an Ziehungen, außer **Woche bis 30.12.1956: keine Ziehung**. Die offizielle lotto.de-API liefert für diesen Tag ebenfalls nichts → als echter Ausfall gewertet (Annahme).
- Gleiche Zahlenkombination zweimal: 2, 3, 11, 25, 27, 35 am 27.05.1962 und 08.01.2020 – offiziell bestätigt, kein Datenfehler.

## Regeländerungen
- 1955–1965 Sonntag, ab 04.09.1965 Samstag, ab 06.12.2000 zusätzlich Mittwoch.
- Superzahl ab 07.12.1991.
- Zusatzzahl gab es bis 01.05.2013 (ab 04.05.2013 abgeschafft). **Fehlt in dieser Version.**

## Annahmen / offene Punkte
1. Nur Samstags-/Sonntagsziehung 6 aus 49. Das frühere separate **Mittwochslotto (bis 2000, zeitweise 7 aus 38 bzw. Ziehung A/B)** ist bewusst nicht enthalten.
2. Zahlen sind sortiert; die Ziehungsreihenfolge fehlt (wäre über die lotto.de-API pro Ziehung verfügbar).
3. Zusatzzahl fehlt (ebenfalls über lotto.de-API verfügbar, aber nicht als Massendownload von hier).
4. Kein vollständiger Abgleich mit dem offiziellen WestLotto-ZIP; empfohlen, falls jemand die Datei lokal herunterlädt.
