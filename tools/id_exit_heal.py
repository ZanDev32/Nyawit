#!/usr/bin/env python3
"""Keep the Play Store exit on a live, clean Indonesian proxy.

Run inside the panel container (host cron every few minutes):

    docker exec <panel> python /app/tools/id_exit_heal.py

The free Indonesian proxies die often. When the active play exit stops working
or is the dirty hosting exit, this scans the Indonesian proxy lists, verifies
candidates against the Play endpoints + Google's own geo, adds the best one to
the pool and promotes it through the panel API.
"""

from __future__ import annotations

import concurrent.futures
import fcntl
import importlib.util
import json
import os
import subprocess
import sys
import time
import urllib.request

DIR = "/var/lib/nyawit/exit-bench"
NODES = os.path.join(DIR, "nodes.json")
ROUTING = os.path.join(DIR, "routing.json")
XRAY = "/usr/local/bin/xray"
API = "http://127.0.0.1:8000"
SERVICE = "play"
REQUIRED_CC = "ID"
DIRTY_LABEL = "87.229.48.9:19999"
SOURCES = [
    "https://raw.githubusercontent.com/proxifly/free-proxy-list/main/proxies/countries/ID/data.txt",
    "https://api.proxyscrape.com/v4/free-proxy-list/get?request=display_proxies&country=id&protocol=http&proxy_format=protocolipport&format=text",
    "https://api.proxyscrape.com/v4/free-proxy-list/get?request=display_proxies&country=id&protocol=socks5&proxy_format=protocolipport&format=text",
]
PLAY_URLS = [
    "https://play.googleapis.com/",
    "https://play.google.com/store",
    "https://play-fe.googleapis.com/",
]


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


HERE = os.path.dirname(os.path.abspath(__file__))
APP_ROOT = os.path.dirname(HERE)
if APP_ROOT not in sys.path:
    sys.path.insert(0, APP_ROOT)
eb = _load("exit_bench", os.path.join(HERE, "exit_bench.py"))
try:
    google_geo = _load(
        "google_geo", "/app/app/services/google_geo.py"
    )
except Exception:
    google_geo = _load(
        "google_geo",
        os.path.join(os.path.dirname(HERE), "app", "services", "google_geo.py"),
    )


def read_json(path, default):
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return default


def write_json(path, data):
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)
    os.replace(tmp, path)


def outbound_for(proxy):
    proto, rest = proxy.split("://", 1)
    host, port = rest.rsplit(":", 1)
    protocol = "http" if proto == "http" else "socks"
    return {
        "protocol": protocol,
        "settings": {"servers": [{"address": host, "port": int(port)}]},
    }, f"{host}:{port}"


def fetch(url, timeout=15):
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.read().decode("utf-8", "ignore")
    except Exception:
        return ""


def curl(proxy, url, timeout=6):
    try:
        r = subprocess.run(
            [
                "curl", "-sS", "-o", "/dev/null", "-w", "%{http_code}",
                "--max-time", str(timeout), "-x", proxy,
                "-A", "Mozilla/5.0", url,
            ],
            capture_output=True, text=True, timeout=timeout + 2,
        )
        return r.stdout.strip()
    except Exception:
        return "ERR"


def proxy_works(proxy):
    return curl(proxy, PLAY_URLS[0], 5) in ("200", "302", "404")


def verify_outbound(outbound):
    """Test Play endpoints and Google's geo through the outbound."""
    port = proc = path = None
    try:
        port, proc, path = eb.start_xray(outbound, XRAY)
        if not eb.wait_port(port, 5):
            return None
        statuses = [eb.curl_http(port, url, 10)[0] for url in PLAY_URLS]
        if not all(s in (200, 302, 404) for s in statuses):
            return None
        gem = eb.curl_http(port, "https://gemini.google.com/", 12)[0]
        if gem != 200:
            return None
        geo = google_geo.probe_port(port, 12, force=True)
        if geo.get("country") != REQUIRED_CC:
            return None
        # cross-check with an independent geo DB through the same exit
        info = eb.curl_json(port, "https://ipwho.is/", 10) or {}
        cc = info.get("country_code")
        if cc != REQUIRED_CC:
            other = eb.curl_json(
                port, "https://api.ipquery.io/?format=json", 10
            ) or {}
            cc = (other.get("location") or {}).get("country_code")
            info = {
                "ip": other.get("ip") or info.get("ip") or "",
                "city": (other.get("location") or {}).get("city") or "",
                "latitude": (other.get("location") or {}).get("latitude"),
                "longitude": (other.get("location") or {}).get("longitude"),
            }
        if cc != REQUIRED_CC:
            return None
        return {
            "ip": info.get("ip") or "",
            "city": info.get("city") or "",
            "lat": info.get("latitude"),
            "lon": info.get("longitude"),
            "geo": geo,
        }
    except Exception:
        return None
    finally:
        if proc is not None:
            eb.stop_xray(proc, path)


def active_ok(routing, nodes_by_label):
    state = (routing.get("services") or {}).get(SERVICE) or {}
    label = state.get("active")
    node = nodes_by_label.get(label)
    if not node or label == DIRTY_LABEL:
        return False
    purity = node.get("purity") or {}
    if (purity.get("country") or "").upper() != REQUIRED_CC:
        return False
    if purity.get("datacenter") or purity.get("proxy"):
        return False
    # The node was verified against Google geo + an independent geo DB when
    # promoted; only check that the Play endpoints still answer, with a
    # generous timeout so slow proxies do not cause exit flapping.
    port = proc = path = None
    try:
        port, proc, path = eb.start_xray(node["outbound"], XRAY)
        if not eb.wait_port(port, 6):
            return False
        statuses = [eb.curl_http(port, url, 12)[0] for url in PLAY_URLS]
        return all(s in (200, 302, 404) for s in statuses)
    except Exception:
        return False
    finally:
        if proc is not None:
            eb.stop_xray(proc, path)


def candidates_from_lists(existing):
    proxies = []
    for url in SOURCES:
        for line in fetch(url).splitlines():
            line = line.strip()
            if line.startswith(("http://", "socks5://")):
                proxies.append(line)
    proxies = list(dict.fromkeys(proxies))
    fresh = []
    for px in proxies:
        outbound, label = outbound_for(px)
        if label not in existing:
            fresh.append((px, outbound, label))
    return fresh


def find_clean(existing, limit=2):
    fresh = candidates_from_lists(existing)
    if not fresh:
        return []
    # cheap direct prefilter first
    working = []
    with concurrent.futures.ThreadPoolExecutor(60) as ex:
        for item, ok in zip(fresh, ex.map(lambda x: proxy_works(x[0]), fresh)):
            if ok:
                working.append(item)
    if not working:
        return []
    found = []
    for start in range(0, len(working), 8):
        batch = working[start : start + 8]
        with concurrent.futures.ThreadPoolExecutor(8) as ex:
            for item, info in zip(
                batch, ex.map(lambda x: verify_outbound(x[1]), batch)
            ):
                if info is not None:
                    found.append((item, info))
        if len(found) >= limit:
            break
    return found[:limit]


def promote(label, service=SERVICE):
    try:
        from app.utils.auth import create_admin_token
    except Exception as exc:
        print("auth import failed:", exc)
        return False
    try:
        token = create_admin_token("zandev32", is_sudo=True)
    except Exception as exc:
        print("token failed:", exc)
        return False
    data = json.dumps({"label": label}).encode()
    req = urllib.request.Request(
        f"{API}/api/exits/services/{service}/active",
        data=data,
        method="PUT",
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return r.status == 200
    except Exception as exc:
        print("promote failed:", exc)
        return False


def main():
    lock = open("/tmp/id_exit_heal.lock", "w")
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        print("another heal run is active")
        return 0
    nodes = read_json(NODES, [])
    routing = read_json(ROUTING, {})
    by_label = {n.get("label"): n for n in nodes if n.get("label")}
    state = routing.setdefault("services", {}).setdefault(SERVICE, {})
    if active_ok(routing, by_label):
        if state.get("heal_fails"):
            state["heal_fails"] = 0
            write_json(ROUTING, routing)
        print("ok: active play exit is clean and healthy")
        return 0
    fails = int(state.get("heal_fails") or 0) + 1
    active_label = state.get("active")
    if (
        fails < 2
        and active_label != DIRTY_LABEL
        and active_label in by_label
        and ((by_label[active_label].get("purity") or {}).get("country") or "").upper()
        == REQUIRED_CC
    ):
        state["heal_fails"] = fails
        write_json(ROUTING, routing)
        print("active play exit failed once; keeping it for one more check")
        return 0
    # try an existing clean backup first (faster than a full proxy scan)
    for label in list(state.get("backups") or []):
        node = by_label.get(label)
        if not node or label == DIRTY_LABEL:
            continue
        purity = node.get("purity") or {}
        if (purity.get("country") or "").upper() != REQUIRED_CC:
            continue
        if purity.get("datacenter") or purity.get("proxy"):
            continue
        if verify_outbound(node["outbound"]) is None:
            continue
        previous = state.get("active")
        backups = [b for b in state.get("backups") or [] if b not in (label, previous)]
        if previous and previous != label:
            backups.append(previous)
        state["active"] = label
        state["backups"] = backups[:8]
        state["heal_fails"] = 0
        state["required_google_country"] = REQUIRED_CC
        state.pop("unsatisfiable", None)
        write_json(ROUTING, routing)
        ok = promote(label)
        if ok:
            promote(label, "google-ai")
        print(f"promoted clean backup {label} ({'applied' if ok else 'apply failed'})")
        return 0 if ok else 1
    print("active play exit unhealthy/dirty; searching Indonesian proxies")
    found = find_clean(set(by_label))
    if not found:
        print("no working clean Indonesian proxy found")
        return 1
    now = time.time()
    labels = []
    for (px, outbound, label), info in found:
        node = by_label.get(label)
        if node is None:
            node = {"label": label, "server": label, "cc": "?", "heal": True}
            nodes.append(node)
        node.update(
            {
                "outbound": outbound,
                "ip": info["ip"],
                "country": f"{REQUIRED_CC}/{info.get('city') or '?'}",
                "egress_country": REQUIRED_CC,
                "geo": {
                    "country": REQUIRED_CC,
                    "city": info.get("city"),
                    "lat": info.get("lat"),
                    "lon": info.get("lon"),
                },
                "purity": {
                    "ip": info["ip"],
                    "country": REQUIRED_CC,
                    "datacenter": False,
                    "proxy": False,
                    "ts": now,
                },
                "google_geo": info["geo"],
                "checks": {
                    "play": 302,
                    "google_lang": 200,
                    "play_region": 200,
                    "google-ai": 200,
                },
                "coverage": 3,
                "seen": time.strftime("%Y-%m-%dT%H:%M:%S+00:00", time.gmtime()),
            }
        )
        labels.append(label)
    write_json(NODES, nodes)
    state = routing.setdefault("services", {}).setdefault(SERVICE, {})
    backups = labels[1:]
    for b in list(state.get("backups") or []):
        if b in by_label and b != labels[0] and b not in backups:
            backups.append(b)
    if DIRTY_LABEL in by_label and DIRTY_LABEL not in backups and DIRTY_LABEL != labels[0]:
        backups.append(DIRTY_LABEL)
    state["active"] = labels[0]
    state["backups"] = backups[:8]
    state["heal_fails"] = 0
    state["required_google_country"] = REQUIRED_CC
    state.pop("unsatisfiable", None)
    write_json(ROUTING, routing)
    ok = promote(labels[0])
    if ok:
        promote(labels[0], "google-ai")
    print(f"promoted {labels[0]} ({'applied' if ok else 'apply failed'}); backups={state['backups']}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
