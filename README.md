# Telekom Festnetz für Home Assistant (HACS)

**Beta 0.1.0 — lokale Integration für den adressbezogenen Telekom-Verfügbarkeitscheck.**

Überwacht die vom Telekom-Backend gemeldete maximale Festnetz-Bandbreite. Kein Router, kein MeinMagenta-Login, keine Bestellung.

> Wichtig: Die verwendete Webschnittstelle ist nicht öffentlich dokumentiert. Beim Live-Test am 29.12.2026 war die Session erreichbar, der eigentliche Verfügbarkeitsabruf antwortete jedoch mit HTTP 503. Eine erfolgreiche echte Adressabfrage sowie die Einheit und Bedeutung der Daten sind deshalb noch nicht verifiziert. Die Integration ist experimentell, keine verbindliche Bestellprüfung. DSL/VDSL und FTTH werden in dieser Version nicht separat bestätigt.

## Installation über HACS

1. HACS öffnen → Menü (⋮) → Benutzerdefinierte Repositories.
2. URL `https://github.com/mksp1996/telekom-festnetz-hacs` hinzufügen; Typ **Integration**.
3. **Telekom Festnetz** herunterladen und Home Assistant neu starten.
4. Einstellungen → Geräte & Dienste → Integration hinzufügen → **Telekom Festnetz**.
5. Anzeigenamen, PLZ, Ort, Straße und Hausnummer eingeben, ggf. Ortsteil und Hausnummerzusatz ergänzen.
6. Prüfintervall wählen (Standard 24 Stunden, mindestens 6 Stunden). Einheit der Backend-Bandbreitenwerte standardmäßig auf **raw** belassen; erst bei bekannter Einheit kbit/s oder Mbit/s auswählen.

Die Einrichtung prüft die Verbindung, bevor die Adresse gespeichert wird. Bei HTTP 503 oder unbekannter Antwort bitte später erneut versuchen. Mehrere verschiedene Adressen sind möglich.

Manuelle Installation: den Ordner `custom_components/telekom_festnetz` nach `config/custom_components/` kopieren und Home Assistant neu starten.

## Entitäten

| Entität | Bedeutung |
| --- | --- |
| Maximaler Download | Gemeldeter maxDownstream (unverändert oder konfigurierte Umrechnung in Mbit/s) |
| Maximaler Upload | Gemeldeter maxUpstream (unverändert oder konfigurierte Umrechnung in Mbit/s) |
| Positive Bandbreite gemeldet | An bei einem positiven Download-Wert; aus bei null, keine verbindliche Aussage zur Bestellbarkeit |
| Letzte erfolgreiche Prüfung | UTC-Zeitstempel der letzten gültigen Antwort |
| Jetzt prüfen | Manuelle Abfrage, frühestens fünf Minuten nach dem letzten Abfrageversuch |

Bei Netzwerk- oder Datenformatfehlern werden die Sensoren als technisch nicht verfügbar markiert, nicht als Bandbreite null. Keine Glasfaser-Verfügbarkeit aus hohen Bandbreiten ableiten. Es werden keine Rohantworten oder Adressen in Logs bzw. Entitätsattributen veröffentlicht.

## Automation (Beispiel)

```yaml
alias: Telekom Bandbreite geändert
triggers:
  - trigger: state
    entity_id: sensor.telekom_festnetz_maximaler_download
conditions:
  - condition: template
    value_template: "{{ is_number(trigger.from_state.state) and is_number(trigger.to_state.state) and trigger.to_state.state | float > trigger.from_state.state | float }}"
actions:
  - action: persistent_notification.create
    data:
      title: Telekom Festnetz
      message: Die gemeldete maximale Download-Bandbreite ist gestiegen.
```

Entitäts-ID in Home Assistant prüfen und anpassen.

## Datenquelle und Datenschutz

Adresse wird ausschließlich an die Telekom-Webschnittstelle gesendet, nicht an GitHub. Adresse und Einstellungen sind in der lokalen Home-Assistant-Konfiguration gespeichert. Der Client fragt vor der Abfrage den CAPTCHA-Status ab und stoppt, wenn eine interaktive Prüfung verlangt wird. Es werden keine Schutzmaßnahmen umgangen und keine Bestellungen ausgelöst.

Schnittstellenreferenz: öffentlich einsehbarer [DSL-Monitoring-Client](https://github.com/aaronk6/dsl-monitoring/blob/main/telekom-verfuegbarkeit) (Feldnamen und Endpunkte; eigener Integrationscode). Offizielle [Telekom-Verfügbarkeitsprüfung](https://www.telekom.de/hilfe/internet-telefonie/internet/bandbreite-pruefen).

Nicht mit der Telekom verbunden. Für verbindliche Aussagen bitte den offiziellen Check verwenden.

## Tests

`python -m unittest discover -s tests -v` (benötigt aiohttp). Tests prüfen den Client und Parser anhand synthetischer Antworten, nicht die reale Verfügbarkeit.
