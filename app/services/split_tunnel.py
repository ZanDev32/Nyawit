"""Managed split-tunnel proxy for the host (agy).

Exposes a SOCKS listener inside the panel container; Google traffic exits via
the selected pool node, everything else goes direct. State lives under
``/var/lib/marzneshin/split`` so no config is kept outside the project.
"""

import json
import logging
import os
import re
import subprocess
import time
from datetime import datetime, timezone

from app.services import exit_routing

logger = logging.getLogger(__name__)

DIR = "/var/lib/marzneshin/split"
SETTINGS = os.path.join(DIR, "settings.json")
CONFIG = os.path.join(DIR, "config.json")
LOG = os.path.join(DIR, "xray.log")
XRAY = "/usr/local/bin/xray"

DEFAULT = {
    "enabled": False,
    "port": 1081,
    "node_label": None,
    "verified_at": None,
    "exit_ip": None,
    "exit_country": None,
}

GOOGLE_DOMAINS = [
    "domain:google.com",
    "domain:googleapis.com",
    "domain:gstatic.com",
    "domain:googleusercontent.com",
    "domain:google.dev",
    "domain:youtube.com",
    "domain:ytimg.com",
    "domain:googlevideo.com",
    "domain:ggpht.com",
    "domain:gvt1.com",
    "domain:gvt2.com",
    "domain:gvt3.com",
    "domain:withgoogle.com",
]

_PROC = None


def _ensure():
    os.makedirs(DIR, exist_ok=True)


def load() -> dict:
    settings = dict(DEFAULT)
    try:
        with open(SETTINGS, encoding="utf-8") as handle:
            settings.update(json.load(handle))
    except Exception:
        pass
    return settings


def save(settings: dict) -> dict:
    _ensure()
    tmp = SETTINGS + ".tmp"
    with open(tmp, "w", encoding="utf-8") as handle:
        json.dump(settings, handle, indent=2)
    os.replace(tmp, SETTINGS)
    return settings


def _nodes():
    return exit_routing.load_nodes()


def _pick_node(label: str | None):
    pool = _nodes()
    if label:
        for node in pool:
            if node["label"] == label:
                return node
    return None


def _outbound(node: dict) -> dict | None:
    outbound = node.get("outbound")
    if not outbound:
        return None
    return dict(outbound, tag="exit")


def running() -> bool:
    return _PROC is not None and _PROC.poll() is None


def _stop() -> None:
    global _PROC
    if _PROC is not None and _PROC.poll() is None:
        try:
            _PROC.terminate()
            _PROC.wait(timeout=5)
        except Exception:
            try:
                _PROC.kill()
            except Exception:
                pass
    _PROC = None


def _start(settings: dict) -> bool:
    global _PROC
    node = _pick_node(settings.get("node_label"))
    outbound = _outbound(node) if node else None
    if outbound is None:
        logger.warning("split tunnel: no valid exit node")
        return False
    config = {
        "log": {"loglevel": "warning"},
        "inbounds": [
            {
                "tag": "socks",
                "listen": "0.0.0.0",
                "port": int(settings.get("port", 1081)),
                "protocol": "socks",
                "settings": {"udp": True},
                "sniffing": {"enabled": True, "destOverride": ["http", "tls", "quic"]},
            }
        ],
        "outbounds": [
            {"tag": "direct", "protocol": "freedom"},
            outbound,
        ],
        "routing": {
            "domainStrategy": "IPIfNonMatch",
            "rules": [
                {"type": "field", "domain": GOOGLE_DOMAINS, "outboundTag": "exit"},
                {"type": "field", "network": "tcp,udp", "outboundTag": "direct"},
            ],
        },
    }
    _ensure()
    tmp = CONFIG + ".tmp"
    with open(tmp, "w", encoding="utf-8") as handle:
        json.dump(config, handle, indent=2)
    os.replace(tmp, CONFIG)
    _stop()
    try:
        with open(LOG, "ab") as log:
            _PROC = subprocess.Popen(
                [XRAY, "run", "-config", CONFIG],
                stdout=log,
                stderr=log,
                start_new_session=True,
            )
        for _ in range(60):
            if _PROC.poll() is not None:
                logger.warning("split tunnel xray exited early")
                return False
            if _port_open(int(settings.get("port", 1081))):
                settings["started_at"] = datetime.now(timezone.utc).isoformat()
                save(settings)
                logger.info("split tunnel started on %s", settings.get("port", 1081))
                return True
            time.sleep(0.1)
    except Exception as exc:
        logger.warning("split tunnel start failed: %s", exc)
    return False


def _port_open(port: int) -> bool:
    import socket

    sock = socket.socket()
    sock.settimeout(0.3)
    try:
        sock.connect(("127.0.0.1", port))
        return True
    except Exception:
        return False
    finally:
        sock.close()


def apply(settings: dict | None = None) -> dict:
    settings = settings or load()
    save(settings)
    if settings.get("enabled"):
        if not _start(settings):
            settings["enabled"] = False
            save(settings)
    else:
        _stop()
        settings["started_at"] = None
        save(settings)
    return settings


def update(enabled: bool, port: int, node_label: str | None) -> dict:
    settings = load()
    settings.update({"enabled": enabled, "port": int(port), "node_label": node_label})
    return apply(settings)


def start() -> dict:
    settings = load()
    settings["enabled"] = True
    return apply(settings)


def stop() -> dict:
    settings = load()
    settings["enabled"] = False
    return apply(settings)


def verify() -> dict:
    settings = load()
    if not running():
        return {"ok": False, "error": "proxy is not running"}
    port = int(settings.get("port", 1081))
    url = "https://dns.google/resolve?name=o-o.myaddr.l.google.com&type=TXT"
    started = time.time()
    try:
        out = subprocess.run(
            ["curl", "-s", "-m", "10", "-x", f"socks5h://127.0.0.1:{port}", url],
            capture_output=True,
            text=True,
            timeout=20,
        )
        payload = json.loads(out.stdout)
        answers = payload.get("Answer") or []
        ip = None
        for answer in answers:
            data = answer.get("data", "").strip('"')
            match = re.search(r"(\d{1,3}(?:\.\d{1,3}){3})", data)
            if not match:
                continue
            candidate = match.group(1)
            if "edns0-client-subnet" in data:
                ip = candidate
                break
            if ip is None:
                ip = candidate
        latency = round(time.time() - started, 2)
        if not ip:
            return {"ok": False, "error": "no address in DNS answer", "latency_s": latency}
        country = None
        try:
            geo = subprocess.run(
                ["curl", "-s", "-m", "8", f"http://ip-api.com/json/{ip}"],
                capture_output=True, text=True, timeout=15,
            )
            country = json.loads(geo.stdout).get("countryCode")
        except Exception:
            pass
        settings.update(
            {
                "verified_at": datetime.now(timezone.utc).isoformat(),
                "exit_ip": ip,
                "exit_country": country,
            }
        )
        save(settings)
        return {"ok": True, "exit_ip": ip, "country": country, "latency_s": latency}
    except Exception as exc:
        return {"ok": False, "error": str(exc)[:200]}


def status() -> dict:
    settings = load()
    node = _pick_node(settings.get("node_label"))
    if node is None:
        pool = _nodes()
        node = max(pool, key=exit_routing._rank) if pool else None
    node_info = None
    if node:
        geo = node.get("geo") or {}
        pool = _nodes()
        names = exit_routing._display_names(pool)
        node_info = {
            "label": node["label"],
            "name": names.get(node["label"], node["label"]),
            "country": geo.get("country") or node.get("country") or "?",
            "city": geo.get("city"),
            "speed": node.get("speed"),
            "coverage": node.get("coverage", 0),
            "online": (node.get("coverage", 0) > 0),
        }
    return {
        "enabled": bool(settings.get("enabled")),
        "port": int(settings.get("port", 1081)),
        "running": running(),
        "node": node_info,
        "verified_at": settings.get("verified_at"),
        "exit_ip": settings.get("exit_ip"),
        "exit_country": settings.get("exit_country"),
        "started_at": settings.get("started_at"),
    }


def logs(lines: int = 100) -> list[str]:
    try:
        with open(LOG, encoding="utf-8", errors="ignore") as handle:
            return handle.read().splitlines()[-max(1, min(lines, 500)):]
    except Exception:
        return []


def boot() -> None:
    if load().get("enabled"):
        try:
            apply()
        except Exception as exc:
            logger.warning("split tunnel boot failed: %s", exc)
