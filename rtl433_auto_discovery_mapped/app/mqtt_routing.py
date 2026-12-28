"""MQTT-Verbindungen und Freigaben / MQTT connections and allowlist."""
from dataclasses import dataclass
import logging
import os
from pathlib import Path
import re
import ssl
import threading

import paho.mqtt.client as mqtt
import yaml

from device_inventory import IDENTITY_FIELDS, encoded, identity, matches
from period_tracks import reference_settings


def valid_level(value):
    return isinstance(value, str) and bool(value) and not any(c in value for c in "/+#\x00")


def valid_subscription(value):
    # Die Originallogik verwendet die ersten zwei Ebenen als Empfangsquelle.
    # Upstream derives the receiver namespace from the first two levels.
    if not isinstance(value, str):
        return False
    parts = value.split("/")
    return (len(parts) == 3 and valid_level(parts[0])
            and (parts[1] == "+" or valid_level(parts[1])) and parts[2] == "events")


def secret(options, name):
    variable = options.get(name + "_env")
    if variable is None:
        return None
    if not isinstance(variable, str) or not variable or not os.environ.get(variable):
        raise ValueError(f"Fehlende Umgebungsvariable / missing environment setting: {name}_env")
    return os.environ[variable]


@dataclass
class Connection:
    host: str
    port: int
    client_id: str
    username: str | None
    password: str | None
    tls: ssl.SSLContext | None

    @classmethod
    def from_options(cls, options):
        allowed = {"host", "port", "client_id", "username", "username_env", "password_env", "tls"}
        if not isinstance(options, dict) or set(options) - allowed:
            raise ValueError("Ungültige Broker-Option / invalid broker option")
        host, port = options.get("host"), options.get("port", 1883)
        client_id = options.get("client_id", "")
        if not isinstance(host, str) or not host.strip() or type(port) is not int or not 1 <= port <= 65535:
            raise ValueError("Ungültige Broker-Adresse / invalid broker address")
        if not isinstance(client_id, str) or "\x00" in client_id:
            raise ValueError("Ungültige Client-ID / invalid client ID")
        username = options.get("username")
        if "username_env" in options:
            if username is not None:
                raise ValueError("Nur eine Benutzerquelle angeben / configure one username source")
            username = secret(options, "username")
        password = secret(options, "password")
        if (username is not None and (not isinstance(username, str) or not username)
                or password is not None and not username):
            raise ValueError("Ungültiger MQTT-Benutzer / invalid MQTT username")
        tls = options.get("tls", {})
        if not isinstance(tls, dict) or set(tls) - {"enabled", "ca_file", "cert_file", "key_file"}:
            raise ValueError("Ungültige TLS-Option / invalid TLS option")
        enabled = tls.get("enabled", False)
        files = set(tls) - {"enabled"}
        if type(enabled) is not bool or (files and not enabled):
            raise ValueError("TLS-Dateien erfordern TLS / TLS files require TLS")
        if any(not isinstance(tls[name], str) or not tls[name] for name in files):
            raise ValueError("Ungültiger TLS-Dateipfad / invalid TLS file path")
        if bool(tls.get("cert_file")) != bool(tls.get("key_file")):
            raise ValueError("Client-Zertifikat und Schlüssel erforderlich / client certificate and key required")
        context = ssl.create_default_context(cafile=tls.get("ca_file")) if enabled else None
        if context and tls.get("cert_file"):
            context.load_cert_chain(tls["cert_file"], tls["key_file"])
        return cls(host, port, client_id, username, password, context)

    def make_client(self):
        kwargs = {"client_id": self.client_id}
        if hasattr(mqtt, "CallbackAPIVersion"):
            kwargs["callback_api_version"] = mqtt.CallbackAPIVersion.VERSION1
        client = mqtt.Client(**kwargs)
        if self.username is not None:
            client.username_pw_set(self.username, self.password)
        if self.tls:
            client.tls_set_context(self.tls)
        client.reconnect_delay_set(min_delay=1, max_delay=30)
        return client

    def start(self, client):
        client.connect_async(self.host, self.port, 60)
        client.loop_start()


LOGICAL_ID = re.compile(r"[a-z0-9][a-z0-9_-]*")
DISCOVERY_ID = re.compile(r"[a-zA-Z0-9][a-zA-Z0-9_-]*")


def discovery_id(rule):
    """Alte HA-ID explizit behalten / Explicitly preserve an existing HA identity."""
    return rule.get("legacy_discovery_id", "rtl433-mapped-" + rule["device_id"])


def validate_expiry(value):
    if type(value) is not int or value < 1:
        raise ValueError("expire_after benötigt positive Sekunden / expire_after requires positive seconds")
    return value


def validate_rules(rules, classes):
    selectors = ("topic", *IDENTITY_FIELDS)
    targets = set()
    discovery_targets = set()
    for index, rule in enumerate(rules):
        if not valid_level(rule.get("model")) or not rule["model"].strip():
            raise ValueError("Ungültiges Regelmodell / invalid rule model")
        if "topic" in rule and (not valid_subscription(rule["topic"]) or "+" in rule["topic"]):
            raise ValueError("Geräteregel braucht konkretes Event-Topic / device rule requires concrete event topic")
        if "id" in rule and (type(rule["id"]) not in (int, str) or rule["id"] == ""):
            raise ValueError("Ungültige Regel-ID / invalid rule ID")
        if rule["mode"] == "map":
            target = rule.get("device_id")
            if not isinstance(target, str) or not LOGICAL_ID.fullmatch(target) or target in targets:
                raise ValueError("Ungültiges oder doppeltes Mapping-Ziel / invalid or duplicate mapping target")
            targets.add(target)
            identifier = discovery_id(rule)
            if (not isinstance(identifier, str) or not DISCOVERY_ID.fullmatch(identifier)
                    or identifier in discovery_targets):
                raise ValueError("Ungültige oder doppelte Discovery-ID / invalid or duplicate discovery ID")
            discovery_targets.add(identifier)
            if "id" not in rule:
                raise ValueError("Mapping benötigt eine konkrete Funk-ID / mapping requires an exact radio ID")
            if "name" in rule and (not isinstance(rule["name"], str) or not rule["name"].strip()):
                raise ValueError("Ungültiger Anzeigename / invalid device name")
            device_class = rule.get("device_class")
            if device_class is not None and (not isinstance(device_class, str) or device_class not in classes):
                raise ValueError("Unbekannte Geräteklasse / unknown device class")
            if "expire_after" in rule:
                validate_expiry(rule["expire_after"])
            overrides = rule.get("measurements", {})
            if not isinstance(overrides, dict) or any(
                not valid_level(key) or not isinstance(settings, dict) or set(settings) != {"expire_after"}
                for key, settings in overrides.items()
            ):
                raise ValueError("Ungültige Messwert-Einstellungen / invalid measurement settings")
            for settings in overrides.values():
                validate_expiry(settings["expire_after"])
        for previous in rules[:index]:
            if all(key not in rule or key not in previous or encoded(rule[key]) == encoded(previous[key])
                   for key in selectors):
                raise ValueError("Überlappende Geräteregeln / overlapping device rules")


class Router:
    """Optionale MQTT-Betriebsart / Optional MQTT operating mode."""

    def __init__(self, path, inventory):
        try:
            config = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
        except yaml.YAMLError as error:
            raise ValueError("Ungültiges MQTT-YAML / invalid MQTT YAML") from error
        if not isinstance(config, dict) or set(config) != {"mqtt"}:
            raise ValueError("MQTT-Konfiguration benötigt mqtt / MQTT configuration requires mqtt")
        settings = config["mqtt"]
        if not isinstance(settings, dict) or set(settings) - {"source", "destination", "relay_states", "default_expire_after"}:
            raise ValueError("Ungültige Routing-Optionen / invalid routing options")
        source, destination = settings.get("source"), settings.get("destination", {})
        if not isinstance(source, dict) or not isinstance(destination, dict):
            raise ValueError("Ungültige MQTT-Quelle oder Ziel / invalid MQTT source or destination")
        source, destination = source.copy(), destination.copy()
        subscriptions = source.pop("subscriptions", ["rtl_433/+/events"])
        if (not isinstance(subscriptions, list) or not subscriptions
                or not all(valid_subscription(pattern) for pattern in subscriptions)
                or len(subscriptions) != len(set(subscriptions))):
            raise ValueError("Event-Filter erwartet: <root>/<receiver oder +>/events / invalid event filters")
        for index, pattern in enumerate(subscriptions):
            root, receiver, _ = pattern.split("/")
            for previous in subscriptions[:index]:
                older_root, older_receiver, _ = previous.split("/")
                if root == older_root and "+" in (receiver, older_receiver):
                    raise ValueError("Überlappende Eingangsfilter / overlapping source filters")
        self.discovery_prefix = destination.pop("discovery_prefix", "homeassistant")
        self.state_prefix = destination.pop("state_prefix", "rtl433_mapped")
        outputs = (self.discovery_prefix, self.state_prefix)
        roots = {pattern.split("/")[0] for pattern in subscriptions}
        if (not all(valid_level(prefix) for prefix in outputs)
                or len(set(outputs)) != len(outputs) or roots.intersection(outputs)):
            raise ValueError("Kollidierende Topic-Bereiche / overlapping topic namespaces")

        self.source = Connection.from_options(source)
        shared = destination.pop("shared", not destination)
        if type(shared) is not bool or (shared and destination):
            raise ValueError("Ungültige gemeinsame Verbindung / invalid shared connection")
        self.destination = self.source if shared else Connection.from_options(destination)
        if not shared and self.source.client_id and self.source.client_id == self.destination.client_id:
            raise ValueError("MQTT-Client-IDs müssen verschieden sein / MQTT client IDs must differ")
        different_endpoints = ((self.source.host.casefold(), self.source.port)
                               != (self.destination.host.casefold(), self.destination.port))
        self.relay_states = settings.get("relay_states", different_endpoints)
        if type(self.relay_states) is not bool or (different_endpoints and not self.relay_states):
            raise ValueError("Getrennte Broker brauchen State-Relay / split brokers require state relay")

        self.subscriptions = subscriptions
        self.default_expiry = validate_expiry(settings.get("default_expire_after", 3600))
        self.classes = inventory.rules.get("device_classes", {})
        if not isinstance(self.classes, dict) or any(
            not isinstance(key, str) or not isinstance(value, dict) for key, value in self.classes.items()
        ):
            raise ValueError("Ungültige Geräteklassen / invalid device classes")
        for options in self.classes.values():
            if "collision_detection" in options and type(options["collision_detection"]) is not bool:
                raise ValueError("collision_detection benötigt true oder false / collision_detection requires a boolean")
            if "expire_after" in options:
                validate_expiry(options["expire_after"])
        self.inventory = inventory
        self.rules = inventory.rules.get("devices", [])
        validate_rules(self.rules, self.classes)
        self.has_mapping = any(rule["mode"] == "map" for rule in self.rules)
        self.availability_topic = f"{self.state_prefix}/status"
        self.guards = {}
        for rule in self.rules:
            if rule["mode"] != "map":
                continue
            settings = self.classes.get(rule.get("device_class"), {})
            if settings.get("collision_detection") is True:
                period = settings.get("expected_interval")
                tolerance = settings.get("interval_tolerance")
                reference_settings(period, tolerance)
                if "topic" not in rule:
                    raise ValueError("Kollisionsschutz benötigt ein konkretes Topic / guard requires a concrete topic")
                self.guards[rule["device_id"]] = (period, tolerance)
        self._guard_status = dict.fromkeys(self.guards, False)
        self._quarantined = set()
        self._source_online = False
        self._status_lock = threading.Lock()
        self.source_client = self.source.make_client()
        self.destination_client = self.source_client if shared else self.destination.make_client()

    def rule_for(self, topic, data):
        if not isinstance(data, dict) or type(data.get("id")) not in (int, str) or data["id"] == "":
            return None
        if not isinstance(data.get("model"), str):
            return None
        selector = identity(topic, data)
        for name in IDENTITY_FIELDS:
            if name in selector:
                value = selector[name]
                if type(value) not in (int, str) or any(character in str(value) for character in "+#\x00"):
                    return None
        for rule in self.rules:
            if matches(rule, selector):
                return rule
        return None

    def expire_after(self, rule, measurement):
        measurement_options = rule.get("measurements", {}).get(measurement, {})
        class_options = self.classes.get(rule.get("device_class"), {})
        return measurement_options.get("expire_after", rule.get(
            "expire_after", class_options.get("expire_after", self.default_expiry)
        ))

    def _publish_availability(self, source_online=None):
        if not self.has_mapping:
            return
        with self._status_lock:
            if source_online is not None:
                self._source_online = source_online
            if self.destination_client.is_connected():
                status = "online" if self._source_online else "offline"
                self.destination_client.publish(self.availability_topic, status, qos=1, retain=True)

    def guard_topic(self, logical_id):
        return f"{self.state_prefix}/{logical_id}/guard"

    def _set_guard(self, logical_id, allowed, *, force=False):
        with self._status_lock:
            previous = self._guard_status[logical_id]
            self._guard_status[logical_id] = allowed
            if (force or previous != allowed) and self.destination_client.is_connected():
                self.destination_client.publish(
                    self.guard_topic(logical_id), "online" if allowed else "offline", qos=1, retain=True,
                )

    def _reset_guards(self):
        for logical_id in self.guards:
            self._set_guard(logical_id, False, force=True)

    def allow_mapping(self, rule, topic, payload):
        logical_id = rule["device_id"]
        if logical_id not in self.guards:
            return True
        period, tolerance = self.guards[logical_id]
        assessment = self.inventory.assess_collision(topic, payload, period, tolerance)
        if assessment["result"] == "multiple_tracks_plausible" and logical_id not in self._quarantined:
            logging.warning(
                "Kollisionsverdacht, Mapping gesperrt / possible collision, mapping blocked: %s", logical_id
            )
            self._quarantined.add(logical_id)
        allowed = assessment["result"] == "one_track_compatible" and logical_id not in self._quarantined
        self._set_guard(logical_id, allowed)
        return allowed

    def start(self, on_message, clear_discovery):
        def source_connect(client, userdata, flags, rc):
            logging.info("MQTT source: %s", mqtt.connack_string(rc))
            if rc == 0:
                if client is self.destination_client:
                    clear_discovery()
                self.inventory.reset_observation_window()
                self._reset_guards()
                for pattern in self.subscriptions:
                    client.subscribe(pattern)
                self._publish_availability(source_online=True)

        def source_disconnect(client, userdata, rc):
            self._publish_availability(source_online=False)

        def destination_connect(client, userdata, flags, rc):
            logging.info("MQTT destination: %s", mqtt.connack_string(rc))
            if rc == 0:
                clear_discovery()
                self._reset_guards()
                self._publish_availability()

        if self.has_mapping:
            self.destination_client.will_set(self.availability_topic, "offline", qos=1, retain=True)
        self.source_client.on_disconnect = source_disconnect
        self.source_client.on_connect = source_connect
        self.source_client.on_message = on_message
        if self.source_client is not self.destination_client:
            self.destination_client.on_connect = destination_connect
            self.destination.start(self.destination_client)
        self.source.start(self.source_client)
