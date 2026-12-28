# RTL433 Auto Discovery Mapped installieren und betreiben

[English](../en/GUIDE.md) · [Konfigurationsreferenz](KONFIGURATION.md) · [Entwicklung](ENTWICKLUNG.md)

Der Mapper liest JSON-Telegramme von rtl_433 über MQTT. Er inventarisiert
empfangene Geräte und veröffentlicht nur freigegebene Geräte für Home
Assistant. Im Modus `map` bleibt eine fachliche Gerätekennung beispielsweise
für «Abstellraum» bestehen, auch wenn der Funksensor nach einem Batteriewechsel
eine andere ID meldet.

## Voraussetzungen und Installation

1. Verwende Home Assistant mit Supervisor und einer eingerichteten
   MQTT-Integration. Die App unterstützt amd64 und aarch64. rtl_433 muss
   JSON-Ereignisse an den MQTT-Broker senden. Der Mapper braucht keinen
   eigenen SDR-Stick. Der erste Test verwendet einen vom Produktivbetrieb
   getrennten Broker oder eine getrennte HA-Testinstanz.
2. Öffne **Einstellungen → Apps → App installieren → ⋮ → Repositories** und füge
   [https://github.com/norbyms/rtl_433_Auto-Discovery_mapped](https://github.com/norbyms/rtl_433_Auto-Discovery_mapped) hinzu. Öffne **RTL433 Auto Discovery Mapped**, wähle **Installieren** und warte, bis Home Assistant das Image gebaut hat.
3. Verbinde die Testinstanz und den Mapper mit demselben Testbroker.
   Bei angebotenem Supervisor-MQTT-Dienst kann `mqtt_host` leer bleiben.
   Für einen anderen Broker trägst du Host, Port und bei Bedarf
   Benutzername und Passwort in den App-Optionen ein. Prüfe, dass das
   Eingangs-Topic zu den rtl_433-Events passt. Für den Einstieg bleibt
   es `rtl433_example/+/events`.
4. Setze nur am isolierten Testbroker das Discovery-Präfix auf das
   von der Testinstanz verwendete Präfix, üblicherweise `homeassistant`.
   Standardmäßig verwendet die App `rtl433_mapped_discovery`, das eine
   HA-Integration mit Standardkonfiguration absichtlich nicht verarbeitet.
   Starte die App manuell und prüfe das Log auf eine erfolgreiche
   Verbindung. Die App startet ohne Freigaben.

Die Optionen findest du in der App. Die Datei `devices.yaml` liegt im
eigenen Konfigurationsordner der App, im Container unter `/config`.
Die zugehörige Freigabe auf Home Assistant heißt je nach Version
`app_configs` oder `addon_configs`. Der Ordner der lokalen App mit
dem Dockerfile ist davon getrennt.

## Erster Test und Anlernen

1. Sende am isolierten Broker per MQTT-Werkzeug eine **nicht retained**
   Nachricht an `rtl433_example/example/events`. Verwende beispielsweise
   `{"model":"LaCrosse-TX29IT","id":12,"temperature_C":17.4}`.
   Auf dem MQTT-Integrationsdialog von Home Assistant gibt es dafür
   die Funktion zum Veröffentlichen einer Nachricht.
2. Prüfe im App-Ordner `seen_devices.json` und `devices.generated.yaml`.
   Die erste Speicherung folgt nach dem ersten Empfang, weitere Änderungen
   normalerweise frühestens 600 Sekunden nach der jeweils letzten
   Speicherung. Ein unbekanntes Gerät sollte zunächst nur dort auftauchen.
3. Übertrage einen geprüften, auskommentierten Vorschlag in die manuell
   gepflegte `devices.yaml` oder verwende [das synthetische Beispiel](../../examples/devices.yaml).
   Bei einer leeren Liste ersetzt du `devices: []` durch `devices:`
   und fügst den Eintrag darunter ein. Prüfe Topic, Modell und Funk-ID.
   Wähle eine fachliche `device_id` und `mode: map`. Die Namen und
   Funk-IDs der Beispielgeräte sind Platzhalter.
4. Starte die App neu, damit sie `devices.yaml` einliest. Sende dasselbe
   Beispiel noch einmal und prüfe in HA, ob eine Temperaturentität
   unter dem Gerät «Example room» angelegt wird. Sende gegebenenfalls
   ein zweites Telegramm, falls HA beim ersten noch keine Zustände
   abonniert hatte. Ein Temperaturwert von 17,4 °C bestätigt die Strecke.
5. Für einen echten Fühler beobachte frische Telegramme am konkreten
   Eingang. Wenn mehrere gleichartige Sensoren in Reichweite sind,
   vergleiche gezielt die zeitgleichen Temperaturänderungen eines
   bekannten Fühlers. Ähnliche Temperaturen oder gleiche Funk-IDs
   allein reichen zur Zuordnung nicht aus.

**Batterie oder Fühler wechseln:** Ermittle die neue Funk-ID durch
frische passende Telegramme, idealerweise mit Batteriekennzeichen und
passender Temperaturänderung. Ändere nur `id` und nötigenfalls
andere Quellmerkmale in der Regel. `device_id`, Discovery-Präfix
und ggf. `legacy_discovery_id` bleiben gleich. Starte die App neu
und prüfe an der bisherigen HA-Entität einen frischen Messwert.
`mode: passthrough` ist für ein ausdrücklich freigegebenes Gerät
mit unveränderter Upstream-Discovery gedacht.

## Werte und Störungen beurteilen

| Beobachtung | Nächster Check |
| --- | --- |
| App verbindet sich nicht | Log, Broker-Adresse, Port, Zugangsdaten und ggf. CA-Datei prüfen. |
| Inventar leer | Ereignis-Topic und JSON prüfen. Retained-Rohereignisse sind kein frischer Empfang. |
| Inventar da, HA-Entität fehlt | Regel, Neustart nach Änderung, Discovery-Präfix und HA-MQTT-Broker prüfen. |
| Entität verfügbar, Wert fehlt | Ein weiteres Telegramm mit der betreffenden Messgröße abwarten. Zustände werden nicht retained gespeichert. |
| Entität wird `unavailable` | MQTT-Dienststatus, Gültigkeitsdauer und ggf. den aktivierten Kollisionsschutz prüfen. |
| Nach Batteriewechsel keine Aktualisierung | Neue ID im Inventar suchen und Zuordnung prüfen. Auf welchen Fühler sie zutrifft, separat belegen. |

**First Seen** und **Last Seen** sind lokale Empfangszeitpunkte. Auch
ein Telegramm mit identischen Messwerten aktualisiert Last Seen.
Doppeldekodierung bedeutet, dass ein Sendevorgang unter mehreren
Decoder-Modellen erscheinen kann. Eine Funk-ID-Kollision betrifft
verschiedene Sender mit derselben Funkidentität. Enge Paarungen bei
gleichen Daten und plausible Zeitspuren sind Hinweise; sie ersetzen
keine eindeutige physische Zuordnung. Der Mapper ordnet keine
kollidierenden Sender automatisch zu.

**Inventar bereinigen:** Stoppe die App, sichere `seen_devices.json`
und entferne nur die gewünschten Einträge aus der JSON-Liste `devices`.
Nach dem Neustart kann ein erneut empfangener Sender wieder auftauchen.
Das Inventar zu bereinigen entfernt keine HA-Entitäten oder gespeicherten
Discovery-Nachrichten. Die aktive `devices.yaml` bleibt maßgeblich.

## Update, Migration und Rückfall

- Sichere vor einem Update den App-Ordner mit den Regeln, MQTT-Optionen
  und dem Inventar. Baue oder installiere die neue Version unter
  demselben App-Slug und starte sie neu. Prüfe die installierte Version,
  Inventar, Beispielgerät und frische Zustände. Ein unveränderter
  Versionswert erfordert ggf. einen lokalen Rebuild statt eines Updates.
- Für einen Umstieg erfasse zuerst Discovery-Topic, `unique_id`,
  Gerätekennung, State-Topic und Verwendungsstellen der bestehenden
  Entitäten. Prüfe an einem isolierten Broker ein konkretes Gerät.
  `legacy_discovery_id` ist nur für eine belegte Upstream-Identität
  gedacht. Bestehende Dashboards und Historie hängen an der
  tatsächlich registrierten Entität, nicht am sichtbaren Gerätenamen.
- Vor der Umschaltung alte Optionen, Autostart und betroffene retained
  Discovery-Payloads sichern. Auf dem produktiven Eingang jeweils nur
  einen Discovery-Produzenten betreiben. Erst den bisherigen Dienst
  stoppen, dann den Mapper mit kontrollierter Freigabeliste starten.
  Vor dem Aktivieren des Autostarts Identitäten und neue Messwerte prüfen.
- Beim Rückfall den Mapper stoppen und seinen Autostart deaktivieren.
  Überschriebene Discovery-Payloads gezielt aus der Sicherung
  wiederherstellen, dann den bisherigen Dienst mit seinen alten
  Einstellungen starten. Neu erzeugte retained Nachrichten nur nach
  eindeutiger Zuordnung entfernen. Keine Sammellöschung am Broker
  durchführen. Eine nicht mehr sendende alte Funk-ID wird durch einen
  Software-Rückfall nicht wieder aktiv.
