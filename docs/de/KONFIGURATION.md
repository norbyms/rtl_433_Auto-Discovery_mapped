# Konfigurationsreferenz

[English](../en/CONFIGURATION.md) · [Anleitung](ANLEITUNG.md)

## App-Optionen und Dateien

| Einstellung | Zweck |
| --- | --- |
| `mqtt_host`, `mqtt_port` | Brokeradresse und Port. Bei leerem Host wird der vom Supervisor angebotene MQTT-Dienst verwendet, falls vorhanden. |
| `mqtt_user`, `mqtt_password` | Zugang für einen explizit konfigurierten Broker. Werte privat in den App-Optionen verwalten. |
| `rtl_topic` | Einfacher Filter für JSON-Ereignisse. Standard `rtl433_example/+/events`. |
| `discovery_prefix`, `state_prefix` | Getrennte Ausgabepräfixe. Sie dürfen keinem Eingangs-Root entsprechen. |
| `mqtt_retain` | Retained Discovery für Passthrough. Mapping-Discovery ist immer retained, gemappte Messwerte nie. |
| `discovery_interval`, `force_update` | Mindestabstand für erneute Discovery desselben Schlüssels und optionales Erzwingen von HA-Updates. |
| `device_topic_suffix` | Upstream-Gerätetopic-Suffix für Passthrough. Leer verwendet den Originalaufbau `devices[/type][/model][/subtype][/channel][/id]`. |
| `diagnostic_log`, `log_level` | Optionales JSONL-Diagnoselog und App-Logstufe. Debug kann Rohtelegramme enthalten. |
| `inventory_write_interval` | Mindestabstand pro Datei. Standard 600 Sekunden; das App-Schema erlaubt 600–86400. |

`devices.yaml` enthält manuelle Freigaben. `seen_devices.json` und
`devices.generated.yaml` werden von der App geschrieben. Änderungen an
`devices.yaml` werden beim App-Neustart eingelesen. Beim Absturz können
noch nicht gespeicherte Beobachtungen verloren gehen. Die Inventardatei
und Diagnose enthalten Rohpayloads und gehören in private Ablagen.

## Geräte und Klassen

| Schlüssel | Bedeutung |
| --- | --- |
| `model`, `id`, `topic` | Modell wie im JSON-Ereignis, Funk-ID als Zahl oder Zeichenkette, optional exaktes Eingangs-Topic. Für Mapping ist eine konkrete ID nötig. Zahl `12` und Text `"12"` sind verschieden. |
| `protocol`, `channel`, `type`, `subtype` | Optionale exakte Kriterien aus dem Ereignis. Damit lassen sich Quellen genauer eingrenzen. |
| `mode` | `ignore` inventarisiert nur, `map` schreibt eigene Discovery und Zustände, `passthrough` verwendet Original-Discovery. Ohne passende Regel bleibt das Gerät nur im Inventar. |
| `device_id`, `name` | Stabile, eindeutige logische Kennung für `map` und optionaler Anzeigename. Für die ID Kleinbuchstaben, Zahlen, Unterstriche oder Bindestriche verwenden, mit Buchstabe oder Zahl am Anfang. |
| `legacy_discovery_id` | Optionaler vorhandener Upstream-Discovery-Geräteschlüssel. Nur aus einer gesicherten Discovery-Payload übernehmen und auf doppelte Nutzung prüfen. |
| `device_class` | Name einer definierten Klasse aus `device_classes`. |
| `expire_after`, `measurements.<feld>.expire_after` | Gültigkeit in positiven ganzen Sekunden. Reihenfolge: Messgröße vor Gerät vor Geräteklasse vor `mqtt.default_expire_after` (Standard 3600). Die Einstellung gilt für Sensoren und Binärsensoren im Mapping. |

Klassen können `models` für die Inventarreferenz und `expire_after`
für Mapping enthalten. `expected_interval` und `interval_tolerance`
sind Zeitangaben in Sekunden für die getrennte Zeitspurprüfung.
`collision_detection: true` aktiviert einen Schutz nur für gemappte
Geräte dieser Klasse. Dafür sind eine unabhängig gemessene Sollperiode
und ein konkretes Eingangs-Topic in der Regel nötig. Die App wartet
bis zu einer kompatiblen Spur; bei plausiblem Kollisionsverdacht
verriegelt sie die Ausgabe für die Prozesslaufzeit. Nach einem Neustart
sind neue Beobachtungen nötig. Ohne aktivierten Schutz bleiben
statistische Hinweise rein informativ.

Regeln dürfen sich nicht überschneiden und Mapping-Ziele dürfen nicht
doppelt vergeben werden. Ein konkretes Topic pro Gerät ist besonders
bei mehreren Empfängern sinnvoll. Original-Passthrough-Identitäten
verschiedener Empfänger können sich überschneiden, wenn die Originaldaten
dieselbe Geräte-ID bilden. Lege in diesem Fall eine eindeutige Quelle
fest oder nutze eine getrennte logische Zuordnung.

## Ein Broker, getrennte Broker und eigenständiger Betrieb

Im Standardfall lässt du `mqtt.yaml` weg. Eine Datei dieses Namens im
App-Konfigurationsordner überschreibt die einfachen MQTT-Verbindungs-
und Topic-Optionen. Diagnose-, Log-, Inventarintervall- und
Passthrough-Suffixoptionen gelten weiterhin.
[Ein-Broker-Beispiel](../../examples/mqtt.yaml) · [Zwei-Broker-Beispiel](../../examples/mqtt.split.yaml)

- `mqtt.source` enthält Host, Port (Standard 1883), optionale
  `client_id` und die Liste `subscriptions`. Muster haben die Form
  `<root>/<receiver>/events`; nur die Empfängerebene darf `+`
  verwenden. Überlappende Filter werden abgelehnt.
- `mqtt.destination` enthält `discovery_prefix` und `state_prefix`.
  Stehen dort nur die Präfixe, verwendet das Ziel dieselbe Verbindung.
  Mit eigenem Host und Port wird eine zweite Verbindung geöffnet.
  Bei getrennten Broker-Adressen werden freigegebene skalare
  Passthrough-Zustände zusätzlich auf dem Zielbroker publiziert.
- Zugangsdaten in der erweiterten Datei über `username_env` und
  `password_env` referenzieren. Für den Nutzernamen ist alternativ
  `username` möglich. Der App-Wrapper stellt die einfache Anmeldung
  als `MQTT_USERNAME` und `MQTT_PASSWORD` bereit. Verschiedene
  Passwortpaare aus beliebigen Umgebungsvariablen lassen sich beim
  eigenständigen Start oder im separat konfigurierten Testcontainer
  bereitstellen. Die Home-Assistant-App hat dafür derzeit kein
  zweites Paar Eingabefelder. Klartext-Passwörter gehören nicht in
  `mqtt.yaml` oder Beispielarchive.
- Mit `tls.enabled: true` prüft der Client das Serverzertifikat.
  Optional `ca_file` für eine eigene CA und gemeinsam `cert_file`
  und `key_file` für ein Client-Zertifikat angeben. Dateipfade müssen
  aus dem laufenden Container erreichbar sein, beispielsweise unter
  `/config/certs`. Schlüssel und Zertifikatsmaterial privat halten.
- Für Linux oder Pi außerhalb des Supervisors die gepinnten
  Python-Pakete gemäß [Entwicklungsanleitung](ENTWICKLUNG.md)
  installieren und den Kern mit `--mqtt-config` und `--inventory-dir`
  starten. Ohne `--mqtt-config` gilt der alte Upstream-Discovery-Modus.
  Der normale Add-on-Start verwendet immer die Freigaberegeln.
