# Radiosonde Home Assistant Add-ons

[![Open your Home Assistant instance and show the add add-on repository dialog with this repository URL pre-filled.](https://my.home-assistant.io/badges/supervisor_add_addon_repository.svg)](https://my.home-assistant.io/redirect/supervisor_add_addon_repository/?repository_url=https%3A%2F%2Fgithub.com%2Fpkedvessy%2Fha-addon-radiosonde)

## Add-ons

### [Radiosonde auto_rx](./radiosonde_auto_rx)

Runs [radiosonde_auto_rx](https://github.com/projecthorus/radiosonde_auto_rx) by Project Horus on Home Assistant OS:
it scans for weather balloon radiosondes with an RTL-SDR, uploads to [SondeHub](https://tracker.sondehub.org/)
and publishes telemetry to MQTT.

## Installation

1. **Settings → Add-ons → Add-on store → ⋮ → Repositories**, and add
   `https://github.com/pkedvessy/ha-addon-radiosonde`
2. Install **Radiosonde auto_rx**, set your callsign and start it.

## Credits

radiosonde_auto_rx is developed by Mark Jessop (VK5QI) and the Project Horus contributors and is licensed under GPL-3.0.
This repository only packages the official container image for Home Assistant.
