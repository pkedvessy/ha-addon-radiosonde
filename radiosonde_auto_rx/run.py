#!/usr/bin/env python3
"""Home Assistant add-on launcher for radiosonde_auto_rx.

Builds /data/station.cfg from the add-on options on top of a user-editable
base file (/config/station.cfg), then replaces itself with auto_rx.
"""
import json
import os
import shutil
import sys
import urllib.request
from configparser import RawConfigParser

OPTIONS_FILE = "/data/options.json"
EXAMPLE_CFG = "/opt/auto_rx/station.cfg.example"
BASE_CFG = "/config/station.cfg"  # visible as addon_configs/<slug>/station.cfg
RUNTIME_CFG = "/data/station.cfg"
LOG_DIR = "/config/log/"
AUTO_RX_DIR = "/opt/auto_rx"


def log(msg):
    print(f"[ha-addon] {msg}", flush=True)


def die(msg):
    log(f"ERROR: {msg}")
    sys.exit(1)


def supervisor_get(path):
    """GET a Supervisor API endpoint, return its 'data' or None."""
    token = os.environ.get("SUPERVISOR_TOKEN")
    if not token:
        return None
    req = urllib.request.Request(
        f"http://supervisor{path}",
        headers={"Authorization": f"Bearer {token}"},
    )
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            body = json.load(resp)
    except Exception as exc:  # noqa: BLE001 - any failure just means "not available"
        log(f"Supervisor API {path} not available: {exc}")
        return None
    # /services/* wraps the payload in {"result": "ok", "data": {...}};
    # /core/api/* returns the Home Assistant response directly.
    return body.get("data", body) if isinstance(body, dict) else None


def ensure_section(cfg, section):
    if not cfg.has_section(section):
        cfg.add_section(section)


def set_opt(cfg, section, key, value):
    ensure_section(cfg, section)
    if isinstance(value, bool):
        value = "True" if value else "False"
    cfg.set(section, key, str(value))


def main():
    with open(OPTIONS_FILE, encoding="utf-8") as fh:
        opts = json.load(fh)

    os.makedirs(LOG_DIR, exist_ok=True)

    if not os.path.exists(BASE_CFG):
        shutil.copyfile(EXAMPLE_CFG, BASE_CFG)
        log(f"Created {BASE_CFG} from the upstream example.")

    if opts.get("manual_config"):
        log("Manual mode: using station.cfg as-is, add-on options are ignored.")
        runtime_cfg = BASE_CFG
    else:
        runtime_cfg = RUNTIME_CFG
        cfg = RawConfigParser()
        cfg.read(BASE_CFG)
        apply_options(cfg, opts)
        with open(RUNTIME_CFG, "w", encoding="utf-8") as fh:
            cfg.write(fh)

    args = ["python3", f"{AUTO_RX_DIR}/auto_rx.py", "-c", runtime_cfg, "-l", LOG_DIR]
    if opts.get("debug_logging"):
        args.append("-v")

    log("Starting auto_rx ...")
    os.chdir(AUTO_RX_DIR)  # auto_rx calls its decoders with relative paths
    os.execvp(args[0], args)


def apply_options(cfg, opts):
    # --- Station identity -------------------------------------------------
    callsign = opts["callsign"].strip()
    if not callsign or callsign.upper() == "CHANGEME":
        die("Set a unique 'callsign' in the add-on configuration first.")
    set_opt(cfg, "habitat", "uploader_callsign", callsign)
    set_opt(cfg, "habitat", "uploader_antenna", opts["antenna"])
    set_opt(cfg, "habitat", "upload_listener_position", opts["upload_listener_position"])
    set_opt(cfg, "sondehub", "sondehub_enabled", opts["sondehub_enabled"])

    # --- Location: fall back to the Home Assistant home location ---------
    lat, lon, alt = opts["latitude"], opts["longitude"], opts["altitude"]
    if lat == 0 and lon == 0:
        ha = supervisor_get("/core/api/config") or {}
        if "latitude" in ha and "longitude" in ha:
            lat, lon = ha["latitude"], ha["longitude"]
            if alt == 0:
                alt = ha.get("elevation", 0)
            log("Using the Home Assistant home location as station position.")
        else:
            log("WARNING: station position is 0,0 - set latitude/longitude.")
    set_opt(cfg, "location", "station_lat", lat)
    set_opt(cfg, "location", "station_lon", lon)
    set_opt(cfg, "location", "station_alt", alt)

    # --- SDR (single RTL-SDR; use manual_config for more) ----------------
    if opts["min_freq"] >= opts["max_freq"]:
        die("min_freq must be lower than max_freq.")
    set_opt(cfg, "sdr", "sdr_type", "RTLSDR")
    set_opt(cfg, "sdr", "sdr_quantity", 1)
    set_opt(cfg, "sdr_1", "device_idx", opts["sdr_device_idx"])
    set_opt(cfg, "sdr_1", "gain", opts["sdr_gain"])
    set_opt(cfg, "sdr_1", "ppm", opts["sdr_ppm"])
    set_opt(cfg, "sdr_1", "bias", opts["sdr_bias"])
    set_opt(cfg, "search_params", "min_freq", opts["min_freq"])
    set_opt(cfg, "search_params", "max_freq", opts["max_freq"])
    set_opt(cfg, "search_params", "rx_timeout", opts.get("rx_timeout", 180))
    for key in ("only_scan", "never_scan", "always_scan"):
        freqs = [float(f) for f in opts.get(key) or []]
        set_opt(cfg, "search_params", key, json.dumps(freqs))
    if opts.get("only_scan"):
        log(f"only_scan is set: the peak search is skipped, scanning only {opts['only_scan']} MHz.")

    # --- Web interface ----------------------------------------------------
    set_opt(cfg, "web", "web_host", "0.0.0.0")
    set_opt(cfg, "web", "web_port", 5000)
    web_password = opts.get("web_password") or ""
    if opts["web_control"] and not web_password:
        die("web_control needs a web_password.")
    set_opt(cfg, "web", "web_control", opts["web_control"])
    set_opt(cfg, "web", "web_password", web_password or "none")

    # --- Logging ----------------------------------------------------------
    set_opt(cfg, "logging", "enable_debug_logging", opts["debug_logging"])

    # --- MQTT: explicit broker, else the Mosquitto add-on -----------------
    mqtt = None
    if opts["mqtt_enabled"]:
        if opts.get("mqtt_host"):
            mqtt = {
                "host": opts["mqtt_host"],
                "port": opts.get("mqtt_port") or 1883,
                "username": opts.get("mqtt_username") or "",
                "password": opts.get("mqtt_password") or "",
                "ssl": bool(opts.get("mqtt_ssl")),
            }
        else:
            mqtt = supervisor_get("/services/mqtt")
            if mqtt:
                log(f"Using MQTT broker from Home Assistant: {mqtt['host']}:{mqtt['port']}")
            else:
                log("WARNING: no MQTT broker found (install Mosquitto or set mqtt_host). MQTT disabled.")
    if mqtt:
        set_opt(cfg, "mqtt", "mqtt_enabled", True)
        set_opt(cfg, "mqtt", "mqtt_hostname", mqtt["host"])
        set_opt(cfg, "mqtt", "mqtt_port", mqtt["port"])
        set_opt(cfg, "mqtt", "mqtt_use_ssl", bool(mqtt.get("ssl")))
        set_opt(cfg, "mqtt", "mqtt_username", mqtt.get("username") or "")
        set_opt(cfg, "mqtt", "mqtt_password", mqtt.get("password") or "")
        set_opt(cfg, "mqtt", "mqtt_topic_prefix", opts["mqtt_topic_prefix"])
    else:
        set_opt(cfg, "mqtt", "mqtt_enabled", False)


if __name__ == "__main__":
    main()
