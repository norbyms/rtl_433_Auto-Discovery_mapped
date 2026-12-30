# RTL433 Auto Discovery Mapped

[English](README.md) · [Installation](docs/de/ANLEITUNG.md) · [Konfiguration](docs/de/KONFIGURATION.md)

**Der Kühlschrankfühler soll nach dem Batteriewechsel derselbe bleiben. Und der Reifendrucksensor eines vorbeifahrenden Autos soll nicht im Dashboard auftauchen.**

Vielleicht kennst du das: Der Fühler im Kühlschrank bekommt eine neue Batterie. Danach empfängt rtl_433 wieder Messwerte, aber in Home Assistant taucht ein neuer Sensor auf. Das Dashboard zeigt weiterhin den alten Eintrag, der keine neuen Werte mehr bekommt. Der Grund kann eine geänderte Funk-ID sein. Manche Sensoren vergeben sie beim Einschalten neu.

In einer belebten Umgebung kommt ein zweites Problem dazu. Die Antenne empfängt auch Signale von Sensoren aus der Nachbarschaft und gegebenenfalls von Fahrzeugen in Reichweite. Wenn rtl_433 ein solches Signal dekodiert und der Discovery-Dienst es unterstützt, kann Home Assistant dafür Entitäten anlegen. So wächst die Liste auch dann, wenn du selbst gar kein neues Gerät aufgestellt hast.

![Beim üblichen Auto Discovery können neben eigenen Sensoren auch unterstützte Geräte aus der Umgebung in Home Assistant auftauchen.](diagrams/01-standard-de.drawio.svg)

## Was der Mapper ändert

Der **RTL433 Auto Discovery Mapped** ist eine Erweiterung von **rtl_433 MQTT Auto Discovery** für Home Assistant. Dein Empfänger liefert weiter dieselben Funkdaten. Der Mapper führt daraus ein Inventar: Dort siehst du, welches Modell mit welcher Funk-ID empfangen wurde und wann es zuletzt gesendet hat. Erst deine Regeln entscheiden, welche Geräte Home Assistant über Discovery anlegt.

Dieses Projekt ist vom [rtl_433 MQTT Auto Discovery Add-on von pbkhrv](https://github.com/pbkhrv/rtl_433-hass-addons/tree/main/rtl_433_mqtt_autodiscovery) abgeleitet und enthält angepassten Discovery-Code aus [rtl_433](https://github.com/merbanan/rtl_433). Die verwendeten Quellstände und Lizenzangaben stehen unter [Upstream und Lizenzen](docs/UPSTREAM.md).

![Der Mapper ordnet den Kühlschrank einer festen Messstelle zu, behält die Wetterstation bei und erfasst den unbekannten Sensor nur im Inventar.](diagrams/02-mapper-de.drawio.svg)

| Regel | Wann du sie verwendest | Was in Home Assistant ankommt |
| --- | --- | --- |
| **Zuordnen** (`map`) | Ein Fühler misst an einem festen Ort, kann aber seine Funk-ID wechseln. | Eine feste Messstelle wie **Kühlschrank** mit aktuellen Werten. |
| **Durchreichen** (`passthrough`) | Deine Wetterstation ist bereits eingerichtet und soll ihre bisherige Kennung behalten. | Die bisherige Auto-Discovery für dieses ausdrücklich freigegebene Gerät. |
| **Ignorieren** (`ignore`) | Du empfängst einen Sensor, dessen Werte du nicht brauchst. | Keine neue Entität durch den Mapper. Der Empfang bleibt im Inventar sichtbar. |

Ohne passende Regel bleibt ein Gerät ebenfalls im Inventar. Du musst also keine Liste mit allen Geräten der Nachbarschaft pflegen. Bereits angelegte Einträge räumt der Mapper beim Wechsel nicht automatisch auf.

## Ein Beispiel: derselbe Kühlschrank, eine neue Funk-ID

Im Inventar steht ein Fühler vom Modell `LaCrosse-TX29IT` mit der Funk-ID **12**. Du weißt, dass er im Kühlschrank liegt. Gibst du ihm die feste Kennung `kuehlschrank`, stehen dahinter künftig seine Messwerte. Für die bereits eingerichtete Wetterstation wählst du Durchreichen:

```yaml
devices:
  # Feste Messstelle, auch wenn der Fühler später eine neue Funk-ID bekommt.
  - model: LaCrosse-TX29IT
    id: 12
    mode: map
    device_id: kuehlschrank
    name: Kühlschrank

  # Die Wetterstation soll in Home Assistant so bleiben, wie sie ist.
  - model: Bresser-6in1
    id: 12345
    mode: passthrough
```

Die IDs sind Beispielwerte. Setze bei dir die im Inventar beobachteten Werte ein. Meldet sich der Kühlschrankfühler nach dem Batteriewechsel mit ID **13**, prüfst du, ob es wirklich derselbe Fühler ist. Dann änderst du in der ersten Regel nur `id: 12` in `id: 13` und startest den Mapper neu. `device_id: kuehlschrank` bleibt stehen. Das Dashboard kann dieselbe Home-Assistant-Entität weiterverwenden und erhält darüber die neuen Werte.

Eine bestehende Entität aus der ursprünglichen Auto-Discovery kannst du bei einer Migration gezielt übernehmen. Dafür muss ihre bisherige Discovery-Kennung belegt sein. Wie das geht, steht in der [Migrationsanleitung](docs/de/ANLEITUNG.md#update-migration-und-rückfall).

## Ausprobieren

[Repository zu Home Assistant hinzufügen](https://my.home-assistant.io/redirect/supervisor_add_addon_repository/?repository_url=https%3A%2F%2Fgithub.com%2Fnorbyms%2Frtl_433_Auto-Discovery_mapped)

[**Zur Installation und zum ersten Fühler**](docs/de/ANLEITUNG.md) · [Beispielkonfigurationen](examples/) · [Details für Entwickler](docs/de/ENTWICKLUNG.md)

Der Mapper setzt rtl_433, einen MQTT-Broker und Home Assistant mit MQTT-Integration voraus. Das Add-on benötigt keinen zweiten Funkempfänger. Für den ersten Versuch empfiehlt sich ein isolierter Testbroker. Ein echter Batteriewechsel wurde bereits geprüft: Die Funk-ID änderte sich, die bestehende Dashboard-Entität erhielt danach frische Messwerte.

Weiterführend: [Upstream und Lizenzen](docs/UPSTREAM.md). Die beiden Abbildungen sind mit [Diagrams.net bearbeitbar](diagrams/README.md).
