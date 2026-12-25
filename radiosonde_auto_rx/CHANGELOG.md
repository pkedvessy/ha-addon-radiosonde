# Changelog

## 1.9.1.7

- Fix: the RTL-SDR could lock up and drop off the USB bus until the host was fully powered off.
  Home Assistant OS loads the DVB-T TV driver for RTL-SDR dongles, and librtlsdr handed the dongle back to it
  after every scan and decode. The TV driver then re-initialised the dongle each time, bias tee included.
  librtlsdr is now built so the TV driver is detached once and never re-attached.

## 1.9.1.6

- Fix: map tiles showed "Access blocked" (HTTP 403) in the Home Assistant web UI. Home Assistant sends
  pages with no referrer, and OpenStreetMap rejects tile requests without one. The page now sends only your
  Home Assistant address as referrer, never the private Ingress link.

## 1.9.1.5

- Fix: in 1.9.1.4 the add-on hung while starting nginx for Ingress, so auto_rx and its web interface never started.

## 1.9.1.4

- The web interface opens inside Home Assistant (Ingress), including remote access, and can be added to the
  sidebar with **Show in sidebar**. Direct access on port 5000 still works.

## 1.9.1.3

- Fix: `only_scan`, `never_scan` and `always_scan` showed a single number box in the UI, because the
  Home Assistant frontend can't show lists of numbers. They are now lists of values you add one by one, checked to be
  valid frequencies (e.g. `402.5`).

## 1.9.1.2

- Optional settings are now really optional in the UI. Left empty, they keep the value from station.cfg.
- Every multi-value setting from station.cfg is available in the UI:
  - multiple RTL-SDRs (`sdrs`)
  - `always_decode`
  - `exclude_types`
  - e-mail recipients (`email_to`)
  - `apprise_urls`
- Network SDR support: SpyServer and KA9Q (`sdr_type`, `sdr_hostname`, `sdr_port`, `sdr_quantity`)
- New `email` and `apprise` notification groups
- Breaking: the single-SDR options (`sdr_device_idx`, `sdr_gain`, `sdr_ppm`, `sdr_bias`) are replaced by the `sdrs` list.
  Re-enter gain/ppm/bias there if you changed them.

## 1.9.1.1

- New options: `only_scan`, `never_scan` and `always_scan` frequency lists, and `rx_timeout`

## 1.9.1

- First release, based on upstream radiosonde_auto_rx v1.9.1
- Configuration through the add-on UI, with the Home Assistant home location as the default station position
- Connects to the Mosquitto add-on automatically through native MQTT output (new in auto_rx 1.9.1)
- Manual mode for running with a hand-edited station.cfg
