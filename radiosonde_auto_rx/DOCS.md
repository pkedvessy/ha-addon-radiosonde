# Radiosonde auto_rx

Runs [radiosonde_auto_rx](https://github.com/projecthorus/radiosonde_auto_rx) by Project Horus.
It scans for weather balloon radiosondes with an RTL-SDR, decodes them, uploads the telemetry to
[SondeHub](https://tracker.sondehub.org/) and publishes it to MQTT so Home Assistant can use it.

## What you need

- An RTL-SDR dongle plugged into the Home Assistant host. A TCXO model such as the RTL-SDR Blog V3/V4 works best.
- A 400–406 MHz antenna. A simple 1/4-wave ground plane works well when it's mounted high with a clear view of the sky.
- Each dongle can only be used by one program. If you also run rtl_433, give each program its own dongle.

You don't need to blacklist the DVB-T kernel driver. The add-on's librtlsdr detaches it the first time
the dongle is used and never hands the dongle back to it.

## Setup

1. Set **Callsign** to something unique. The add-on won't start while it's `CHANGEME`.
2. Check the search range. The defaults, 400.05–406 MHz, suit Europe.
3. Start the add-on and click **Open Web UI**. To keep it one click away, turn on **Show in sidebar**
   on the add-on's Info tab and it appears as **Radiosonde** in the Home Assistant sidebar.

Everything else is optional. To see the optional settings, turn on **Show unused optional configuration options**
at the bottom of the Configuration tab. If latitude and longitude are empty, the add-on uses
`station.cfg`, or your Home Assistant home location if the file still says 0,0.

## Settings with several values

Every setting that takes a list in `station.cfg` can be set as a list in the UI:

| UI option | What it is |
| --- | --- |
| `sdrs` | One entry per RTL-SDR (`device_idx`, `gain`, `ppm`, `bias`). With several dongles, give each a unique serial with `rtl_eeprom -s 00000002` and use the serials, not `0`. |
| `only_scan`, `never_scan`, `always_scan` | Frequency lists in MHz: type a value such as `402.5` and press Enter to add it, then the next one. Use a dot, not a comma. **always_scan** is checked first on every run, **never_scan** is ignored (spurs, interference), **only_scan** disables the band search entirely. |
| `always_decode` | Permanent decoders: `frequency` + sonde `type`. Each entry occupies one SDR, so you need more SDRs than entries, or a network SDR. |
| `exclude_types` | Sonde types to skip during detection. |
| `email_to` | E-mail recipients (with the `email` group enabled). |
| `apprise_urls` | Apprise service URLs, e.g. `tgram://bot_token/chat_id` (with the `apprise` group enabled). |

Network SDRs: set `sdr_type` to `SpyServer` or `KA9Q`, plus `sdr_hostname` (and `sdr_port` for SpyServer)
and `sdr_quantity` for the number of parallel tasks. The `sdrs` list is ignored then.

`sdrs` and `always_decode` show as a list of entries in the UI. In YAML mode (⋮ → Edit in YAML) they look like this:

```yaml
- device_idx: "00000002"
  gain: 38.6
- device_idx: "00000003"
  bias: true
```

## Configuration files and logs

On first start the add-on copies the upstream example to `station.cfg` in its config folder
(`/addon_configs/<repo>_radiosonde_auto_rx/` through the File editor, Samba or SSH).

- **Normal mode:** at every start the UI options are applied on top of that file.
  - Options with a default (callsign, frequency range, SDR list, on/off switches) always overwrite the file.
  - Optional options overwrite the file only when filled in. Left empty, the file's value is used.
  - Anything the UI doesn't cover (APRS, rotator, filtering, advanced timings) can be edited in the file.
- **Manual mode** (`manual_config: true`): the file is used exactly as written and all UI options are ignored.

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

## Web interface and network

The auto_rx web interface is available in two ways:

- **Inside Home Assistant (Ingress):** use **Open Web UI**, or the sidebar entry if **Show in sidebar** is on.
  This works remotely too (Nabu Casa, your own reverse proxy) and uses your Home Assistant login.
- **Directly on port 5000:** `http://<home-assistant-ip>:5000/`, e.g. for other devices on your LAN.
  This port has no login, so don't forward it to the internet. If you turn on `web_control`, that password is sent in clear text.

The add-on uses host networking. Without it, auto_rx's UDP broadcasts (OziPlotter and ChaseMapper payload summaries on port 55673)
wouldn't reach the LAN.

## Troubleshooting

### The RTL-SDR disappears until the host is powered off

If `lsusb` no longer lists the dongle and only a full power-off brings it back (a reboot doesn't cut USB
power on a Raspberry Pi), the dongle has locked up. Check the host's kernel log
(**Settings → System → Logs → Kernel**) for `error -71` or `hub_ext_port_status failed`.

- Versions before 1.9.1.7 handed the dongle back to the DVB-T TV driver after every scan, which made
  lock-ups much more likely. Update first.
- To keep the TV driver away from the dongle completely, even during boot, add
  `modprobe.blacklist=dvb_usb_rtl28xxu` to the end of the single line in `cmdline.txt` on the boot partition
  (on Home Assistant OS for Raspberry Pi, the `hassos-boot` partition), then power-cycle.
- A bias-tee powered LNA adds to the dongle's current draw. If problems remain, use a powered USB hub, or
  power the LNA separately and turn the bias tee off.
- Keep the dongle away from other USB devices and the Pi with a short extension cable; RTL-SDR dongles run hot.
