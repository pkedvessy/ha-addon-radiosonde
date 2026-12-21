# Radiosonde auto_rx

Runs [radiosonde_auto_rx](https://github.com/projecthorus/radiosonde_auto_rx) by Project Horus.
It scans for weather balloon radiosondes with an RTL-SDR, decodes them, uploads the telemetry to
[SondeHub](https://tracker.sondehub.org/) and publishes it to MQTT so Home Assistant can use it.

## What you need

- An RTL-SDR dongle plugged into the Home Assistant host. A TCXO model such as the RTL-SDR Blog V3/V4 works best.
- A 400–406 MHz antenna. A simple 1/4-wave ground plane works well when it's mounted high with a clear view of the sky.
- Each dongle can only be used by one program. If you also run rtl_433, give each program its own dongle.

You don't need to blacklist the DVB-T kernel driver. The bundled librtlsdr detaches it automatically.

## Setup

1. Set **Callsign** to something unique. The add-on won't start while it's `CHANGEME`.
2. Leave **Latitude/Longitude** at `0` to use your Home Assistant home location, or enter the antenna's position.
3. Check the search range. The defaults, 400.05–406 MHz, suit Europe.
4. Optionally tune scanning with the frequency lists (values in MHz, for example `402.5`):
   - **always_scan**: frequencies checked first on every scan run, such as your nearest launch site's usual frequency.
   - **never_scan**: frequencies to ignore, for known local spurs or interference.
   - **only_scan**: if set, auto_rx scans only these frequencies and skips the peak search entirely.
5. Start the add-on and click **Open Web UI**.

## Configuration files and logs

On first start the add-on copies the upstream example to `station.cfg` in its config folder
(`/addon_configs/<repo>_radiosonde_auto_rx/` through the File editor, Samba or SSH).

- **Normal mode:** the options from the add-on UI are applied on top of that file at every start.
  Settings that are in the UI (including the scan lists, even when empty) always overwrite the
  matching keys in the file. You can edit the file for anything the UI doesn't cover, such as APRS, email or rotator settings.
- **Manual mode** (`manual_config: true`): the file is used exactly as written. Use this for
  several SDRs, SpyServer or KA9Q backends.

Per-sonde logs are written to `log/` in the same folder.

## Using the data in Home Assistant

With **Publish to MQTT** on and the Mosquitto add-on installed, each telemetry frame is published as
JSON to `sonde/<serial>`. For example, to track the most recent sonde on a map:

```yaml
mqtt:
  device_tracker:
    - name: Radiosonde
      unique_id: radiosonde_latest
      json_attributes_topic: sonde/+   # position comes from the attributes
      json_attributes_template: >
        {{ {"latitude": value_json.lat, "longitude": value_json.lon,
            "gps_accuracy": 10, "serial": value_json.serial,
            "altitude": value_json.alt, "type": value_json.type} | tojson }}
```

Or you can build an automation with an MQTT trigger on `sonde/#` that notifies you when a sonde comes down near you.

## Network

The add-on uses host networking. Without it, auto_rx's UDP broadcasts (OziPlotter and ChaseMapper payload summaries on port 55673)
wouldn't reach the LAN. The web interface listens on port 5000.
