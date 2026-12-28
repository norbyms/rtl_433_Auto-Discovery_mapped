# Development and verification

[Deutsch](../de/ENTWICKLUNG.md) · [Guide](GUIDE.md) · [Upstream and licensing](../UPSTREAM.md)

## Source structure

| File | Role |
| --- | --- |
| `rtl433_auto_discovery_mapped/app/rtl_433_mqtt_hass.py` | Upstream field mappings, MQTT entry point, routing hook and discovery. The JSONL hook records decoded data and reception timestamps before the allowlist. |
| `rtl433_auto_discovery_mapped/app/mqtt_routing.py` | Connections and TLS, rule validation, loop prevention and MQTT availability. Unapproved devices generate no discovery or mapped state output. |
| `rtl433_auto_discovery_mapped/app/device_inventory.py` | Observations grouped by topic and source characteristics; atomic JSON and YAML exports. |
| `rtl433_auto_discovery_mapped/app/radio_statistics.py`, `rtl433_auto_discovery_mapped/app/period_tracks.py` | Session-based reception statistics and tentative collision evidence. No automatic transmitter separation. |
| `rtl433_auto_discovery_mapped/run.sh`, `rtl433_auto_discovery_mapped/app/launch.py` | Supervisor/Bashio integration and local app configuration. |

An inventory row has a structured JSON identity derived from the input topic
and available source fields. First and Last Seen are Unix timestamps in
nanoseconds. Relative gaps use a monotonic clock within a process run.
JSONL diagnostics include the original decoded payload, receive times,
input topic and MQTT flags. The statistics exclude retained and MQTT-DUP
messages from fresh radio receptions. Mapped state topics derive from the
logical ID, not the radio ID. States are not retained, so fresh messages
are needed after consumers restart.

## Reproduce

Install the pinned dependencies and run the tool with an adapted MQTT config. Put your rules in `devices.yaml` in the same private configuration directory.

```sh
python3 -m venv .venv
.venv/bin/python -m pip install paho-mqtt==1.6.1 PyYAML==6.0.3
.venv/bin/python rtl433_auto_discovery_mapped/app/rtl_433_mqtt_hass.py --mqtt-config /path/to/config/mqtt.yaml --inventory-dir /path/to/config
```

## Verification status

Verified: ARM64 image build and container startup, native AMD64
Supervisor installation and test app upgrade, inventory across restart,
state expiry, and HA registry identity across a radio ID change.
Passthrough was compared with existing discovery using real
telegrams. A physical battery test confirmed that the same registered
HA entity received fresh values after remapping. Reconnects, topic
loop prevention, and split broker routing were tested with isolated brokers.

Compatibility with every rtl_433 model has not been established.
A full HA Core restart with a test automation, a TLS end-to-end test
and broader field validation of collision handling are still open.
Bundled examples and test messages are synthetic.
