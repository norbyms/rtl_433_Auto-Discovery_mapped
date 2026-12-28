"""Persistentes Funkinventar / Persistent inventory of radio observations."""

from datetime import datetime, timezone
import json
import logging
import os
from pathlib import Path
import tempfile
import threading
import time

import yaml


MIN_WRITE_INTERVAL = 600
IDENTITY_FIELDS = ("model", "id", "protocol", "channel", "type", "subtype")
DISPLAY_FIELDS = ("temperature_C", "humidity", "battery_ok", "wind_avg_m_s", "rain_mm")


def identity(topic, payload):
    """Quellen und vorhandene Merkmale trennen / Separate sources and present fields."""
    return {"topic": topic, **{name: payload[name] for name in IDENTITY_FIELDS if name in payload}}


def encoded(value):
    return json.dumps(value, ensure_ascii=True, sort_keys=True, separators=(",", ":"), allow_nan=False)


def sortable_id(value):
    if type(value) is int:
        return (0, value)
    if type(value) is str and value.removeprefix("-").isascii() and value.removeprefix("-").isdigit():
        try:
            return (0, int(value))
        except ValueError:
            pass
    return (1, encoded(value))


def sort_key(selector):
    return (sortable_id(selector.get("id")), encoded(selector.get("model")),
            encoded(selector.get("topic")), encoded(selector))


def matches(rule, selector):
    fields = ("topic", *IDENTITY_FIELDS)
    return all(name not in rule or (name in selector and encoded(rule[name]) == encoded(selector[name]))
               for name in fields)


def utc_label(unix_ns):
    return datetime.fromtimestamp(unix_ns // 1_000_000_000, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def atomic_write(path, text):
    # Im Zielordner schreiben und erst nach vollständiger Ausgabe ersetzen.
    # Write in the destination directory and replace only after a complete write.
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False) as handle:
        temporary = Path(handle.name)
        try:
            handle.write(text)
            handle.flush()
            os.fsync(handle.fileno())
            handle.close()
            os.replace(temporary, path)
        finally:
            temporary.unlink(missing_ok=True)


class DeviceInventory:
    """Laufzeitstatus und Schreibgrenzen / Runtime state and write limits."""

    def __init__(self, directory, write_interval=MIN_WRITE_INTERVAL, *, clock=time.monotonic):
        if write_interval < MIN_WRITE_INTERVAL:
            raise ValueError("Mindestabstand / minimum write interval: 600 s")
        self.directory = Path(directory)
        self.directory.mkdir(mode=0o700, parents=True, exist_ok=True)
        self.inventory_path = self.directory / "seen_devices.json"
        self.template_path = self.directory / "devices.generated.yaml"
        self.config_path = self.directory / "devices.yaml"
        self.rules = self._load_rules()
        self.entries = self._load_inventory()
        # Erst hier importieren: Statistik nutzt den gemeinsamen Inventarschlüssel.
        # Import here because statistics share the inventory identity helpers.
        from radio_statistics import RadioStatistics

        self.statistics = RadioStatistics()
        self.interval = write_interval
        self.clock = clock
        self.lock = threading.Lock()
        self.pending = set()
        self.due = {}
        for path in (self.inventory_path, self.template_path):
            if path.exists():
                # Auch ein Neustart hebt die Sperrfrist nicht auf.
                # A restart does not clear a recent write's cooldown.
                age = max(0, time.time() - path.stat().st_mtime)
                self.due[path] = self.clock() + max(0, self.interval - age)
            else:
                self.due[path] = self.clock()
        for row in self.entries.values():
            mapping = self._mapping(row["identity"])
            if row.get("mapping") != mapping:
                row["mapping"] = mapping
                self.pending.add(self.inventory_path)
        if self.entries or self.config_path.exists():
            self.pending.add(self.template_path)

    def _load_rules(self):
        if not self.config_path.exists():
            return {"devices": []}
        try:
            config = yaml.safe_load(self.config_path.read_text(encoding="utf-8"))
        except yaml.YAMLError as error:
            raise ValueError("Ungültiges YAML / invalid YAML in devices.yaml") from error
        if not isinstance(config, dict) or set(config) - {"devices", "device_classes"}:
            raise ValueError("Ungültige Geräte-Konfiguration / invalid devices.yaml")
        rules = config.get("devices", [])
        if not isinstance(rules, list) or any(
            not isinstance(rule, dict) or not isinstance(rule.get("model"), str)
            or rule.get("mode") not in ("ignore", "map", "passthrough") for rule in rules
        ):
            raise ValueError("Ungültige Geräteregeln / invalid device rules")
        # Geräte-Konfiguration enthält Zuordnungen, keine Verbindungseinstellungen.
        # Device configuration contains assignments, not connection settings.
        encoded(config)
        return config

    def _load_inventory(self):
        if not self.inventory_path.exists():
            return {}
        try:
            document = json.loads(self.inventory_path.read_text(encoding="utf-8"))
            if not isinstance(document, dict) or document.get("version") != 1:
                raise ValueError("invalid inventory version")
            entries = {}
            if not isinstance(document["devices"], list):
                raise ValueError("invalid inventory entries")
            for row in document["devices"]:
                selector = row["identity"]
                payload = row["last_payload"]
                if not isinstance(selector["topic"], str) or not isinstance(payload, dict):
                    raise ValueError("invalid observation")
                key = encoded(selector)
                if key != encoded(identity(selector["topic"], payload)) or key in entries:
                    raise ValueError("inconsistent observation identity")
                first, last, count = row["first_seen"], row["last_seen"], row["message_count"]
                if not all(type(value) is int for value in (first, last, count)):
                    raise ValueError("invalid timestamp or counter")
                if not 0 <= first <= last or count < 1:
                    raise ValueError("invalid timestamp or counter")
                utc_label(last)
                entries[key] = row
            return entries
        except (ValueError, KeyError, TypeError, OverflowError) as error:
            raise ValueError("Beschädigtes Inventar / damaged inventory: " + str(self.inventory_path)) from error

    def _mapping(self, selector):
        applicable = [rule for rule in self.rules.get("devices", []) if matches(rule, selector)]
        return applicable[0] if len(applicable) == 1 else None

    def observe(self, topic, payload, received_at_ns, *, monotonic_ns=None, mqtt_dup=False):
        if not isinstance(payload, dict) or not isinstance(payload.get("model"), str):
            return
        selector = identity(topic, payload)
        try:
            key = encoded(selector)
            encoded(payload)
        except (ValueError, RecursionError):
            logging.warning("Ungültiges Inventar-Telegramm / invalid inventory telegram")
            return
        with self.lock:
            if monotonic_ns is not None and not mqtt_dup:
                self.statistics.observe(topic, payload, monotonic_ns)
            row = self.entries.setdefault(key, {
                "identity": selector, "first_seen": received_at_ns,
                "last_seen": received_at_ns, "message_count": 0,
            })
            if received_at_ns >= row["last_seen"] or "last_payload" not in row:
                row["last_seen"] = received_at_ns
                row["last_payload"] = payload.copy()
            row["message_count"] += 1
            row["mapping"] = self._mapping(selector)
            self.pending.update((self.inventory_path, self.template_path))

    def _configured_reference(self, row):
        classes = self.rules.get("device_classes", {})
        if not isinstance(classes, dict):
            return None
        name = (row.get("mapping") or {}).get("device_class")
        if not name:
            candidates = [
                label for label, options in classes.items()
                if isinstance(options, dict) and isinstance(options.get("models"), list)
                and row["identity"]["model"] in options["models"]
            ]
            if len(candidates) != 1:
                return None
            name = candidates[0]
        if not isinstance(name, str) or not isinstance(classes.get(name), dict):
            return None
        settings = classes[name]
        interval = settings.get("expected_interval")
        tolerance = settings.get("interval_tolerance")
        return {"device_class": name, "expected_interval": interval, "interval_tolerance": tolerance}

    def reset_observation_window(self):
        # Reconnect-Empfänge nicht mit einer alten Zeitspur mischen.
        # Do not mix post-reconnect receptions with the old trace.
        with self.lock:
            self.statistics.histories.clear()
            self.statistics.groups.clear()

    def assess_collision(self, topic, payload, expected_interval, interval_tolerance):
        with self.lock:
            return self.statistics.collision(identity(topic, payload), expected_interval, interval_tolerance)

    def _reported_rows(self):
        for row in sorted(self.entries.values(), key=lambda row: sort_key(row["identity"])):
            result = row.copy()
            stats = self.statistics.report(row["identity"])
            if stats:
                result["statistics"] = stats
            reference = self._configured_reference(row)
            result.pop("collision", None)
            if reference is not None:
                result["configured_reference"] = reference
                if reference["expected_interval"] is not None:
                    try:
                        result["collision"] = self.statistics.collision(
                            row["identity"], reference["expected_interval"], reference["interval_tolerance"]
                        )
                    except ValueError:
                        result["collision"] = {"result": "invalid_reference"}
            else:
                result.pop("configured_reference", None)
            yield result

    def _render_template(self):
        # Nur die manuelle Datei ist verbindlich / Only the manual file is authoritative.
        config = dict(self.rules)
        config["devices"] = sorted(config.get("devices", []), key=sort_key)
        output = [
            "# Generiert, nur als Vorlage / Generated, for reference only.",
            "# Manuelle Zuordnungen in devices.yaml / Edit assignments in devices.yaml.",
            yaml.safe_dump(config, allow_unicode=True, sort_keys=False).rstrip(),
        ]
        for row in self._reported_rows():
            selector = row["identity"]
            rules = [rule for rule in config["devices"] if matches(rule, selector)]
            output.extend((
                "",
                "# Beobachtet / Observed: " + encoded(selector),
                "# Erster Empfang / First seen: " + utc_label(row["first_seen"]),
                "# Letzter Empfang / Last seen: " + utc_label(row["last_seen"]),
                "# Ereignisse / Events: " + str(row["message_count"]),
                "# Letzte Werte / Latest values: " + encoded({
                    key: row["last_payload"][key] for key in DISPLAY_FIELDS if key in row["last_payload"]
                }),
            ))
            statistics = row.get("statistics", {})
            reference = row.get("configured_reference")
            if reference:
                output.append("# Konfigurierte Referenz / Configured reference: " + encoded(reference))
            collision = row.get("collision")
            if collision:
                output.append("# Zeitspurprüfung / Timing assessment: " + encoded(collision))
            intervals = statistics.get("reception_intervals")
            if intervals:
                output.append("# MQTT-Empfangsabstände / MQTT arrival gaps: " + encoded(intervals))
            else:
                output.append("# Intervall noch unbekannt / Interval not established.")
            for candidate in statistics.get("possible_dual_decodes", []):
                output.append("# Mögliche Doppeldekodierung / Possible dual decode: " + encoded(candidate))
            if len(rules) > 1:
                output.append("# Mehrdeutige Regeln / Ambiguous rules.")
            if not rules:
                output.append("# Nicht freigegeben / Not enabled.")
                if type(selector.get("id")) not in (int, str):
                    output.append("# Keine eindeutige ID / No unambiguous ID.")
                candidate = {**selector, "mode": "ignore"}
                output.extend("# " + line for line in yaml.safe_dump([candidate], sort_keys=False).splitlines())
        return "\n".join(output) + "\n"

    def flush_due(self):
        with self.lock:
            for path in (self.inventory_path, self.template_path):
                if path not in self.pending or self.clock() < self.due[path]:
                    continue
                try:
                    if path == self.inventory_path:
                        rows = list(self._reported_rows())
                        text = json.dumps({"version": 1, "devices": rows}, indent=2, allow_nan=False) + "\n"
                    else:
                        text = self._render_template()
                    if not path.exists() or path.read_text(encoding="utf-8") != text:
                        atomic_write(path, text)
                except (OSError, UnicodeError):
                    logging.exception("Speichern fehlgeschlagen / failed to save %s", path)
                    self.due[path] = self.clock() + self.interval
                    continue
                self.due[path] = self.clock() + self.interval
                self.pending.remove(path)
