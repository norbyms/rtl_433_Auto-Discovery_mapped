# Install and run RTL433 Auto Discovery Mapped

[Deutsch](../de/ANLEITUNG.md) · [Configuration reference](CONFIGURATION.md) · [Development](DEVELOPMENT.md)

The mapper reads JSON events from rtl_433 over MQTT. It inventories received
devices and only publishes explicitly approved devices to Home Assistant.
With `map`, a logical identity such as “storeroom” remains stable when a
battery replacement changes the radio ID.

## Requirements and installation

1. Use Home Assistant with Supervisor and a configured MQTT integration.
   The app supports amd64 and aarch64. rtl_433 must publish JSON events to
   the broker. The mapper needs no SDR hardware. Use a broker isolated
   from production or a separate HA test instance for your first test.
2. Open **Settings → Apps → Install app → ⋮ → Repositories** and add
   [https://github.com/norbyms/rtl_433_Auto-Discovery_mapped](https://github.com/norbyms/rtl_433_Auto-Discovery_mapped). Open **RTL433 Auto Discovery Mapped**, select **Install** and wait for Home Assistant to build the image.
3. Connect the test instance and app to the same test broker. Leave
   `mqtt_host` blank to use an available Supervisor MQTT service.
   For an external broker enter its host, port and any credentials in
   the app options. Make sure the input topic matches rtl_433 events.
   Start with `rtl433_example/+/events`.
4. On the isolated test broker only, set the discovery prefix to the
   prefix used by your test instance, usually `homeassistant`. The app
   starts with `rtl433_mapped_discovery`, which a default HA MQTT setup
   intentionally does not process. Start the app manually and check
   the log for a successful connection. The app starts with no allows.

Use the app options for basic settings. Place `devices.yaml` in the
app-specific configuration folder, mounted as `/config` in the container.
Depending on the Home Assistant version, this share is called `app_configs`
or `addon_configs`. It is separate from the local app folder with its Dockerfile.

## First test and device enrollment

1. Use an MQTT tool on the isolated broker to send a **non-retained**
   message to `rtl433_example/example/events`, for example
   `{"model":"LaCrosse-TX29IT","id":12,"temperature_C":17.4}`.
   The Home Assistant MQTT integration offers a publish-message panel.
2. Check `seen_devices.json` and `devices.generated.yaml` in the app
   directory. The first write follows initial reception. Later changes
   are normally written no sooner than 600 seconds after the last write.
   An unknown device should initially appear only in those files.
3. Copy a reviewed, commented suggestion into the manually managed
   `devices.yaml`, or use [the synthetic example](../../examples/devices.yaml).
   To populate an empty list, replace `devices: []` with `devices:`
   and add the item beneath it. Check topic, model and radio ID.
   Choose a logical `device_id` and `mode: map`. Sample device names
   and radio IDs are placeholders.
4. Restart the app to load the rules. Send the example again and look
   for a temperature entity under the “Example room” device. Send a
   second event if HA had not subscribed to states when the first
   arrived. A reading of 17.4 °C confirms the data path.
5. For a real sensor, observe fresh events on its receiver topic. If
   several similar transmitters are nearby, correlate reception with a
   deliberate temperature change of the identified sensor. Similar
   temperatures or the same radio ID alone are insufficient evidence.

**Replacing a battery or device:** identify the new radio ID using fresh
matching events, ideally with a battery flag and a matching temperature
change. Update only `id` and any other source characteristics in the rule.
Keep `device_id`, the discovery prefix and any `legacy_discovery_id`.
Restart the app and check for a fresh value on the existing HA entity.
Use `mode: passthrough` for explicitly allowed devices that should
keep upstream discovery.

## Check values and troubleshoot

| Symptom | Check next |
| --- | --- |
| App cannot connect | Inspect logs, broker address, port, credentials and CA file if applicable. |
| Inventory stays empty | Verify the event topic and JSON. Retained raw events do not count as fresh reception. |
| Inventory works but no HA entity | Check the rule, restart after edits, discovery prefix and HA MQTT broker. |
| Available entity has no value | Wait for another telegram containing that measurement. States are not retained. |
| Entity becomes `unavailable` | Check MQTT service status, measurement expiry and the optional collision guard. |
| No updates after a battery replacement | Look for the changed radio ID in the inventory and confirm which sensor it belongs to. |

**First Seen** and **Last Seen** represent local reception times. A
telegram with identical readings still updates Last Seen. Dual decoding
means one transmission may appear under several decoder models. A radio
ID collision occurs when distinct transmitters share the same identity.
Close pairs with matching data and plausible timing tracks are evidence,
not a unique physical identification. The mapper does not automatically
assign colliding transmitters.

**Inventory pruning:** Stop the app, back up `seen_devices.json`, and
remove only the selected items from its JSON `devices` list. A transmitter
may reappear when it is received again. This does not remove HA entities
or retained discovery messages. The manual `devices.yaml` is authoritative.

## Updates, migration, and rollback

- Before updating, back up the app configuration, including rules,
  MQTT options and inventory. Install or rebuild under the same app
  slug and restart. Check the installed version, inventory, test device
  and fresh states. A local rebuild may be needed when the version
  number is unchanged.
- For migration, record existing discovery topics, `unique_id`, device
  identifiers, state topics and references. Test one device with an
  isolated broker. Only use `legacy_discovery_id` for a verified
  upstream identity. Dashboards and history depend on the registered
  entity rather than its display name.
- Before a cutover, back up the previous options, startup mode and
  affected retained discovery payloads. Use one discovery producer
  for the production input at a time. Stop the previous service,
  then start the mapper with a reviewed allowlist. Check identities and
  fresh readings before enabling autostart.
- To roll back, stop the mapper and disable its autostart. Restore the
  affected discovery payloads from backup, then restart the previous
  service with its saved configuration. Only clear new retained
  messages whose exact topics have been identified. Do not bulk-delete
  broker state. Rolling back software cannot restore a radio ID that
  no longer transmits.
