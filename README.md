# Telekom Festnetz für Home Assistant (Marketplace / HACS)

[![Marketplace / HACS validation](https://github.com/mksp1996/telekom-festnetz-hacs/actions/workflows/validate.yml/badge.svg)](https://github.com/mksp1996/telekom-festnetz-hacs/actions/workflows/validate.yml) [![Hassfest](https://github.com/mksp1996/telekom-festnetz-hacs/actions/workflows/hassfest.yml/badge.svg)](https://github.com/mksp1996/telekom-festnetz-hacs/actions/workflows/hassfest.yml) [![Home Assistant tests](https://github.com/mksp1996/telekom-festnetz-hacs/actions/workflows/home-assistant.yml/badge.svg)](https://github.com/mksp1996/telekom-festnetz-hacs/actions/workflows/home-assistant.yml)

[![In Home Assistant öffnen](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=mksp1996&repository=telekom-festnetz-hacs&category=integration)

**Version 1.0.1 — benutzerdefinierte Integration für den adressbezogenen Telekom-Verfügbarkeitscheck.**

Überwacht die vom Telekom-Backend gemeldete maximale Festnetz-Bandbreite, Glasfaser-Angebote und den Ausbaustatus. Kein Router, kein MeinMagenta-Login, keine Bestellung.

> Die Webschnittstelle ist nicht öffentlich dokumentiert. Ein erfolgreicher Live-Test an einer öffentlichen Adresse bestätigte das Bandbreitenformat (kbit/s) und separate Glasfaser-Tarifdaten sowie Ausbaustatus. Die Angaben sind unverbindlich; insbesondere kann ein Glasfaser-Angebot bereits während des Ausbaus angezeigt werden. Für die tatsächliche Bestellbarkeit bzw. den Aktivierungstermin den offiziellen Telekom-Check verwenden.

## Installation über Marketplace / HACS

Ab Home Assistant 2026.11: **Einstellungen → Marketplace** öffnen und das Repository über obigen Link hinzufügen. Für ältere Versionen wie folgt über HACS installieren.



1. HACS öffnen → Menü (⋮) → Benutzerdefinierte Repositories.
2. URL `https://github.com/mksp1996/telekom-festnetz-hacs` hinzufügen; Typ **Integration**.
3. **Telekom Festnetz** herunterladen und Home Assistant neu starten.
4. Einstellungen → Geräte & Dienste → Integration hinzufügen → **Telekom Festnetz**.
5. Anzeigenamen und PLZ eingeben. Den vorgeschlagenen Ort bestätigen; optional die ersten Straßenbuchstaben eingeben. Straße auswählen oder vollständig eingeben, Hausnummer und ggf. Ortsteil/Hausnummerzusatz ergänzen.
6. Prüfintervall wählen (Standard 24 Stunden, mindestens 6 Stunden). Alle Bandbreiten werden automatisch in Mbit/s angezeigt.

Die Einrichtung prüft die Verbindung, bevor die Adresse gespeichert wird. Bei HTTP 503 oder unbekannter Antwort bitte später erneut versuchen. Mehrere verschiedene Adressen sind möglich.

Manuelle Installation: den Ordner `custom_components/telekom_festnetz` nach `config/custom_components/` kopieren und Home Assistant neu starten.

## Version 1.0.1 – Verfügbarkeitskarte bei Netzstörungen

- Glasfaser und DSL werden getrennt geladen. Bereits erfolgreich geladene Kacheln einer Ebene bleiben sichtbar, auch wenn die andere Ebene ausfällt. Bei einem Fehler werden neue WMS-Anfragen für beide Ebenen vorübergehend pausiert, um den Dienst zu entlasten.
- Die Karte zeigt Lade- und Fehlerstatus pro Ebene; das Ausblenden einer gestörten Ebene entfernt deren Warnung. „Netzdaten neu laden“ wiederholt nur fehlgeschlagene aktive Ebenen, höchstens alle 30 Sekunden. Größere WMS-Kacheln und eine gemeinsame Warteschlange reduzieren die Anfragerate; bei Fehlern wird der Netzdienst für 30 Sekunden nicht erneut angefragt.
- Bei einer Störung der Telekom-Kartendienste bleiben die Grundkarte und die Adresssuche unabhängig nutzbar. Fehlende Flächen bedeuten nicht fehlende Verfügbarkeit. Die offiziellen Kartendienste können weiterhin vorübergehend ausfallen.

Nach dem Update Home Assistant neu starten und das Dashboard neu laden.

## Version 1.0.0 – Stabile Veröffentlichung

- MIT-Lizenz für den eigenen Integrationscode.
- Automatische Marketplace-, Hassfest- und Home-Assistant-Laufzeittests.
- Datenschutzfreundlicher Diagnoseexport.
- Bestehende Adressen, Entitäten und Dashboards bleiben erhalten.

## Version 0.11.0 – Benachrichtigungen, Verlauf und Karte

- **Benachrichtigungen:** Bei Einrichtung oder unter „Neu konfigurieren“ die Option für neue Glasfaser-Angebote und höhere Bandbreite aktivieren. Bei einer nachgewiesenen Verbesserung erscheint eine Home-Assistant-Benachrichtigung; der erste Vergleichswert erzeugt keine Meldung. Keine Push-Nachrichten an Mobilgeräte ohne eigene Automation.
- **Änderungsverlauf:** Bis zu 25 Änderungen (Technik, Download, Upload, Glasfaserstatus) pro Adresse werden lokal gespeichert. In der Anschlusskarte unter „Änderungsverlauf“ aufklappen. Ein Adresswechsel beginnt einen neuen Verlauf; vorhandene Recorder-Historie bleibt unverändert. Unvollständige T-Map-Abfragen lösen keine Vergleichsmeldung aus.
- **Serverprobleme:** Bei einer fehlgeschlagenen Folgeabfrage bleiben die letzten gültigen Werte im laufenden Home Assistant erhalten und erhalten das Attribut `stale: true`. Die Anschlusskarte kennzeichnet veraltete Daten. Die letzte erfolgreiche Prüfung wird nicht fortgeschrieben. Wenn eine zuvor erfolgreiche T-Map-Zusatzprüfung ausfällt, wird ebenfalls der vorige Datensatz beibehalten; beim ersten Start ohne gültige Werte bleibt die bisherige Fehlerbehandlung bestehen. Für Automationen zusätzlich das Attribut `stale` prüfen.
- **Karten-Zentrierung:** In der vorhandenen Verfügbarkeitskarte optional die Entitäts-ID des gewünschten Anschlusstechnik-Sensors eintragen, z. B. `sensor.telekom_festnetz_anschlusstechnik`. Nur Administratoren dürfen gespeicherte Standortkoordinaten abrufen. Es werden ausschließlich bereits über die exakte KLS-ID validierte Koordinaten genutzt, ohne erneute Suche oder Veröffentlichung in Sensorattributen. Die angezeigten Kartenausschnitte werden wie bisher beim Telekom-Kartendienst geladen. Ohne Auswahl bleibt die Deutschland-Ansicht.
- **Adressänderung:** Unter „Neu konfigurieren“ optional „Orts- und Straßenvorschläge suchen“ anhaken. Nach Bestätigen folgen Orts- und Straßenwahl, dann die abschließende Adressprüfung. Das direkte Bearbeiten bleibt möglich.

Monatliche Tarifpreise sind in den bisherigen Antworten nicht eindeutig enthalten und werden daher nicht angezeigt. Nach dem Update Home Assistant neu starten und das Dashboard neu laden.

## Version 0.10.0 – Anschlusskarte und Tarifübersicht

Die optionale Dashboard-Karte **Telekom Anschluss** zeigt die bevorzugte Anschlusstechnik, Download/Upload, gemeldete Verfügbarkeit, Regio-Netzbetreiber (falls bekannt), Glasfaser-Ausbaustatus, das gemeldete Ausbauende mit Countdown, die letzte erfolgreiche Prüfung und die einzelnen vom Backend gelieferten Tarife.

Dashboard bearbeiten → Karte hinzufügen → **Telekom Anschluss** wählen. Bei mehreren Adressen den jeweiligen Sensor **Anschlusstechnik** auswählen. Alternativ per YAML (Entitäts-ID anpassen):

```yaml
type: custom:telekom-status-card
title: Telekom Anschluss
entity: sensor.telekom_festnetz_anschlusstechnik
show_all_tariffs: false
```

Standardmäßig werden nur die Tarife der bevorzugten Technik gezeigt. Optional können alle gemeldeten Festnetztarife eingeblendet werden. Die Liste enthält nur konkret benannte, vom Backend gelieferte Festnetz-Angebote, keine erfundenen Geschwindigkeitsstufen, Hybrid- oder reinen Interessentenprodukte. Telekom liefert möglicherweise nur eine Auswahl. Die vorhandenen Sensoren und die optionale Netzkarte bleiben unverändert.

Der Sensor **Anschlusstechnik** erhält zusätzliche Attribute: `tariffs`, `tariff_list_reported`, `availability_status`, `fiber_availability_status`, `preferred_download_mbit_s`, `preferred_upload_mbit_s`, `fiber_status`, `fiber_build_start`, `fiber_build_end` und `checked_at`. Statuswerte: `available_reported` (Telekom T-Map meldet verfügbares Produkt), `offer_reported` (Angebot gemeldet), `planned` (Planung), `pre_marketing` (Vorvermarktung), `no_offer` (kein Angebot gemeldet), `unknown` (unbekannt). Der Glasfaserstatus wird separat angezeigt, auch wenn derzeit DSL bevorzugt wird. Kein Status garantiert Bestellbarkeit oder einen Aktivierungstermin. Der Countdown ist die Differenz zum gemeldeten Datum in Kalendertagen, kein eigener Sensor; ein verstrichenes Datum wird ausdrücklich gekennzeichnet.

Nach dem Update Home Assistant neu starten und das Dashboard neu laden. Die Karte wird nicht automatisch hinzugefügt und sendet keine eigenen Netzwerkabfragen.

## Version 0.9.2 – Bestehende Adresse ändern

Unter **Einstellungen → Geräte & Dienste → Telekom Festnetz → ⋮ am betreffenden Integrationseintrag → Neu konfigurieren** kann die gespeicherte Adresse geändert werden. Alle vorhandenen Werte (einschließlich Anzeigename und Prüfintervall) sind in einem direkt bearbeitbaren Formular vorausgefüllt.

Die neue Adresse wird vor dem Speichern geprüft. Ist sie bereits in einem anderen Eintrag eingerichtet oder schlägt die Prüfung fehl, bleibt die bisherige Konfiguration bestehen. Nach erfolgreicher Prüfung lädt Home Assistant denselben Eintrag neu. Geräte- und Entitäts-IDs, Dashboards, Automationen und bisherige Historie bleiben erhalten; bei einem Adresswechsel setzt sich die Historie der Sensoren daher mit den Werten des neuen Standorts fort.

## Version 0.9.1 – MagentaZuhause Regio

Die ACE-Verfügbarkeitsprüfung liefert Regio-Tarife über separate `wholebuy`-Empfehlungen und `wholebuyBandBreite`. Diese werden jetzt berücksichtigt, ebenso wie explizit verfügbare, als Regio bezeichnete Kupferprodukte in der adressgenauen T-Map-Abfrage. Ein regionaler Preis allein gilt nicht als Regio-Angebot.

- Glasfaser-Angebote haben wie bisher Vorrang.
- Ohne entsprechendes Glasfaser-Angebot wird der schnellere Anschluss aus Regio und gewöhnlichem Festnetz gewählt, bei gleichen Geschwindigkeiten reguläres Festnetz.
- Die beiden Bandbreiten stammen aus demselben Tarif. Fehlt Regio-Upload, bleibt er unbekannt; es wird kein DSL-Upload übernommen.
- Der vorhandene Sensor **Anschlusstechnik** zeigt bei ausgewähltem Regio „Regio (Partnernetz)“. Seine Attribute enthalten zusätzlich Regio-Angebot, Tarif, Netzbetreiber und Bandbreiten (soweit gemeldet), auch wenn Glasfaser oder schnelleres DSL bevorzugt wird. Es werden keine neuen Entitäten angelegt.

An einer öffentlichen Testadresse meldete ACE 16/2,4 Mbit/s allgemeines Festnetz und MagentaZuhause L Regio mit 100/40 Mbit/s über EWE TEL. Die T-Map bestätigte den Regio-Tarif. Die Angaben sind unverbindliche Anbieterangebote; insbesondere stellt ein Tarifangebot keine Aktivierungs- oder Bestellgarantie dar.

## Version 0.9.0 – Adressvorschläge bei der Einrichtung

1. Anzeigenamen und PLZ eingeben und bestätigen.
2. Die Telekom T-Map liefert Ortsvorschläge. Ein einzelner zurückgelieferter Ort wird vorausgefüllt; bei mehreren Treffern ist eine Auswahl möglich. Ort bei Bedarf manuell korrigieren.
3. Optional den Straßenanfang eingeben und bestätigen. Die passenden Straßen erscheinen als auswählbare Vorschläge im letzten Schritt. Vollständige Straße und Hausnummer bei Bedarf manuell ergänzen.

Die Suche liefert nur eine begrenzte Trefferauswahl, insbesondere bei PLZ mit mehreren Orten. Alle Adressfelder sind deshalb manuell korrigierbar; auch bei einem Suchfehler bleibt die Einrichtung möglich. Die Vorschläge werden nach Bestätigen der jeweiligen Schritte geladen (kein Live-Autocomplete bei jedem Tastendruck). Bestehende Adressen und Entitäten bleiben unverändert.

## Version 0.8.1 – Mausrad-Zoom

In der Verfügbarkeitskarte lässt sich der Kartenausschnitt jetzt auch mit dem Mausrad vergrößern und verkleinern. Leaflet zoomt zur Position des Mauszeigers; die vorhandenen Zoomtasten und Touch-Bedienung bleiben erhalten.

Nach dem HACS-Update Home Assistant neu starten und das Dashboard neu laden.

## Version 0.8.0 – Eigene kompakte Verfügbarkeitskarte

Der automatische Seitenleisten-Eintrag aus Version 0.6.0 entfällt nach dem Neustart. Die Integration stellt stattdessen eine benutzerdefinierte Dashboard-Karte bereit. Es wird keine Karte automatisch hinzugefügt und kein bestehendes Dashboard verändert.

1. Integration über HACS aktualisieren und Home Assistant neu starten.
2. Dashboard im Browser neu laden.
3. Gewünschtes Dashboard öffnen → Bearbeiten → Karte hinzufügen → **Telekom Verfügbarkeit** (unter benutzerdefinierten Karten) auswählen.
4. Titel und Kartenhöhe nach Wunsch einstellen und speichern.

Alternativ als manuelle Karte per YAML:

```yaml
type: custom:telekom-availability-card
title: Telekom Verfügbarkeit
height: 520
```

Der Titel und die Kartenhöhe in Pixeln (280–1200) sind optional. Die Integration lädt die Karten-Ressource automatisch; kein zweites HACS-Repository nötig. Falls die Karte nicht im Auswahlmenü erscheint, den Browser vollständig neu laden.

Die Karte verwendet eine eigene, direkt in Home Assistant gerenderte Leaflet-Oberfläche statt eines iframe. Sie lädt die echten öffentlichen Telekom-WMS-Layer für Glasfaser und DSL, darunter Glasfaser bis 2.000/1.000 Mbit/s, geplanter Ausbau und VDSL/DSL. Schalter, kompakte Legende, Zoom, Deutschland-Ansicht und Adresssuche sind direkt in die Karte integriert. Es gibt keine Mobilfunk-/Hotspot-Menüs. Bereits vorhandene Karten behalten ihre Konfiguration; Browser nach dem Update neu laden. Leaflet 1.9.4 (BSD-2-Clause, Lizenz im vendorten Ordner) wird lokal mitgeliefert.

Beim Anzeigen der Karte verbindet sich der Browser direkt mit der Telekom; die in Home Assistant hinterlegte Prüfadresse wird nicht automatisch übertragen. Die Flächendaten ersetzen nicht die adressgenaue Prüfung der Sensoren oder die verbindliche Bestellprüfung. Die manuell eingegebene Adresse wird über einen authentifizierten Home-Assistant-Websocket-Befehl ausschließlich an die öffentliche Telekom-Adresssuche weitergegeben; die Kartenkacheln werden direkt vom Browser geladen. Bei fehlgeschlagenen Kacheln darf nicht auf fehlende Verfügbarkeit geschlossen werden.

## Version 0.5.0 – Glasfaser 2.000

Die ältere ACE-Verfügbarkeitsabfrage kann für einen Standort nur den 1.000-Mbit/s-Tarif melden, obwohl der neuere Tarif Glasfaser 2.000 angeboten wird. Deshalb ergänzt die Integration die Abfrage mit der öffentlichen [Telekom T-Map](https://t-map.telekom.de/tmap2/coverage_checker/). Über die übereinstimmende KLS-Adress-ID wird ausschließlich die exakte Adresse geprüft. Explizit als verfügbar gemeldete Glasfaser-Produkte werden ausgewertet; es wird kein Tarif aus einer allgemeinen Geschwindigkeitsangabe oder einem benachbarten Gebäude abgeleitet.

Im Live-Test meldete ACE 1.000/500 Mbit/s, die T-Map für dieselbe Adresse 2.000/1.000 Mbit/s. Die Hauptsensoren zeigen den schnelleren gemeldeten Glasfaser-Tarif. In ihren Attributen zeigen `source` und `tmap_check` die Quelle und den Status der Zusatzprüfung. Bei einem Fehler in der T-Map bleibt die ACE-Abfrage funktionsfähig. Ein Angebot kann einen zukünftigen Aktivierungszeitpunkt haben; die Ergebnisse sind keine Bestellgarantie.

## Update von 0.1.0

In HACS die Integration erneut herunterladen/aktualisieren und Home Assistant neu starten.
Keine erneute Adress-Einrichtung nötig. Die vorhandenen Entitäts-IDs bleiben erhalten; die Einheiteneinstellung aus 0.1.0 wird nicht mehr verwendet. Beispiel: 6016 kbit/s → 6,016 Mbit/s. Alte Statistikwerte aus 0.1.0 wurden mit falscher bzw. fehlender Einheit aufgezeichnet; bei einer Statistik-Warnung unter Entwicklerwerkzeuge → Statistik die betroffenen alten Daten prüfen. Es werden keine historischen Daten automatisch gelöscht.

## Update auf 0.4.0 – Glasfaser bevorzugen, doppelte Entitäten entfernen

Bei einer expliziten Glasfaser-Angebotsmeldung (außer reiner Planung oder Vorvermarktung) zeigen die bisherigen Sensoren **Maximaler Download** und **Maximaler Upload** automatisch nur noch die Glasfaser-Werte. Fehlt ein Glasfaser-Wert, bleibt er unbekannt; es wird kein DSL-Wert unter Glasfaser angezeigt. Ohne entsprechendes Angebot bleiben die allgemeinen Festnetz-Bandbreiten sichtbar. Der neue Sensor **Anschlusstechnik** zeigt die gewählte Quelle.

Die drei bisherigen separaten Glasfaser- und Homes-Passed-Bandbreitensensoren werden beim Update aus der Entitätsregistrierung entfernt und nicht erneut angelegt. Die Hauptsensoren und der Glasfaser-Ausbaustatus bleiben erhalten. Automationen oder manuelle Dashboard-Karten, die die entfernten Entitäts-IDs verwenden, müssen gegebenenfalls auf die Hauptsensoren umgestellt werden. Es wird keine explizite Löschung der Recorder-Historie durchgeführt.

Die Adresse bleibt erhalten; Aktualisierung über HACS und Neustart genügen.

## Entitäten

| Entität | Bedeutung |
| --- | --- |
| Anschlusstechnik | Glasfaser (Angebot), Regio (Partnernetz), DSL / Festnetz, kein Angebot oder unbekannt |
| Maximaler Download | Download der bevorzugten Anschlusstechnik (Mbit/s) |
| Maximaler Upload | Upload der bevorzugten Anschlusstechnik (Mbit/s) |
| Glasfaser-Angebot gemeldet | An: explizite Glasfaser-Tarifempfehlung oder positive fiberBandbreite; aus: gültige Angebotsliste ohne Glasfaser und fiberBandbreite null |
| Glasfaser-Ausbaustatus | Gemeldeter tmagic-Status, z. B. Vorvermarktung, Homes Passed, vorbereitet, erschlossen oder angeschlossen |
| Glasfaser-Ausbaubeginn/-ende | Vom Backend gemeldeter Ausbauzeitraum (sofern vorhanden, keine Termingarantie) |
| Positive Bandbreite gemeldet | An bei einem positiven Download-Wert der gewählten Technik; aus bei null, unbekannt bei fehlendem Wert, keine verbindliche Aussage zur Bestellbarkeit |
| Letzte erfolgreiche Prüfung | UTC-Zeitstempel der letzten gültigen Antwort |
| Jetzt prüfen | Manuelle Abfrage, frühestens fünf Minuten nach dem letzten Abfrageversuch |

Bei Netzwerk- oder Datenformatfehlern werden seit 0.11.0 nach einer erfolgreichen Prüfung im laufenden Home Assistant die letzten gültigen Daten als veraltet markiert (`stale: true`), nicht als Bandbreite null. Ohne gültigen Datensatz bleibt die Integration technisch nicht verfügbar. Fehlende oder unverstandene Glasfaserwerte erscheinen als unbekannt, nicht als 0 oder aus. Glasfaser wird aus expliziten Datenfeldern und Tarifmerkmalen erkannt, nicht aus hohen DSL-Bandbreiten. Es werden keine Rohantworten oder Adressen in Logs bzw. Entitätsattributen veröffentlicht.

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

Adresse wird ausschließlich an die beiden Telekom-Webschnittstellen (ACE und T-Map) gesendet, nicht an GitHub. Bei der T-Map-Zusatzabfrage werden die KLS-Adress-ID und die von Telekom selbst ermittelten Kartenkoordinaten verwendet; weder KLS-ID noch Koordinaten werden in Sensoren oder Logs veröffentlicht. Adresse und Einstellungen sind in der lokalen Home-Assistant-Konfiguration gespeichert. Der Client fragt vor der Abfrage den CAPTCHA-Status ab und stoppt, wenn eine interaktive Prüfung verlangt wird. Es werden keine Schutzmaßnahmen umgangen und keine Bestellungen ausgelöst.

Schnittstellenreferenz: öffentlich einsehbarer [DSL-Monitoring-Client](https://github.com/aaronk6/dsl-monitoring/blob/main/telekom-verfuegbarkeit) (Feldnamen und Endpunkte; eigener Integrationscode). Offizielle [Telekom-Verfügbarkeitsprüfung](https://www.telekom.de/hilfe/internet-telefonie/internet/bandbreite-pruefen).

Nicht mit der Telekom verbunden. Für verbindliche Aussagen bitte den offiziellen Check verwenden.

## Diagnose und Fehler melden

Unter **Einstellungen → Geräte & Dienste → Telekom Festnetz → ⋮ → Diagnose herunterladen** stehen technische Statusdaten zur Verfügung. Die Diagnose enthält weder Adresse noch Koordinaten, KLS-ID, Konfiguration, Titel, Netzbetreiber oder Rohantworten. Bitte prüfe eine Datei trotzdem vor dem Veröffentlichen. Probleme können im [Issue-Tracker](https://github.com/mksp1996/telekom-festnetz-hacs/issues) gemeldet werden.

## Tests

`python -m unittest discover -s tests -v` (benötigt aiohttp). Tests prüfen den Client, Umrechnung und Parser anhand synthetischer Antworten. Ein erfolgreicher Live-Backend-Test bestätigte auch die neuen 2-Gbit/s-Tarifdaten der T-Map. Ein laufendes Home Assistant wird in diesen Tests nicht gestartet.

Die GitHub-Workflows prüfen das Repository mit der Marketplace-Validierung ohne ignorierte Prüfungen und Hassfest. Ein separater Lifecycle-Test nutzt das offizielle `pytest-homeassistant`-Paket (Home Assistant 2026.11.3 / Python ≥ 3.14.2) und synthetische Providerantworten:

```bash
python -m pip install -r requirements_test.txt
python -m pytest -q tests_ha
```

Dieser Test prüft Laden/Entladen, Bandbreiten, Einheiten und den Umgang mit einem Ausfall. Ein echter Telekom-Live-Test und ein Test der Dashboard-Karten in einer produktiven HA-Instanz sind davon unabhängig.


## Lizenz

Der eigene Integrationscode steht unter der [MIT-Lizenz](LICENSE). Die mitgelieferte Bibliothek Leaflet 1.9.4 bleibt unter ihrer ursprünglichen BSD-2-Clause-Lizenz (siehe vendorten Lizenztext). Marken und externe Kartendaten unterliegen den Rechten ihrer jeweiligen Inhaber.
