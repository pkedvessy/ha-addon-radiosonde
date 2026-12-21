#!/usr/bin/env python3
"""Home Assistant add-on launcher for radiosonde_auto_rx.

Builds /data/station.cfg from the add-on options on top of a user-editable
base file (/config/station.cfg), then replaces itself with auto_rx.
"""
import json
import os
import shutil
import subprocess
import sys
import urllib.request
from configparser import RawConfigParser

OPTIONS_FILE = "/data/options.json"
EXAMPLE_CFG = "/opt/auto_rx/station.cfg.example"
BASE_CFG = "/config/station.cfg"  # visible as addon_configs/<slug>/station.cfg
RUNTIME_CFG = "/data/station.cfg"
NGINX_TEMPLATE = "/etc/nginx/ingress.conf.template"
NGINX_CONF = "/etc/nginx/ingress.conf"
LOG_DIR = "/config/log/"
AUTO_RX_DIR = "/opt/auto_rx"


def log(msg):
    print(f"[ha-addon] {msg}", flush=True)


def die(msg):
    log(f"ERROR: {msg}")
    sys.exit(1)


def supervisor_get(path, quiet=False):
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
        if not quiet:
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

    start_ingress()

    log("Starting auto_rx ...")
    os.chdir(AUTO_RX_DIR)  # auto_rx calls its decoders with relative paths
    os.execvp(args[0], args)


def start_ingress():
    """Start nginx on the Ingress port Supervisor assigned to this add-on."""
    info = supervisor_get("/addons/self/info") or supervisor_get("/apps/self/info") or {}
    # INGRESS_PORT is only a fallback for testing outside Home Assistant (CI).
    port = info.get("ingress_port") or os.environ.get("INGRESS_PORT")
    if not port:
        log("WARNING: no Ingress port from Supervisor; the sidebar/Ingress UI is unavailable. Port 5000 still works.")
        return
    with open(NGINX_TEMPLATE, encoding="utf-8") as fh:
        conf = fh.read().replace("__INGRESS_PORT__", str(port))
    with open(NGINX_CONF, "w", encoding="utf-8") as fh:
        fh.write(conf)
    check = subprocess.run(["nginx", "-t", "-c", NGINX_CONF], capture_output=True, text=True)
    if check.returncode != 0:
        log(f"WARNING: nginx config invalid, Ingress UI unavailable: {check.stderr.strip()}")
        return
    # Run nginx in the foreground as a child process. Daemonized nginx would keep
    # captured pipes open and block us; as a child it survives the exec into
    # auto_rx and tini reaps it.
    subprocess.Popen(["nginx", "-c", NGINX_CONF, "-g", "daemon off;"], stdin=subprocess.DEVNULL)
    log(f"Ingress UI available (nginx on port {port}).")


def present(value):
    """True when an optional option was actually filled in."""
    if value is None:
        return False
    if isinstance(value, (str, list, dict)) and len(value) == 0:
        return False
    return True


def set_if(cfg, section, key, value):
    """Set an optional option only when the user filled it in."""
    if present(value):
        set_opt(cfg, section, key, value)


def get_cfg(cfg, section, key, default=None):
    if cfg.has_option(section, key):
        return cfg.get(section, key)
    return default


def apply_options(cfg, opts):
    apply_station(cfg, opts)
    apply_sdrs(cfg, opts)
    apply_scanning(cfg, opts)
    apply_mqtt(cfg, opts)
    apply_notifications(cfg, opts, "email")
    apply_notifications(cfg, opts, "apprise")
    apply_web(cfg, opts)


# --- Station identity and location ----------------------------------------
def apply_station(cfg, opts):
    callsign = opts["callsign"].strip()
    if not callsign or callsign.upper() == "CHANGEME":
        die("Set a unique 'callsign' in the add-on configuration first.")
    set_opt(cfg, "habitat", "uploader_callsign", callsign)
    set_if(cfg, "habitat", "uploader_antenna", opts.get("antenna"))
    set_if(cfg, "habitat", "upload_listener_position", opts.get("upload_listener_position"))
    set_opt(cfg, "sondehub", "sondehub_enabled", opts["sondehub_enabled"])

    lat, lon, alt = opts.get("latitude"), opts.get("longitude"), opts.get("altitude")
    if lat is None or lon is None:
        # Not set in the UI: use station.cfg, unless that is still 0,0.
        file_lat = float(get_cfg(cfg, "location", "station_lat", 0) or 0)
        file_lon = float(get_cfg(cfg, "location", "station_lon", 0) or 0)
        if file_lat != 0 or file_lon != 0:
            lat, lon = file_lat, file_lon
        else:
            ha = supervisor_get("/core/api/config") or {}
            if "latitude" in ha and "longitude" in ha:
                lat, lon = ha["latitude"], ha["longitude"]
                if alt is None:
                    alt = ha.get("elevation")
                log("Using the Home Assistant home location as station position.")
            else:
                die("No station position: set latitude and longitude.")
    set_opt(cfg, "location", "station_lat", lat)
    set_opt(cfg, "location", "station_lon", lon)
    set_if(cfg, "location", "station_alt", alt)


# --- SDRs -----------------------------------------------------------------
def apply_sdrs(cfg, opts):
    sdr_type = opts["sdr_type"]
    set_opt(cfg, "sdr", "sdr_type", sdr_type)

    if sdr_type == "RTLSDR":
        sdrs = opts.get("sdrs") or []
        if not sdrs:
            die("Add at least one SDR under 'sdrs'.")
        ids = [str(s["device_idx"]).strip() for s in sdrs]
        if len(set(ids)) != len(ids):
            die(f"Each SDR needs a unique device_idx, got {ids}.")
        if len(sdrs) > 1 and any(i in ("0", "00000000", "00000001") for i in ids):
            die(
                "With more than one RTL-SDR, give each dongle a unique serial number "
                "(rtl_eeprom -s 00000002) and use the serials as device_idx, not 0."
            )

        # Rewrite the [sdr_N] sections, falling back to the old values per field.
        old = {}
        for section in [s for s in cfg.sections() if s.startswith("sdr_")]:
            old[section] = dict(cfg.items(section))
            cfg.remove_section(section)
        for n, sdr in enumerate(sdrs, start=1):
            section = f"sdr_{n}"
            prev = old.get(section, {})
            set_opt(cfg, section, "device_idx", ids[n - 1])
            for key, default in (("gain", -1), ("ppm", 0), ("bias", False)):
                value = sdr.get(key)
                set_opt(cfg, section, key, value if value is not None else prev.get(key, default))
        set_opt(cfg, "sdr", "sdr_quantity", len(sdrs))
        log(f"Using {len(sdrs)} RTL-SDR(s): {', '.join(ids)}")
    else:
        host = opts.get("sdr_hostname") or get_cfg(cfg, "sdr", "sdr_hostname")
        if not host or host == "localhost":
            die(f"sdr_type {sdr_type} needs 'sdr_hostname' (the {sdr_type} server).")
        set_opt(cfg, "sdr", "sdr_hostname", host)
        set_if(cfg, "sdr", "sdr_port", opts.get("sdr_port"))
        set_if(cfg, "sdr", "sdr_quantity", opts.get("sdr_quantity"))
        log(f"Using {sdr_type} at {host}; the 'sdrs' list is ignored for network SDRs.")


# --- Scanning -------------------------------------------------------------
def apply_scanning(cfg, opts):
    if opts["min_freq"] >= opts["max_freq"]:
        die("min_freq must be lower than max_freq.")
    set_opt(cfg, "search_params", "min_freq", opts["min_freq"])
    set_opt(cfg, "search_params", "max_freq", opts["max_freq"])
    set_if(cfg, "search_params", "rx_timeout", opts.get("rx_timeout"))

    for key in ("only_scan", "never_scan", "always_scan"):
        if present(opts.get(key)):
            set_opt(cfg, "search_params", key, json.dumps([float(f) for f in opts[key]]))
    if present(opts.get("only_scan")):
        log(f"only_scan is set: the peak search is skipped, scanning only {opts['only_scan']} MHz.")

    always_decode = opts.get("always_decode") or []
    if always_decode:
        entries = [[float(d["frequency"]), d["type"]] for d in always_decode]
        set_opt(cfg, "search_params", "always_decode", json.dumps(entries))
        if opts["sdr_type"] == "RTLSDR" and len(entries) >= len(opts.get("sdrs") or []):
            log(
                "WARNING: always_decode keeps one SDR busy per entry. "
                "Add more SDRs than always_decode entries, or nothing is left for scanning."
            )

    if present(opts.get("exclude_types")):
        set_opt(cfg, "advanced", "exclude_types", json.dumps(opts["exclude_types"]))


# --- MQTT: explicit broker, else the Mosquitto add-on ---------------------
def apply_mqtt(cfg, opts):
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
            mqtt = supervisor_get("/services/mqtt", quiet=True)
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
        set_if(cfg, "mqtt", "mqtt_topic_prefix", opts.get("mqtt_topic_prefix"))
    else:
        set_opt(cfg, "mqtt", "mqtt_enabled", False)


# --- E-mail and Apprise notifications -------------------------------------
NOTIFY_KEYS = (
    "launch_notifications",
    "landing_notifications",
    "encrypted_sonde_notifications",
    "error_notifications",
    "landing_range_threshold",
    "landing_altitude_threshold",
)
EMAIL_KEYS = ("smtp_server", "smtp_port", "smtp_authentication", "smtp_login", "smtp_password", "from")


def apply_notifications(cfg, opts, kind):
    group = opts.get(kind) or {}
    enabled = bool(group.get("enabled"))
    set_opt(cfg, kind, f"{kind}_enabled", enabled)
    if not enabled:
        return

    keys = NOTIFY_KEYS + (EMAIL_KEYS if kind == "email" else ())
    for key in keys:
        set_if(cfg, kind, key, group.get(key))

    if kind == "email":
        if present(opts.get("email_to")):
            set_opt(cfg, "email", "to", ";".join(opts["email_to"]))
        to = get_cfg(cfg, "email", "to", "")
        if not to or to == "someone@example.com":
            die("E-mail notifications are on: add at least one address to 'email_to'.")
    else:
        if present(opts.get("apprise_urls")):
            set_opt(cfg, "apprise", "apprise_urls", json.dumps(opts["apprise_urls"]))
        urls = get_cfg(cfg, "apprise", "apprise_urls", "[]")
        if urls.strip() in ("", "[]"):
            die("Apprise notifications are on: add at least one URL to 'apprise_urls'.")


# --- Web interface and logging --------------------------------------------
def apply_web(cfg, opts):
    set_opt(cfg, "web", "web_host", "0.0.0.0")
    set_opt(cfg, "web", "web_port", 5000)
    web_password = opts.get("web_password") or ""
    if opts["web_control"] and not web_password:
        die("web_control needs a web_password.")
    set_opt(cfg, "web", "web_control", opts["web_control"])
    set_opt(cfg, "web", "web_password", web_password or "none")
    set_opt(cfg, "logging", "enable_debug_logging", opts["debug_logging"])


if __name__ == "__main__":
    main()
