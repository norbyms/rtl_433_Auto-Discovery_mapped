# Configuration reference

[Deutsch](../de/KONFIGURATION.md) · [Guide](GUIDE.md)

## App options and files

| Setting | Purpose |
| --- | --- |
| `mqtt_host`, `mqtt_port` | Broker address and port. With an empty host, the app uses an available Supervisor MQTT service. |
| `mqtt_user`, `mqtt_password` | Credentials for an explicit broker. Keep these private in the app options. |
| `rtl_topic` | Simple JSON event filter. Default: `rtl433_example/+/events`. |
| `discovery_prefix`, `state_prefix` | Separate output namespaces. Neither may match an input root. |
| `mqtt_retain` | Retain passthrough discovery. Mapped discovery is always retained; mapped readings are never retained. |
| `discovery_interval`, `force_update` | Minimum time before publishing the same discovery key again and optional forced state updates in HA. |
| `device_topic_suffix` | Upstream device topic suffix for passthrough. An empty value uses `devices[/type][/model][/subtype][/channel][/id]`. |
| `diagnostic_log`, `log_level` | Optional JSONL diagnostics and app logging level. Debug logs can contain raw telegrams. |
| `inventory_write_interval` | Minimum write interval per file. Default: 600 seconds. The app allows 600–86400. |

`devices.yaml` holds manual approvals. The app writes `seen_devices.json`
and `devices.generated.yaml`. Restart the app after editing `devices.yaml`.
Pending observations may be lost on abrupt shutdown. Inventory and
diagnostics can contain raw payloads and should be kept private.

## Devices and classes

| Key | Meaning |
| --- | --- |
| `model`, `id`, `topic` | Model as seen in the event, radio ID as a number or string, optional exact input topic. Mapping requires a concrete radio ID. Number `12` and string `"12"` differ. |
| `protocol`, `channel`, `type`, `subtype` | Optional exact event selectors to narrow a rule. |
| `mode` | `ignore` inventories only, `map` writes its own discovery and states, `passthrough` reuses upstream discovery. Devices without a matching rule only enter the inventory. |
| `device_id`, `name` | Unique stable logical ID for `map`, and optional display name. IDs use lowercase letters, digits, underscores or hyphens, starting with a letter or digit. |
| `legacy_discovery_id` | Optional existing upstream discovery device key. Take it from a verified saved payload and check it does not collide. |
| `device_class` | Name of a class defined under `device_classes`. |
| `expire_after`, `measurements.<field>.expire_after` | Positive whole seconds. Precedence: measurement, device, device class, `mqtt.default_expire_after` (default 3600). Applies to mapped sensors and binary sensors. |

Classes may list `models` for inventory references and `expire_after`
for mappings. `expected_interval` and `interval_tolerance` are seconds
for a separate timing analysis. `collision_detection: true` enables
a guard only for mapped devices in that class. It requires an
independently measured reference period and an exact receiver topic in the
rule. The mapper waits for a compatible single track; plausible collisions
latch the block until process restart. A restart needs new observations.
Without the guard, timing findings are informational.

Rules must not overlap and mapping targets must be unique. Using an
exact topic per device is particularly useful with several receivers.
Upstream passthrough identities can collide when separate receivers
produce the same upstream device ID. Choose an unambiguous source in
that case, or use distinct logical mappings.

## Shared broker, separate brokers, and standalone use

For the normal setup, omit `mqtt.yaml`. If this file is present in the
app configuration directory, it overrides the basic MQTT connection
and topic options. Diagnostics, logging, inventory interval and
passthrough suffix settings still apply.
[Shared broker example](../../examples/mqtt.yaml) · [Split broker example](../../examples/mqtt.split.yaml)

- `mqtt.source` contains host, port (default 1883), optional
  `client_id` and the `subscriptions` list. Filters use
  `<root>/<receiver>/events`; only the receiver level accepts `+`.
  Overlapping filters are rejected.
- `mqtt.destination` contains `discovery_prefix` and `state_prefix`.
  With only the prefixes configured it shares the source connection.
  A separate host and port opens a second connection. With distinct
  broker endpoints, approved scalar passthrough states are also
  published to the destination broker.
- Reference credentials with `username_env` and `password_env` in
  advanced configuration. A literal `username` is also supported.
  The app wrapper supplies its normal login as `MQTT_USERNAME` and
  `MQTT_PASSWORD`. To supply separate password pairs via environment
  variables, run standalone or in a separately configured test
  container. The Home Assistant app has no second set of credential
  fields yet. Keep literal passwords out of `mqtt.yaml` and examples.
- `tls.enabled: true` enables server certificate verification.
  Optionally set `ca_file` for a custom CA and both `cert_file` and
  `key_file` for client authentication. The running container must
  be able to access the paths, for example below `/config/certs`.
  Keep private keys and certificate material private.
- For Linux or Pi outside the Supervisor, install the pinned Python
  dependencies from the [developer guide](DEVELOPMENT.md) and run the
  core with `--mqtt-config` and `--inventory-dir`. Without
  `--mqtt-config` it uses the upstream discovery mode. The normal
  app entrypoint always enables allowlisted routing.
