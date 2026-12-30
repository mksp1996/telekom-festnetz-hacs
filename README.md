# Telekom Festnetz für Home Assistant (HACS)

**Beta 0.3.0 — lokale Integration für den adressbezogenen Telekom-Verfügbarkeitscheck.**

Überwacht die vom Telekom-Backend gemeldete maximale Festnetz-Bandbreite, Glasfaser-Angebote und den Ausbaustatus. Kein Router, kein MeinMagenta-Login, keine Bestellung.

> Die Webschnittstelle ist nicht öffentlich dokumentiert. Ein erfolgreicher Live-Test an einer öffentlichen Adresse bestätigte das Bandbreitenformat (kbit/s) und separate Glasfaser-Tarifdaten sowie Ausbaustatus. Die Angaben sind unverbindlich; insbesondere kann ein Glasfaser-Angebot bereits während des Ausbaus angezeigt werden. Für die tatsächliche Bestellbarkeit bzw. den Aktivierungstermin den offiziellen Telekom-Check verwenden.

## Installation über HACS

1. HACS öffnen → Menü (⋮) → Benutzerdefinierte Repositories.
2. URL `https://github.com/mksp1996/telekom-festnetz-hacs` hinzufügen; Typ **Integration**.
3. **Telekom Festnetz** herunterladen und Home Assistant neu starten.
4. Einstellungen → Geräte & Dienste → Integration hinzufügen → **Telekom Festnetz**.
5. Anzeigenamen, PLZ, Ort, Straße und Hausnummer eingeben, ggf. Ortsteil und Hausnummerzusatz ergänzen.
6. Prüfintervall wählen (Standard 24 Stunden, mindestens 6 Stunden). Alle Bandbreiten werden automatisch in Mbit/s angezeigt.

Die Einrichtung prüft die Verbindung, bevor die Adresse gespeichert wird. Bei HTTP 503 oder unbekannter Antwort bitte später erneut versuchen. Mehrere verschiedene Adressen sind möglich.

Manuelle Installation: den Ordner `custom_components/telekom_festnetz` nach `config/custom_components/` kopieren und Home Assistant neu starten.

## Update von 0.1.0

In HACS die Integration erneut herunterladen/aktualisieren und Home Assistant neu starten.
Keine erneute Adress-Einrichtung nötig. Die vorhandenen Entitäts-IDs bleiben erhalten; die Einheiteneinstellung aus 0.1.0 wird nicht mehr verwendet. Beispiel: 6016 kbit/s → 6,016 Mbit/s. Alte Statistikwerte aus 0.1.0 wurden mit falscher bzw. fehlender Einheit aufgezeichnet; bei einer Statistik-Warnung unter Entwicklerwerkzeuge → Statistik die betroffenen alten Daten prüfen. Es werden keine historischen Daten automatisch gelöscht.

## Update auf 0.3.0 – Glasfaser bevorzugen

Bei einer expliziten Glasfaser-Angebotsmeldung (außer reiner Planung oder Vorvermarktung) zeigen die bisherigen Sensoren **Maximaler Download** und **Maximaler Upload** automatisch nur noch die Glasfaser-Werte. Fehlt ein Glasfaser-Wert, bleibt er unbekannt; es wird kein DSL-Wert unter Glasfaser angezeigt. Ohne entsprechendes Angebot bleiben die allgemeinen Festnetz-Bandbreiten sichtbar. Der neue Sensor **Anschlusstechnik** zeigt die gewählte Quelle.

Die bisherigen separaten Glasfaser- und Homes-Passed-Bandbreitensensoren werden einmalig ausgeblendet, aber nicht gelöscht oder deaktiviert: bestehende Automationen funktionieren weiter. In den Entitätseinstellungen können sie erneut sichtbar gemacht werden. Manuell erstellte Dashboard-Karten bleiben unverändert und können die ausgeblendeten Entitäten weiterhin enthalten. Die Historie der Hauptsensoren enthält vor und nach einem Technologiewechsel entsprechend unterschiedliche Anschlussarten.

Die Adresse bleibt erhalten; Aktualisierung über HACS und Neustart genügen.

## Entitäten

| Entität | Bedeutung |
| --- | --- |
| Anschlusstechnik | Glasfaser (Angebot), DSL / Festnetz, kein Angebot oder unbekannt |
| Maximaler Download | Glasfaser-Download bevorzugt, sonst allgemeiner maxDownstream (Mbit/s) |
| Maximaler Upload | Glasfaser-Upload bevorzugt, sonst allgemeiner maxUpstream (Mbit/s) |
| Maximaler Glasfaser-Download (ausgeblendet) | Höchster gemeldeter Glasfaser-Tarifdownload bzw. fiberBandbreite (Mbit/s) |
| Maximaler Glasfaser-Upload (ausgeblendet) | Höchster gemeldeter Glasfaser-Tarifupload (Mbit/s) |
| Glasfaser-Angebot gemeldet | An: explizite Glasfaser-Tarifempfehlung oder positive fiberBandbreite; aus: gültige Angebotsliste ohne Glasfaser und fiberBandbreite null |
| Glasfaser-Ausbaustatus | Gemeldeter tmagic-Status, z. B. Vorvermarktung, Homes Passed, vorbereitet, erschlossen oder angeschlossen |
| Glasfaser-Ausbaubeginn/-ende | Vom Backend gemeldeter Ausbauzeitraum (sofern vorhanden, keine Termingarantie) |
| Glasfaser Homes-Passed-Bandbreite (ausgeblendet) | Gemeldete Homes-Passed-Bandbreite (Mbit/s); keine Aussage zur sofortigen Nutzung |
| Positive Bandbreite gemeldet | An bei einem positiven Download-Wert der gewählten Technik; aus bei null, unbekannt bei fehlendem Wert, keine verbindliche Aussage zur Bestellbarkeit |
| Letzte erfolgreiche Prüfung | UTC-Zeitstempel der letzten gültigen Antwort |
| Jetzt prüfen | Manuelle Abfrage, frühestens fünf Minuten nach dem letzten Abfrageversuch |

Bei Netzwerk- oder Datenformatfehlern werden die Sensoren als technisch nicht verfügbar markiert, nicht als Bandbreite null. Fehlende oder unverstandene Glasfaserwerte erscheinen als unbekannt, nicht als 0 oder aus. Glasfaser wird aus expliziten Datenfeldern und Tarifmerkmalen erkannt, nicht aus hohen DSL-Bandbreiten. Es werden keine Rohantworten oder Adressen in Logs bzw. Entitätsattributen veröffentlicht.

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

`python -m unittest discover -s tests -v` (benötigt aiohttp). Tests prüfen den Client, Umrechnung und Parser anhand synthetischer Antworten. Ein erfolgreicher Live-Backend-Test bestätigte exemplarisch die Datenstruktur. Ein laufendes Home Assistant wird in diesen Tests nicht gestartet.
