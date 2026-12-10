"""Schreibt site/daten/status.json: Ergebnis des letzten automatischen Laufs, für die Fehleranzeige der App.

Erwartet die Ergebnisse der Workflow-Schritte als Umgebungsvariablen (success, failure, skipped).
Aufruf (im Workflow): python3 -I app/status.py
"""
import datetime as dt, json, os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCHRITTE = [('LOTTO_HOLEN', '6 aus 49: Ziehungen holen und prüfen', 'holen.log'),
            ('EJ_HOLEN', 'Eurojackpot: Ziehungen holen und prüfen', 'ej.log'),
            ('LOTTO_RECHNEN', '6 aus 49: Analyse rechnen', 'lotto_rechnen.log'),
            ('EJ_RECHNEN', 'Eurojackpot: Analyse rechnen', 'ej_rechnen.log')]


def letzte_zeilen(datei, n=6):
    p = ROOT / datei
    if not p.exists():
        return ''
    zeilen = [z.strip() for z in p.read_text(errors='replace').splitlines() if z.strip()]
    wichtig = [z for z in zeilen if any(w in z for w in ('ABBRUCH', 'Error', 'Fehler', 'error', 'Traceback', 'Hinweis'))]
    return ' | '.join((wichtig or zeilen)[-n:])[:600]


def neu(datei):
    p = ROOT / datei
    if not p.exists():
        return None
    for z in reversed(p.read_text(errors='replace').splitlines()):
        if z.startswith('NEU='):
            return int(z[4:]) if z[4:].isdigit() else None
    return None


def main():
    schritte, fehler = [], []
    for env, name, log in SCHRITTE:
        ergebnis = os.environ.get(env, 'skipped') or 'skipped'
        eintrag = {'schritt': name, 'ergebnis': ergebnis}
        if ergebnis == 'failure':
            eintrag['meldung'] = letzte_zeilen(log) or 'ohne Meldung, siehe Protokoll auf GitHub'
            fehler.append(eintrag)
        schritte.append(eintrag)
    status = {'lauf': dt.datetime.now(dt.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'),
              'ergebnis': 'fehler' if fehler else 'ok',
              'fehler': fehler, 'schritte': schritte,
              'neu_lotto': neu('holen.log'), 'neu_ej': neu('ej.log'),
              'protokoll': os.environ.get('LAUF_URL', '')}
    ziel = ROOT / 'site/daten/status.json'
    # Häufige Läufe ohne Neuigkeit sollen nicht jedes Mal einen Commit erzeugen:
    # Ist außer Zeit und Protokoll-Link alles gleich und der letzte Bericht jünger als 20 Stunden, bleibt er stehen.
    try:
        alt = json.load(open(ziel))
        ohne = lambda x: {k: v for k, v in x.items() if k not in ('lauf', 'protokoll')}
        alter = (dt.datetime.now(dt.timezone.utc) - dt.datetime.fromisoformat(alt['lauf'].replace('Z', '+00:00'))).total_seconds() / 3600
        if ohne(alt) == ohne(status) and alter < 20:
            print('Status unverändert, Bericht von', alt['lauf'], 'bleibt')
            return
    except (OSError, ValueError, KeyError):
        pass
    json.dump(status, open(ziel, 'w'), ensure_ascii=False, indent=1)
    print(json.dumps(status, ensure_ascii=False, indent=1))


if __name__ == '__main__':
    main()
