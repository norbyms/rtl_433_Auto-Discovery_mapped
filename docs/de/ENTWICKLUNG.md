# Entwicklung und Abnahme

[English](../en/DEVELOPMENT.md) · [Anleitung](ANLEITUNG.md) · [Upstream und Lizenzen](../UPSTREAM.md)

## Quellstruktur

| Datei | Aufgabe |
| --- | --- |
| `rtl433_auto_discovery_mapped/app/rtl_433_mqtt_hass.py` | Upstream-Feldzuordnung, MQTT-Ereigniseinstieg, Dispatch und Discovery. Der JSONL-Hook zeichnet dekodierte Daten und Empfangszeiten vor der Freigabe auf. |
| `rtl433_auto_discovery_mapped/app/mqtt_routing.py` | Verbindungen und TLS, Regelprüfung, Filterschutz und MQTT-Verfügbarkeit. Wenn kein passendes Gerät freigegeben ist, erzeugt der Router keine Discovery oder gemappten Messwerte. |
| `rtl433_auto_discovery_mapped/app/device_inventory.py` | Beobachtungen je Topic und Quellmerkmalen, atomare Speicherung von JSON und Vorschlags-YAML. |
| `rtl433_auto_discovery_mapped/app/radio_statistics.py`, `rtl433_auto_discovery_mapped/app/period_tracks.py` | Aussagebegrenzte, sitzungsbezogene Empfangsstatistik und Kollisionshinweise. Keine automatische Auftrennung der Sender. |
| `rtl433_auto_discovery_mapped/run.sh`, `rtl433_auto_discovery_mapped/app/launch.py` | Supervisor-/Bashio-Integration und sicher getrennte lokale Konfiguration. |

Ein Inventareintrag hat einen JSON-Schlüssel aus dem Eingangs-Topic
und vorhandenen Identitätsmerkmalen. First/Last Seen werden als Unix-Zeit
in Nanosekunden gespeichert. Die monotone Uhr dient zur Berechnung
relativer Abstände in einem Lauf. JSONL enthält die dekodierte Rohpayload,
Empfangszeiten, Eingangstopic und MQTT-Flags. Retained und MQTT-DUP
gelten in der Statistik nicht als frischer Funkempfang. Der Output-Pfad
für gemappte Messwerte hängt von der logischen Kennung, nicht von der
Funk-ID ab. Messwerte sind nicht retained. Neu gestartete Empfänger
benötigen frische MQTT-Zustände.

## Reproduzieren

Installiere die festgelegten Abhängigkeiten und starte das Programm mit einer angepassten MQTT-Konfiguration. Lege deine Regeln als `devices.yaml` im selben privaten Konfigurationsordner ab.

```sh
python3 -m venv .venv
.venv/bin/python -m pip install paho-mqtt==1.6.1 PyYAML==6.0.3
.venv/bin/python rtl433_auto_discovery_mapped/app/rtl_433_mqtt_hass.py --mqtt-config /path/to/config/mqtt.yaml --inventory-dir /path/to/config
```

## Stand der Abnahme

Geprüft sind ARM64-Build und Containerstart, native AMD64-Installation
mit Supervisor und Upgrade eines Test-Add-ons, Inventar über Neustart,
Zustandsablauf und HA-Registry-Identität bei Änderung der Funk-ID.
Passthrough wurde mit Live-Telegrammen gegen bereits gespeicherte
Discovery verglichen. Ein physischer Batterietest bestätigte die
Fortsetzung unter derselben registrierten HA-Entität nach Änderung der
Zuordnung. Wiederverbindung, Schleifenschutz und Brokertrennung wurden
mit isolierten MQTT-Brokern geprüft.

Kein flächendeckender Nachweis für jedes von rtl_433 unterstützte
Modell. Vollständiger HA-Core-Neustart mit Testautomation, TLS-Ende-zu-Ende-
Test und flächendeckende Kollisionsprüfung sind noch offene Abnahmen.
Die enthaltenen Beispiele und Prüftelegramme sind synthetisch.
