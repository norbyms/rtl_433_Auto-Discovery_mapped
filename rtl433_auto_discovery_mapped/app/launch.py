"""Startoptionen des Add-ons / Add-on runtime options."""

import json
import os
from pathlib import Path
import sys
import tempfile


def setting(name, default=""):
    value = os.environ.get(name)
    return default if value in ("", "null", None) else value


def main():
    directory = Path(setting("INVENTORY_DIR", "/config"))
    interval = setting("INVENTORY_WRITE_INTERVAL", "600")
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    custom_config = directory / "mqtt.yaml"
    host = setting("MQTT_HOST")
    if custom_config.is_file():
        config = custom_config
    else:
        if not host:
            raise SystemExit("Kein MQTT-Broker / no MQTT broker configured")
        try:
            port = int(setting("MQTT_PORT", "1883"))
        except ValueError:
            raise SystemExit("Ungültiger MQTT-Port / invalid MQTT port")
        source = {
            "host": host,
            "port": port,
            "subscriptions": [setting("RTL_TOPIC", "rtl433_example/+/events")],
        }
        if setting("MQTT_USERNAME"):
            source["username_env"] = "MQTT_USERNAME"
        if setting("MQTT_PASSWORD"):
            source["password_env"] = "MQTT_PASSWORD"
        destination = {
            "discovery_prefix": setting("DISCOVERY_PREFIX", "rtl433_mapped_discovery"),
            "state_prefix": setting("STATE_PREFIX", "rtl433_mapped"),
        }
        # Konfiguration in /tmp referenziert nur Variablennamen für Zugangsdaten.
        # The temporary broker file references environment variable names only.
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", prefix="rtl433-mqtt-",
                                         suffix=".json", delete=False) as handle:
            json.dump({"mqtt": {"source": source, "destination": destination}}, handle)
            config = Path(handle.name)
    executable = str(Path(__file__).with_name("rtl_433_mqtt_hass.py"))
    args = [sys.executable, "-u", executable, "--mqtt-config", str(config),
            "--inventory-dir", str(directory), "--inventory-write-interval", interval,
            "--interval", setting("DISCOVERY_INTERVAL", "600")]
    suffix = setting("DEVICE_TOPIC_SUFFIX")
    if suffix:
        args += ["-T", suffix]
    for variable, flag, default in (
        ("MQTT_RETAIN", "--retain", "true"),
        ("FORCE_UPDATE", "-f", "false"),
    ):
        if setting(variable, default).lower() == "true":
            args.append(flag)
    level = setting("LOG_LEVEL", "default")
    if level in ("debug", "quiet"):
        args.append("--" + level)
    if setting("DIAGNOSTIC_LOG", "false").lower() == "true":
        args += ["--diagnostic-jsonl", str(directory / "diagnostics.jsonl")]
    os.execv(sys.executable, args)


if __name__ == "__main__":
    main()
