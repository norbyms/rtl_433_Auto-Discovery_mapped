#!/usr/bin/with-contenv bashio
set -e

# Der Container-Test übernimmt dieselben Werte aus der Umgebung.
# Plain container tests supply the same settings through the environment.
if [[ -z ${MQTT_HOST+x} ]]; then
    MQTT_HOST=$(bashio::config 'mqtt_host')
    if [[ -z $MQTT_HOST || $MQTT_HOST == "null" ]] && bashio::services.available mqtt; then
        export MQTT_HOST=$(bashio::services mqtt 'host')
        export MQTT_PORT=$(bashio::services mqtt 'port')
        export MQTT_USERNAME=$(bashio::services mqtt 'username')
        export MQTT_PASSWORD=$(bashio::services mqtt 'password')
    else
        export MQTT_HOST
        export MQTT_PORT=$(bashio::config 'mqtt_port')
        export MQTT_USERNAME=$(bashio::config 'mqtt_user')
        export MQTT_PASSWORD=$(bashio::config 'mqtt_password')
    fi
    export RTL_TOPIC=$(bashio::config 'rtl_topic')
    export DISCOVERY_PREFIX=$(bashio::config 'discovery_prefix')
    export STATE_PREFIX=$(bashio::config 'state_prefix')
    export DISCOVERY_INTERVAL=$(bashio::config 'discovery_interval')
    export DEVICE_TOPIC_SUFFIX=$(bashio::config 'device_topic_suffix')
    export LOG_LEVEL=$(bashio::config 'log_level')
    export INVENTORY_WRITE_INTERVAL=$(bashio::config 'inventory_write_interval')
    export MQTT_RETAIN=$(bashio::config 'mqtt_retain')
    export FORCE_UPDATE=$(bashio::config 'force_update')
    export DIAGNOSTIC_LOG=$(bashio::config 'diagnostic_log')
fi

exec python3 -u /app/launch.py
