# RTL433 Auto Discovery Mapped

[Deutsch](README.de.md) · [Installation](docs/en/GUIDE.md) · [Configuration](docs/en/CONFIGURATION.md)

**A fridge sensor should stay the same in Home Assistant after a battery change. And a passing car’s tyre pressure sensor should stay out of the dashboard.**

You replace the battery in a fridge sensor. rtl_433 is receiving readings again, but Home Assistant shows a new sensor. Your dashboard still points to the old one, so its value no longer updates. Some transmitters pick a new radio ID when they power up. That can cause discovery to see a different device even though the same sensor is still in the fridge.

In a busy area, there is another problem. The antenna also picks up nearby signals, from neighbours’ sensors and sometimes from vehicles. If rtl_433 decodes a signal and discovery supports its readings, it can create Home Assistant entities. Your list grows even though you haven’t installed another sensor.

![Standard auto discovery can create Home Assistant entities for your own sensors and supported devices in the surrounding area.](diagrams/01-standard-en.drawio.svg)

## What the mapper changes

**RTL433 Auto Discovery Mapped** extends **rtl_433 MQTT Auto Discovery** for Home Assistant. Your receiver keeps sending the same radio data. The mapper builds an inventory so you can see which model and radio ID were heard and when they last sent a reading. Your rules decide which devices are discovered in Home Assistant.

This project is derived from [pbkhrv's rtl_433 MQTT Auto Discovery add-on](https://github.com/pbkhrv/rtl_433-hass-addons/tree/main/rtl_433_mqtt_autodiscovery) and includes modified discovery code from [rtl_433](https://github.com/merbanan/rtl_433). See [upstream and licensing](docs/UPSTREAM.md) for the source versions and license details.

![The mapper gives the fridge a stable identity, keeps the weather station as it was, and inventories an unfamiliar sensor without creating an entity.](diagrams/02-mapper-en.drawio.svg)

| Rule | When to use it | What appears in Home Assistant |
| --- | --- | --- |
| **Map** (`map`) | A sensor measures a fixed location but its radio ID can change. | A stable device such as **Fridge**, with fresh readings. |
| **Pass through** (`passthrough`) | Your weather station is already set up and should keep its identity. | The original discovery for this explicitly approved device. |
| **Ignore** (`ignore`) | You receive a device whose readings you don’t need. | No new entity from the mapper. You can still see the device in the inventory. |

Devices without a matching rule also stay in the inventory. You don’t have to maintain a list of every transmitter in the neighbourhood. Existing discovery entries are not automatically removed during migration.

## An example: same fridge, new radio ID

The inventory shows a `LaCrosse-TX29IT` sensor with radio ID **12**. You know that it sits in the fridge. Give it the logical ID `fridge` so its readings have a stable home. The existing weather station can pass through:

```yaml
devices:
  # Keep a stable fridge identity when the sensor's radio ID changes.
  - model: LaCrosse-TX29IT
    id: 12
    mode: map
    device_id: fridge
    name: Fridge

  # Leave the existing weather station as it is in Home Assistant.
  - model: Bresser-6in1
    id: 12345
    mode: passthrough
```

These are example IDs. Use the actual readings in your own inventory. If the fridge sensor comes back with ID **13** after a battery change, confirm that it’s the same sensor. Change just `id: 12` to `id: 13` in the first rule and restart the mapper. Keep `device_id: fridge`. The dashboard can keep using the same Home Assistant entity and pick up fresh readings there.

You can also preserve an existing entity when moving from the original auto discovery. This requires a verified discovery identity from the old installation. See the [migration guide](docs/en/GUIDE.md#updates-migration-and-rollback).

## Try it

[Add the repository to Home Assistant](https://my.home-assistant.io/redirect/supervisor_add_addon_repository/?repository_url=https%3A%2F%2Fgithub.com%2Fnorbyms%2Frtl_433_Auto-Discovery_mapped)

[**Install and enroll your first sensor**](docs/en/GUIDE.md) · [Configuration examples](examples/) · [Developer notes](docs/en/DEVELOPMENT.md)

The mapper uses rtl_433, an MQTT broker, and Home Assistant’s MQTT integration. The add-on needs no second receiver. Start with an isolated test broker. A physical battery change has already been tested: the radio ID changed and the existing dashboard entity continued to receive fresh readings.

See [upstream and licensing](docs/UPSTREAM.md). Both diagrams are [editable in Diagrams.net](diagrams/README.md).
