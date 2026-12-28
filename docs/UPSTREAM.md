# Upstream and licensing / Upstream und Lizenzen

| Component / Bestandteil | Source / Quelle |
| --- | --- |
| App packaging / App-Paket | [pbkhrv/rtl_433-hass-addons](https://github.com/pbkhrv/rtl_433-hass-addons/tree/767f5ec908fb191d3c4a36a55ac897cc38d2fd9b), release 2026.05.14.0, upstream Auto Discovery 0.10.0. |
| Discovery logic / Discovery-Logik | [rtl_433_mqtt_hass.py](https://github.com/merbanan/rtl_433/blob/ea7d504877df751a202432d47dbb0c425ab0a93c/examples/rtl_433_mqtt_hass.py), rtl_433 tag 25.12. |
| HA image build / HA-Image-Build | Home Assistant Python 3.12 Alpine 3.21 base image family for amd64 and aarch64. |
| Runtime dependencies / Laufzeitabhängigkeiten | Paho MQTT 1.6.1, Eclipse Public License v2.0 / Eclipse Distribution License v1.0; PyYAML 6.0.3, MIT. |

DE: Das kombinierte Add-on wird unter der [GNU GPL Version 2](../LICENSE)
veröffentlicht. Das ursprüngliche App-Packaging steht unter der
[MIT-Lizenz](../LICENSE-MIT), einschließlich der Upstream-Nennung.
Dieses Repository enthält den Quellcode und die Build-Dateien des Add-ons.

EN: The combined add-on is distributed under the [GNU GPL version 2](../LICENSE).
The original app packaging is under the [MIT license](../LICENSE-MIT),
including the upstream attribution. This repository contains the add-on
source code and build files.

DE: Änderungen gegenüber dem Original umfassen ein optionales Diagnose-Log,
Inventar und YAML-Vorlage, explizite MQTT-Freigaben, getrennte Broker,
stabile Zuordnungen inkl. Legacy-IDs, Messwertablauf und Zeitspurhinweise.
Die ursprünglich verwendeten Discovery-Messgrößen stammen weiter aus
Upstream. Das Packaging baut lokal aus dem beigefügten Python-Code,
statt ihn zur Build-Zeit neu herunterzuladen.

EN: Changes include opt-in diagnostics, inventory and a YAML template,
explicit MQTT allowances, separate brokers, stable IDs including
legacy adoption, measurement expiry, and timing clues. Discovery field
mappings still come from upstream. Packaging builds from the included
Python sources instead of downloading them during the build.

The runtime dependencies are fetched when the container is built.
Die Laufzeitabhängigkeiten werden beim Image-Build bezogen.
