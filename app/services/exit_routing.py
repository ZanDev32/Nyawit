"""Autonomous per-service AI exit routing.

Rules implemented here:

* every AI service must stay reachable — there is no "minimum active" concept;
* each service keeps up to ``backups_per_service`` (default 8) verified backup
  exits;
* a full scrape + benchmark runs every ``interval_hours`` (default 3);
* active exits are probed every ``health_minutes`` (default 5); a failing
  service is switched to its best backup immediately and a new
  scrape/benchmark starts in the background;
* bot-protected services (ChatGPT, Claude, Copilot) are verified through
  Byparr, and a challenged exit is replaced by the first backup that passes;
* the active exit for a service is the node covering the most services.

Routing is pushed to NyawitNode over gRPC (``RestartBackend``), so no host mount
is required. The patched Xray config is kept in ``routing.json`` (hash) and is
re-applied whenever it drifts.
"""

import asyncio
import hashlib
import json
import logging
import os
import random
import re
import signal
import socket
import subprocess
import sys
import time
import urllib.request
from datetime import datetime, timezone

import yaml

from app import nyawitnode
from app.services import exit_bench as bench

logger = logging.getLogger(__name__)

DIR = bench.DIR
NODES = os.path.join(DIR, "nodes.json")
ROUTING = os.path.join(DIR, "routing.json")
MATRIX = os.path.join(DIR, "matrix.json")
HEALTH_REPORT = os.path.join(DIR, "health.json")
BENCH_SET = os.path.join(DIR, "bench-set.json")
TESTED = os.path.join(DIR, "tested.json")
CUSTOM_SERVICES = os.path.join(DIR, "services.json")
SAVED_ALL = os.path.join(DIR, "saved-all.json")
HEALTH_SET = os.path.join(DIR, "health-set.json")
VPS_GEO = os.path.join(DIR, "vps.json")
TOOL = bench.TOOL
XRAY = bench.XRAY

CONFIG_FORMAT_JSON = 1
CONFIG_FORMAT_YAML = 2
PROBE_PORT = 20000
BOT_SERVICES = {"chatgpt", "claude", "copilot"}
# backups probed on a health failure before giving up on a bot service
BOT_FAILOVER_PROBES = 4
# local socks listener the hysteria2 backend dials through for exit routing
HY2_SOCKS_TAG = "hy2-socks"
HY2_SOCKS_PORT = 1082
HY2_OUTBOUND = "exit"
# Hysteria's ACL only sees the address the client dialed, so IP-dialed
# requests are sniffed back into domains on the web ports the ACL can match
HY2_SNIFF = {
    "enable": True,
    "timeout": "2s",
    "tcpPorts": "80,443",
    "udpPorts": "443",
}
BOT_PROBE_TIMEOUT = 200
PROBE_CONFIG = os.path.join(DIR, "probe-xray.json")
_PROBE_PROC = None
MAX_POOL = 64
MAX_CANDIDATES = 24

# Services where a 403 means the service is unusable: only 200 counts.
STRICT_200 = {"chatgpt", "claude", "grok", "google-ai"}

# Google Labs services (Stitch) are refused for IPs outside these countries and
# for data-centre / proxy addresses. Mirrors the Search Labs country list.
LABS_COUNTRIES = {
    "US", "CA", "JP", "KR", "SG", "IN", "BR", "MX", "AR", "CL", "CO", "PE",
    "ZA", "AU", "NZ", "PH", "TH", "VN", "ID", "MY", "TW",
}
GATED_SERVICES = {"google-ai"}
PURITY_URL = "https://api.ipquery.io/{ip}?format=json"
PURITY_TTL = 7 * 86400

# Services that need an overseas exit by default; the rest use the machine exit.
OVERSEAS = {"chatgpt", "claude", "grok", "copilot", "play"}


def default_mode(service_id: str) -> str:
    return "oversee" if service_id in OVERSEAS else "current"


def _ok(service: str, status) -> bool:
    """Reachability per service; bot-protected sites count any non-5xx."""
    if status is None:
        return False
    if service in STRICT_200:
        return status == 200
    return 200 <= status < 500

def _service_ok(node: dict, service: str) -> bool:
    """Reachability used for routing decisions.

    ``curl`` cannot solve Cloudflare's JS challenge, so for a bot-protected
    service a 403 from the bench means "challenged", not "blocked". The Byparr
    verdict in ``node["bot"]`` wins whenever it exists.
    """
    verdict = (node.get("bot") or {}).get(service)
    if verdict is not None:
        return verdict == 200
    status = (node.get("checks") or {}).get(service)
    if status is None and service == "google-ai":
        # pre-rename bench reports keyed this verdict under "gemini"
        status = (node.get("checks") or {}).get("gemini")
    if service in BOT_SERVICES and status == 403:
        return True
    return _ok(service, status)


SERVICES = [
    {
        "id": "chatgpt",
        "name": "ChatGPT",
        "domains": [
            "chatgpt.com",
            "openai.com",
            "oaistatic.com",
            "oaiusercontent.com",
            "chatgpt.livekit.cloud",
            "platform.openai.com",
            "sora.com",
        ],
    },
    {
        "id": "claude",
        "name": "Claude",
        "domains": [
            "claude.ai",
            "claude.com",
            "anthropic.com",
            "claudeusercontent.com",
        ],
    },
    {
        "id": "google-ai",
        "name": "Google AI",
        "url": "https://gemini.google.com/",
        "domains": [
            "gemini.google.com",
            "aistudio.google.com",
            "generativelanguage.googleapis.com",
            "cloudcode-pa.googleapis.com",
            "daily-cloudcode-pa.googleapis.com",
            "cloudaicompanion.googleapis.com",
            "antigravity.google",
            "makersuite.google.com",
            "stitch.withgoogle.com",
            "stitch.google.com",
            # Gemini web session companions: the page loads the One Google
            # Bar, account and API endpoints from these hosts. Without them
            # the session is split between the google-ai exit and the HK VPS
            # (direct rules), and Google answers with the "unusual traffic"
            # page showing the VPS IP. Static asset hosts (gstatic, lh3,
            # googletagmanager) stay direct so the page does not crawl through
            # the slower AI exit.
            "www.google.com",
            "accounts.google.com",
            "ogs.google.com",
            "myaccount.google.com",
            "support.google.com",
            "one.google.com",
            "workspace.google.com",
            "docs.google.com",
            "drive.google.com",
            "clients6.google.com",
            "notebooklm.google.com",
            "enterprise.gemini.google.com",
            "healthapp.google.com",
            "www.google.ca",
            "content.googleapis.com",
            "ai.google.dev",
            "gemini.app.google",
        ],
    },
    {
        "id": "grok",
        "name": "Grok",
        "domains": ["grok.com", "x.ai", "grokusercontent.com"],
    },
    {
        "id": "perplexity",
        "name": "Perplexity",
        "domains": ["perplexity.ai"],
    },
    {
        "id": "copilot",
        "name": "Copilot",
        "domains": [
            "copilot.microsoft.com",
            "githubcopilot.com",
            "api.githubcopilot.com",
        ],
    },
    {
        "id": "deepseek",
        "name": "DeepSeek",
        "domains": ["deepseek.com"],
    },
    {
        "id": "mistral",
        "name": "Mistral",
        "domains": ["mistral.ai"],
    },
    {
        "id": "meta",
        "name": "Meta AI",
        "domains": ["meta.ai"],
    },
    {
        "id": "poe",
        "name": "Poe",
        "domains": ["poe.com"],
    },
    {
        "id": "play",
        "name": "Google Play",
        "url": "https://play.google.com/store",
        # Google Play decides the storefront from Google's own geo of the
        # egress IP, not ipinfo. Only exits whose Google view matches are
        # eligible; with none, play stays direct instead of landing on a
        # country where Play does not operate (e.g. the SG exit Google reads
        # as IR).
        "required_google_country": "ID",
        "domains": [
            "play.google.com",
            "play.googleapis.com",
            "playstore.googleapis.com",
            "playstore-pa.googleapis.com",
            "playstoregatewayadapter-pa.googleapis.com",
            "prod-lt-playstoregatewayadapter-pa.googleapis.com",
            "play-fe.googleapis.com",
            "voledevice-pa.googleapis.com",
            "finance-pa.googleapis.com",
            "android.clients.google.com",
            "android.googleapis.com",
            "android.apis.google.com",
            "android-safebrowsing.google.com",
            "ogads-pa.googleapis.com",
            "googleplay.com",
            "gvt1.com",
            "gvt2.com",
            "gvt3.com",
            "play-lh.googleusercontent.com",
            "play-apps-features.googleusercontent.com",
            # payment/checkout and Play proactive endpoints: under google.com
            # / googleapis.com they would otherwise hit the generic direct
            # rules (HK VPS), breaking the Indonesia egress during purchases.
            "proactivebackend-pa.googleapis.com",
            "pay.google.com",
            "pay.googleapis.com",
            "payments.google.com",
            "payments.googleapis.com",
            "wallet.google.com",
            "checkout.google.com",
        ],
    },
]


def load_services() -> list[dict]:
    """Built-in AI services plus user-added ones."""
    custom = _read(CUSTOM_SERVICES, [])
    return SERVICES + [
        svc for svc in custom if svc.get("id") and svc.get("name")
    ]


def get_mode(routing: dict, service_id: str) -> str:
    state = routing.get("services", {}).get(service_id) or {}
    return state.get("mode") or default_mode(service_id)


def set_mode(service_id: str, mode: str) -> dict | None:
    if mode not in ("oversee", "current"):
        return None
    if service_id not in {svc["id"] for svc in load_services()}:
        return None
    routing = load_routing()
    state = routing.setdefault("services", {}).setdefault(service_id, {})
    state["mode"] = mode
    routing["updated"] = now_iso()
    _write(ROUTING, routing)
    return routing


def _slug(name: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
    return slug or f"service-{int(time.time())}"


def add_service(
    name: str, url: str, domains: list[str], icon: str = ""
) -> dict | None:
    name = (name or "").strip()
    if not name:
        return None
    services = _read(CUSTOM_SERVICES, [])
    existing = {svc["id"] for svc in load_services()}
    sid = _slug(name)
    base, counter = sid, 2
    while sid in existing:
        sid = f"{base}-{counter}"
        counter += 1
    url = (url or "").strip()
    domains = [d.strip().lower() for d in domains if d.strip()]
    if not domains and url:
        host = re.sub(r"^https?://", "", url).split("/")[0]
        domains = [host.removeprefix("www.")]
    icon = (icon or "").strip()
    if icon and not icon.startswith(("http://", "https://", "data:image/")):
        icon = ""
    service = {
        "id": sid,
        "name": name,
        "domains": domains,
        "icon": icon,
        "url": url or (f"https://{domains[0]}/" if domains else ""),
    }
    services.append(service)
    _write(CUSTOM_SERVICES, services)
    targets = _read(bench.TARGETS, [])
    if url and not any(t.get("name") == sid for t in targets):
        targets.append({"name": sid, "url": url, "required": False})
        _write(bench.TARGETS, targets)
    return service


_LOCK = asyncio.Lock()
_MUTATING = False


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _read(path, default):
    return bench.read_json(path, default)


def _write(path, data):
    bench.write_json(path, data)


def load_nodes() -> list[dict]:
    return _read(NODES, [])


def load_routing() -> dict:
    routing = _read(
        ROUTING,
        {
            "updated": None,
            "last_full": None,
            "services": {},
            "config_hash": None,
        },
    )
    # The Gemini service was folded into "google-ai"; carry its active/backup
    # exits over so a pinned AI exit does not silently hop on the rename.
    services = routing.setdefault("services", {})
    legacy = services.get("gemini")
    if legacy is not None and "google-ai" not in services:
        services["google-ai"] = legacy
        del services["gemini"]
        _write(ROUTING, routing)
    return routing


def node_server(node: dict) -> str:
    try:
        server = node["outbound"]["settings"]["servers"][0]
        return f"{server['address']}:{server['port']}"
    except Exception:
        return node.get("label", "")


def node_tag(label: str) -> str:
    return "exit-" + hashlib.sha1(label.encode()).hexdigest()[:8]


def _tag_for(node: dict) -> str:
    return node_tag(node["label"])


def _seed_pool() -> list[dict]:
    """Seed the pool from the legacy exits.json on first run."""
    pool = load_nodes()
    if pool:
        return pool
    exits = _read(bench.EXITS, [])
    for entry in exits:
        label = entry.get("label")
        if not label or not entry.get("outbound"):
            continue
        pool.append(
            {
                "label": label,
                "server": node_server(entry),
                "cc": entry.get("cc") or "?",
                "outbound": entry["outbound"],
                "checks": {},
                "coverage": 0,
            }
        )
    _write(NODES, pool)
    return pool


def ensure_targets() -> None:
    targets = _read(bench.TARGETS, [])
    known = {t.get("name") for t in targets}
    changed = False
    for svc in load_services():
        url = svc.get("url")
        if url and svc["id"] not in known:
            targets.append({"name": svc["id"], "url": url, "required": False})
            known.add(svc["id"])
            changed = True
    # Google's own geo view of every exit (parsed in tools/exit_bench.py into
    # result["google_geo"]); targets make the scheduler refresh it.
    for name, url in (
        ("google_lang", "https://www.google.com/"),
        ("play_region", "https://play.google.com/store/apps"),
    ):
        if name not in known:
            targets.append({"name": name, "url": url, "required": False})
            known.add(name)
            changed = True
    if changed:
        _write(bench.TARGETS, targets)


def _targets_file() -> str:
    return bench.TARGETS if os.path.exists(bench.TARGETS) else ""


def _scrape(settings: dict) -> int:
    if not settings.get("sources"):
        return 0
    try:
        bench.save_settings(settings)
        saved = []
        seen = set()
        for item in _read(bench.EXITS, []) + load_nodes() + _read(TESTED, []):
            label = item.get("label")
            if label and label not in seen and item.get("outbound"):
                seen.add(label)
                saved.append({"label": label, "outbound": item["outbound"]})
        _write(SAVED_ALL, saved)
        result = subprocess.run(
            [
                sys.executable,
                TOOL,
                "scrape",
                "--sources",
                bench.SOURCES,
                "--output",
                bench.PROPOSED,
                "--saved",
                SAVED_ALL,
            ],
            capture_output=True,
            text=True,
            timeout=240,
        )
        if result.returncode != 0:
            logger.warning(
                "exit scrape failed: %s", (result.stderr or "")[-300:]
            )
        return 0
    except Exception as exc:
        logger.warning("exit scrape failed: %s", exc)
        return 0


def _candidates(pool: list[dict], limit: int) -> list[dict]:
    known = {n["label"] for n in pool}
    proposed = _read(bench.PROPOSED, [])
    fresh = [
        p
        for p in proposed
        if p.get("label") and p["label"] not in known and p.get("outbound")
    ]
    random.shuffle(fresh)
    return fresh[:limit]


def _run_bench(entries: list[dict], report_dir: str, timeout: int) -> dict:
    _write(BENCH_SET, entries)
    command = [
        sys.executable,
        TOOL,
        "bench",
        "--exits",
        BENCH_SET,
        "--report-dir",
        report_dir,
        "--xray",
        XRAY,
        "--timeout",
        str(timeout),
    ]
    targets = _targets_file()
    if targets:
        command += ["--targets", targets]
    started = time.time()
    bench_proc = subprocess.Popen(
        command,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        start_new_session=True,
    )
    try:
        stdout, stderr = bench_proc.communicate(timeout=1800)
    except subprocess.TimeoutExpired:
        try:
            os.killpg(bench_proc.pid, signal.SIGKILL)
        except OSError:
            bench_proc.kill()
        bench_proc.communicate()
        logger.warning("exit bench exceeded 1800s; killed its process group")
        return {"results": []}
    result = subprocess.CompletedProcess(
        command, bench_proc.returncode, stdout, stderr
    )
    report = _read(os.path.join(report_dir, "latest.json"), {"results": []})
    generated = report.get("generated")
    fresh = False
    if generated:
        try:
            fresh = (
                datetime.fromisoformat(generated).timestamp() >= started - 5
            )
        except Exception:
            fresh = False
    if not fresh:
        logger.warning(
            "exit bench produced no fresh report: %s",
            (result.stderr or "")[-300:],
        )
        return {"results": []}
    return report


def _apply_report(pool: list[dict], results: list[dict]) -> list[dict]:
    by_label = {n["label"]: n for n in pool}
    for item in results:
        label = item.get("label")
        if not label:
            continue
        node = by_label.get(label)
        if node is None:
            continue
        checks = {k: v for k, v in (item.get("checks") or {}).items()}
        node["checks"] = {**(node.get("checks") or {}), **checks}
        node["coverage"] = sum(1 for k, v in checks.items() if _ok(k, v))
        latency = item.get("latency_s")
        if isinstance(latency, (int, float)) and len(checks) >= 3:
            node["speed"] = round(float(latency), 2)
        node["country"] = item.get("country") or node.get("country")
        if item.get("ip"):
            node["egress_country"] = str(item.get("country") or "").split("/")[0]
        node["ip"] = item.get("ip") or node.get("ip")
        if item.get("google_geo"):
            node["google_geo"] = item["google_geo"]
        node["seen"] = now_iso()
    return pool


def _merge_candidates(
    pool: list[dict], candidates: list[dict], results: list[dict], limit: int
) -> list[dict]:
    """Add candidates that passed at least one service; keep the pool bounded."""
    passed = {}
    for item in results:
        checks = item.get("checks") or {}
        score = sum(1 for k, v in checks.items() if _ok(k, v))
        if score:
            passed[item.get("label")] = (score, checks)
    by_label = {n["label"] for n in pool}
    geo_by_label = {
        item.get("label"): item.get("google_geo")
        for item in results
        if item.get("label") and item.get("google_geo")
    }
    for cand in candidates:
        label = cand.get("label")
        if not label or label in by_label or label not in passed:
            continue
        score, checks = passed[label]
        node = {
            "label": label,
            "server": node_server(cand),
            "cc": cand.get("cc") or "?",
            "outbound": cand["outbound"],
            "checks": checks,
            "coverage": score,
            "seen": now_iso(),
        }
        if geo_by_label.get(label):
            node["google_geo"] = geo_by_label[label]
        pool.append(node)
    pool = [n for n in pool if n.get("coverage", 0) > 0]
    pool.sort(key=lambda n: n.get("coverage", 0), reverse=True)
    return pool[:limit]


def _rank(node: dict) -> tuple:
    """Fastest first, then the most covered services."""
    speed = node.get("speed")
    return (
        speed if isinstance(speed, (int, float)) else 999.0,
        -node.get("coverage", 0),
        node.get("label", ""),
    )


def _service_cc(node: dict) -> str:
    """Country of the *egress* IP; the server address often differs."""
    purity = node.get("purity") or {}
    if purity.get("country"):
        return purity["country"]
    return node.get("egress_country") or ""


def _required_google_country(svc: dict) -> str:
    return str(svc.get("required_google_country") or "").upper()


def _google_country(node: dict | None) -> str:
    """ISO country Google associates with the exit (google_geo probe)."""
    if not node:
        return ""
    geo = node.get("google_geo") or {}
    return str(geo.get("country") or "").upper()


def _qualifies(node: dict, required: str) -> bool:
    return bool(required) and _google_country(node) == required


def _purity_key(node: dict) -> int:
    """0 clean, 1 unknown, 2 datacentre, 3 flagged proxy."""
    purity = node.get("purity") or {}
    if not purity:
        return 1
    if purity.get("proxy"):
        return 3
    if purity.get("datacenter"):
        return 2
    return 0


def _gated_rank(node: dict, sid: str) -> tuple:
    """Google Labs services refuse unsupported countries and proxy/datacentre IPs."""
    return (
        _service_cc(node) not in LABS_COUNTRIES,
        _purity_key(node),
        _rank(node),
    )


def _gated_blocked(node: dict, sid: str) -> bool:
    return _gated_rank(node, sid)[0] or _purity_key(node) >= 2


def _google_rank(node: dict, required: str) -> tuple:
    """Prefer exits whose ordinary geo agrees with Google's and are not datacentres.

    Required-country services (Play) must not fall back to a hosting exit whose
    ipinfo/ipquery country disagrees with Google (the old SG-labelled exit is
    Google-ID but ipinfo SG / ipquery RO datacentre, which trips Play's
    purchase geo check).
    """
    return (
        _service_cc(node).upper() != required.upper(),
        _purity_key(node),
        _rank(node),
    )


def reconcile(pool: list[dict], settings: dict) -> dict:
    """Per-service active/backup assignment: fastest exit first, then coverage."""
    backups_n = max(1, int(settings.get("backups_per_service", 8)))
    routing = load_routing()
    previous = routing.get("services", {})
    services = {}
    by_label = {n["label"]: n for n in pool}
    for svc in load_services():
        sid = svc["id"]
        required = _required_google_country(svc)
        mode = (previous.get(sid) or {}).get("mode") or default_mode(sid)
        healthy = [n for n in pool if _service_ok(n, sid)]
        if required:
            # Google Play decides the storefront from Google's geo of the
            # egress IP. A mismatched exit (e.g. the SG-labelled exit Google
            # reads as IR) must never be selected; with no qualifying exit
            # the service stays direct.
            healthy = [n for n in healthy if _qualifies(n, required)]
            if mode != "oversee":
                healthy = []
        if sid in BOT_SERVICES:
            # Only Byparr can turn a bot-protected check into a real 200, so a
            # verified browser verdict outranks a plain bench status.
            healthy.sort(
                key=lambda n: (
                    (n.get("bot") or {}).get(sid) != 200,
                    (n.get("checks") or {}).get(sid) != 200,
                    _rank(n),
                )
            )
        elif required:
            healthy.sort(key=lambda n: _google_rank(n, required))
        else:
            healthy.sort(
                key=lambda n: _gated_rank(n, sid)
                if sid in GATED_SERVICES
                else _rank(n)
            )
        current = previous.get(sid) or {}
        active = next(
            (n for n in healthy if n["label"] == current.get("active")),
            None,
        )
        if (
            active is not None
            and sid in GATED_SERVICES
            and healthy
            and _gated_rank(healthy[0], sid) < _gated_rank(active, sid)
        ):
            # a cleaner exit is available; do not cling to the blocked one
            active = None
        if (
            active is not None
            and required
            and healthy
            and _google_rank(healthy[0], required)
            < _google_rank(active, required)
        ):
            # a cleaner exit (non-datacentre, matching ordinary geo) is
            # available; do not cling to the hosting exit
            active = None
        active = active or (healthy[0] if healthy else None)
        if active is not None and sid in GATED_SERVICES:
            if _gated_blocked(active, sid):
                logger.info(
                    "service %s: no clean exit in a Google Labs country; "
                    "using %s",
                    sid,
                    active["label"],
                )
        backups = [n for n in healthy if n is not active]
        if required and active is None:
            logger.warning(
                "service %s: no exit Google geolocates as %s; leaving direct",
                sid,
                required,
            )
            services[sid] = {
                "active": None,
                "backups": [],
                "mode": mode,
                "unsatisfiable": True,
                "required_google_country": required,
            }
            continue
        services[sid] = {
            "active": active["label"] if active else None,
            "backups": [n["label"] for n in backups[:backups_n]],
            "mode": mode,
        }
        if required:
            services[sid]["required_google_country"] = required
    # Shared Google account/One hosts live on the google-ai rule; keep it on
    # the same exit as play when that exit is usable for Gemini, so the Play /
    # Google One purchase session does not split across two countries.
    play_active = (services.get("play") or {}).get("active")
    ga = services.get("google-ai")
    if play_active and ga and play_active in by_label:
        node = by_label[play_active]
        if _service_ok(node, "google-ai") and not _gated_blocked(node, "google-ai"):
            if ga.get("active") != play_active:
                ga["active"] = play_active
                ga["backups"] = [
                    b for b in (ga.get("backups") or []) if b != play_active
                ][:backups_n]
            services["google-ai"] = ga
    routing["services"] = services
    routing["updated"] = now_iso()
    _write(ROUTING, routing)
    return routing


def _service_domains() -> dict:
    return {s["id"]: s["domains"] for s in load_services()}


def build_config(config: dict, pool: list[dict], routing: dict) -> dict:
    by_label = {n["label"]: n for n in pool}
    domains = _service_domains()

    outbounds = [
        o
        for o in config.get("outbounds", [])
        if not (o.get("tag") or "").startswith("exit-")
        and o.get("tag") not in ("exit", "exit4")
    ]
    current_label = next(
        (
            e.get("label")
            for e in _read(bench.EXITS, [])
            if str(e.get("label", "")).startswith("current")
        ),
        None,
    )
    used = {}
    for svc in load_services():
        sid = svc["id"]
        state = routing["services"].get(sid) or {}
        mode = get_mode(routing, sid)
        required = _required_google_country(svc)
        if required and mode != "oversee":
            continue
        labels = (
            [current_label]
            if mode == "current"
            else [state.get("active")] + list(state.get("backups") or [])
        )
        for label in labels:
            if label and label in by_label and label not in used:
                if required and not _qualifies(by_label[label], required):
                    continue
                used[label] = by_label[label]
    order = sorted(
        used, key=lambda l: by_label[l].get("coverage", 0), reverse=True
    )
    for label in order:
        node = by_label[label]
        outbound = dict(node["outbound"])
        outbound["tag"] = node_tag(label)
        outbounds.append(outbound)

    old_rules = [
        r
        for r in config.get("routing", {}).get("rules", [])
        if not (r.get("outboundTag") or "").startswith("exit")
    ]
    rules = []
    for svc in load_services():
        sid = svc["id"]
        state = routing["services"].get(sid) or {}
        mode = get_mode(routing, sid)
        required = _required_google_country(svc)
        if required:
            if mode != "oversee":
                # machine exit cannot satisfy the required Google country
                continue
            label = state.get("active")
            if not label:
                continue
            if not _qualifies(by_label.get(label), required):
                raise ValueError(
                    f"service {sid} requires Google country {required}; "
                    f"exit {label} is "
                    f"{_google_country(by_label.get(label)) or 'unknown'}"
                )
        else:
            label = current_label if mode == "current" else state.get("active")
        if not label or label not in used:
            continue
        rules.append(
            {
                "type": "field",
                "domain": [f"domain:{d}" for d in domains[sid]],
                "outboundTag": node_tag(label),
            }
        )
    # QUIC has no reliable domain match when sniffing misses (a ClientHello can
    # span several datagrams), so it would fall through to direct and expose
    # the VPS IP. Reject UDP/443 after the exit rules so clients retry over
    # TCP, which the domain rules above do catch.
    rules.append(
        {
            "type": "field",
            "network": "udp",
            "port": "443",
            "outboundTag": "block",
        }
    )
    # keep ordinary Google browsing/downloads off the (slower) exit
    rules.append(
        {
            "type": "field",
            "domain": [
                "domain:google.com",
                "domain:gstatic.com",
                "domain:googleusercontent.com",
                "domain:youtube.com",
                "domain:ytimg.com",
                "domain:googlevideo.com",
                "domain:googleapis.com",
            ],
            "outboundTag": "direct",
        }
    )
    for inbound in config.get("inbounds", []):
        inbound.setdefault(
            "sniffing",
            {"enabled": True, "destOverride": ["http", "tls", "quic"]},
        )
        if inbound.get("protocol") == "vless":
            # saves one RTT per connection where both ends support TFO;
            # v2share copies sockopt into the client subscription
            stream = inbound.setdefault("streamSettings", {})
            stream.setdefault("sockopt", {})["tcpFastOpen"] = True
    # hysteria2 has no routing of its own: its ACL dials this listener and the
    # domain rules above decide direct vs exit.
    config["inbounds"] = [
        i for i in config.get("inbounds", []) if i.get("tag") != HY2_SOCKS_TAG
    ] + [
        {
            "tag": HY2_SOCKS_TAG,
            "listen": "127.0.0.1",
            "port": HY2_SOCKS_PORT,
            "protocol": "socks",
            "settings": {"auth": "noauth", "udp": True},
            "sniffing": {"enabled": True, "destOverride": ["http", "tls", "quic"]},
        }
    ]
    if not any(o.get("tag") == "block" for o in outbounds):
        outbounds.append({"tag": "block", "protocol": "blackhole"})
    config["outbounds"] = outbounds
    seen = set()
    merged = []
    for rule in rules + old_rules:
        key = json.dumps(rule, sort_keys=True)
        if key in seen:
            continue
        seen.add(key)
        merged.append(rule)
    config.setdefault("routing", {})["rules"] = merged
    return config


async def _push_hysteria_routing(routing: dict) -> bool:
    """Give hysteria2 the same per-service exit routing as xray.

    Hysteria has no routing of its own; its ACL can only pick an outbound per
    destination, so exit-routed domains are dialed through the local xray socks
    listener and everything else stays direct.

    The ACL matches the address the client dialed. A client that resolves
    claude.ai/chatgpt.com itself dials an IP, the ``suffix:`` rules miss, and
    the request falls through to ``direct(all)`` -- Xray masks this with
    inbound sniffing, Hysteria needs ``sniff`` enabled to do the same. It
    buffers up to ``timeout`` on IP-dialed connections, so it is limited to the
    web ports these rules can ever match.
    """
    if not nyawitnode.nodes:
        return False
    domains = []
    for svc in load_services():
        sid = svc["id"]
        state = routing["services"].get(sid) or {}
        if get_mode(routing, sid) != "oversee" or not state.get("active"):
            continue
        for domain in svc["domains"]:
            if domain not in domains:
                domains.append(domain)
    if not domains:
        logger.info("hysteria acl skipped: no exit-routed services")
        return False
    acl = {
        "inline": [
            f"{HY2_OUTBOUND}(suffix:{domain})" for domain in domains
        ]
        # same as the Xray rule: unmatched QUIC would go direct and leak the
        # VPS IP; reject it so clients retry over TCP
        + ["reject(all, udp/443)", "direct(all)"],
    }
    exit_outbound = {
        "name": HY2_OUTBOUND,
        "type": "socks5",
        "socks5": {"addr": f"127.0.0.1:{HY2_SOCKS_PORT}"},
    }
    snapshot = {"acl": acl, "sniff": HY2_SNIFF, "outbound": exit_outbound}
    digest = hashlib.sha256(
        json.dumps(snapshot, sort_keys=True).encode()
    ).hexdigest()
    if digest == routing.get("hy2_hash"):
        return True
    ok = False
    for node in list(nyawitnode.nodes.values()):
        try:
            raw, fmt = await asyncio.wait_for(
                node.get_backend_config("hysteria2"), 10
            )
            config = yaml.safe_load(raw) or {}
            config["acl"] = acl
            # Turn IP-dialed requests back into domain requests so the ACL
            # above matches them too (see the docstring).
            config["sniff"] = {**(config.get("sniff") or {}), **HY2_SNIFF}
            # outbounds is a top-level server key, not part of acl
            outbounds = [
                o
                for o in config.get("outbounds") or []
                if o.get("name") != HY2_OUTBOUND
            ]
            outbounds.append(exit_outbound)
            config["outbounds"] = outbounds
            await asyncio.wait_for(
                node.restart_backend(
                    name="hysteria2",
                    config=yaml.safe_dump(config, sort_keys=False),
                    config_format=int(fmt or CONFIG_FORMAT_YAML),
                ),
                15,
            )
            ok = True
            logger.info("hysteria acl applied: %d domains", len(domains))
        except Exception as exc:
            logger.warning("hysteria acl push failed: %s", exc)
    if ok:
        routing["hy2_hash"] = digest
    return ok


async def _push_config(config: dict) -> bool:
    if not nyawitnode.nodes:
        logger.warning("no NyawitNode connected; routing not applied")
        return False
    payload = json.dumps(config, separators=(",", ":"))
    nodes = list(nyawitnode.nodes.values())
    ok = False
    for node in nodes:
        try:
            await asyncio.wait_for(
                node.restart_backend(
                    name="xray",
                    config=payload,
                    config_format=CONFIG_FORMAT_JSON,
                ),
                10,
            )
            ok = True
        except Exception as exc:
            logger.warning(
                "xray restart failed on node %s: %s",
                getattr(node, "id", "?"),
                exc,
            )
    return ok


def _probe_outbound(routing: dict, label: str | None = None) -> dict | None:
    pool = load_nodes()
    by_label = {n["label"]: n for n in pool}
    if label and label in by_label:
        return by_label[label].get("outbound")
    for sid in ("claude", "chatgpt", "grok", "copilot"):
        state = routing.get("services", {}).get(sid) or {}
        if get_mode(routing, sid) != "oversee":
            continue
        label = state.get("active")
        if label in by_label:
            return by_label[label].get("outbound")
    current = next((n for n in pool if n["label"].startswith("current")), None)
    return (current or {}).get("outbound")


def sync_probe_proxy(routing: dict, label: str | None = None) -> None:
    """Restart the SOCKS listener Byparr uses for bot-protected probes."""
    global _PROBE_PROC
    outbound = _probe_outbound(routing, label)
    if not outbound:
        return
    config = {
        "log": {"loglevel": "warning"},
        "inbounds": [
            {
                "tag": "probe-in",
                "listen": "0.0.0.0",
                "port": PROBE_PORT,
                "protocol": "socks",
                "settings": {"udp": False},
            }
        ],
        "outbounds": [
            dict(outbound, tag="probe-out"),
            {"protocol": "freedom", "tag": "direct"},
        ],
    }
    try:
        _write(PROBE_CONFIG, config)
        if _PROBE_PROC is not None and _PROBE_PROC.poll() is None:
            _PROBE_PROC.terminate()
            try:
                _PROBE_PROC.wait(timeout=5)
            except Exception:
                _PROBE_PROC.kill()
        _PROBE_PROC = subprocess.Popen(
            [XRAY, "run", "-config", PROBE_CONFIG],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        logger.info("byparr probe proxy synced")
    except Exception as exc:
        logger.warning("cannot start byparr probe proxy: %s", exc)


def _enforce_required_countries(pool: list[dict], routing: dict) -> bool:
    """Drop actives that violate a service's required Google country.

    Runs before build_config so a stale routing.json (or a manual edit) can
    never push a play domain onto an exit Google geolocates elsewhere.
    """
    by_label = {n["label"]: n for n in pool}
    changed = False
    for svc in load_services():
        required = _required_google_country(svc)
        if not required:
            continue
        sid = svc["id"]
        state = routing.setdefault("services", {}).setdefault(sid, {})
        label = state.get("active")
        if label and not _qualifies(by_label.get(label), required):
            logger.warning(
                "service %s: exit %s is Google %s, required %s; leaving direct",
                sid,
                label,
                _google_country(by_label.get(label)) or "unknown",
                required,
            )
            state["active"] = None
            state["backups"] = []
            state["unsatisfiable"] = True
            state["required_google_country"] = required
            changed = True
        elif label:
            state["required_google_country"] = required
            state.pop("unsatisfiable", None)
    return changed


async def apply_routing(pool: list[dict], routing: dict) -> bool:
    _enforce_required_countries(pool, routing)
    node = next(iter(nyawitnode.nodes.values()), None)
    if node is None:
        return False
    try:
        raw, _fmt = await asyncio.wait_for(node.get_backend_config("xray"), 10)
        config = json.loads(raw)
    except Exception as exc:
        logger.warning("cannot fetch live xray config: %s", exc)
        return False
    try:
        patched = build_config(config, pool, routing)
    except Exception as exc:
        logger.warning("cannot build routing config: %s", exc)
        return False
    digest = hashlib.sha256(
        json.dumps(patched, sort_keys=True).encode()
    ).hexdigest()
    if digest == routing.get("config_hash"):
        # xray is unchanged, but hysteria2 keeps its own generated config and
        # would otherwise never pick up an ACL/sniffing change
        if await _push_hysteria_routing(routing):
            _write(ROUTING, routing)
        return True
    backup = os.path.join(DIR, f"config-{int(time.time())}.json")
    try:
        _write(backup, config)
    except Exception:
        pass
    if not await _push_config(patched):
        return False
    # the backend restart wiped the in-memory inbound users
    await nyawitnode.operations.resync_users()
    await _push_hysteria_routing(routing)
    routing["config_hash"] = digest
    routing["applied"] = now_iso()
    _write(ROUTING, routing)
    sync_probe_proxy(routing)
    logger.info("exit routing applied")
    return True


def _enrich_geo(pool: list[dict]) -> None:
    """Add lat/lon via ip-api.com batch; silently skips failures."""
    todo = [n for n in pool if not n.get("geo")]
    if not todo:
        return
    hosts = []
    for node in todo:
        try:
            server = node["outbound"]["settings"]["servers"][0]
            host = server["address"]
            try:
                host = socket.gethostbyname(host)
            except Exception:
                pass
            hosts.append(host)
        except Exception:
            hosts.append(None)
    payload = [h for h in hosts if h]
    if not payload:
        return
    try:
        req = urllib.request.Request(
            "http://ip-api.com/batch?fields=status,country,countryCode,city,lat,lon",
            data=json.dumps(payload).encode(),
            headers={"Content-Type": "application/json"},
        )
        rows = json.loads(urllib.request.urlopen(req, timeout=15).read())
    except Exception as exc:
        logger.info("geo lookup failed: %s", exc)
        return
    by_host = {p: r for p, r in zip(payload, rows)}
    for node, host in zip(todo, hosts):
        row = by_host.get(host) or {}
        if row.get("status") == "success":
            node["geo"] = {
                "lat": row.get("lat"),
                "lon": row.get("lon"),
                "city": row.get("city"),
                "country": row.get("countryCode"),
            }


def _enrich_purity(pool: list[dict]) -> None:
    """Flag data-centre / proxy egress IPs; Google Labs services refuse them."""
    now = time.time()
    for node in pool:
        ip = node.get("ip")
        purity = node.get("purity") or {}
        if not ip:
            continue
        if purity.get("ip") == ip and now - purity.get("ts", 0) < PURITY_TTL:
            continue
        try:
            row = json.loads(
                urllib.request.urlopen(PURITY_URL.format(ip=ip), timeout=8).read()
            )
        except Exception as exc:
            logger.info("purity lookup failed for %s: %s", ip, exc)
            continue
        risk = row.get("risk") or {}
        node["purity"] = {
            "ip": ip,
            "country": (row.get("location") or {}).get("country_code"),
            "datacenter": bool(risk.get("is_datacenter")),
            "proxy": bool(risk.get("is_proxy") or risk.get("is_vpn")),
            "ts": now,
        }


def vps_location() -> dict:
    cached = _read(VPS_GEO, {})
    if cached and time.time() - cached.get("ts", 0) < 86400:
        return cached
    try:
        row = json.loads(
            urllib.request.urlopen(
                "http://ip-api.com/json/?fields=status,country,countryCode,city,lat,lon,query",
                timeout=10,
            ).read()
        )
        if row.get("status") == "success":
            cached = {
                "ip": row.get("query"),
                "country": row.get("countryCode"),
                "city": row.get("city"),
                "lat": row.get("lat"),
                "lon": row.get("lon"),
                "ts": time.time(),
            }
            _write(VPS_GEO, cached)
    except Exception as exc:
        logger.info("vps geo lookup failed: %s", exc)
    return cached


def _probe_bot_url(url: str) -> int | None:
    try:
        out = subprocess.run(
            [
                sys.executable,
                os.path.join(os.path.dirname(TOOL), "browser_probe.py"),
                "--url",
                url,
                "--timeout",
                str(BOT_PROBE_TIMEOUT),
            ],
            capture_output=True,
            text=True,
            timeout=BOT_PROBE_TIMEOUT + 90,
        )
        payload = json.loads((out.stdout or "").strip().splitlines()[-1])
    except Exception as exc:
        logger.warning("byparr probe failed: %s", exc)
        return None
    if payload.get("blocked"):
        return 403
    if payload.get("status") is None:
        return None
    return payload.get("status")


def _probe_bot_service(
    node: dict, sid: str, routing: dict, sync: bool = True
) -> int | None:
    """Browser-probe one bot-protected service through this node's exit.

    ``curl`` only ever sees Cloudflare's challenge, so this is the only
    trustworthy verdict for the AI services; it is stored in ``node["bot"]``
    and wins over the bench status in ``_service_ok``.
    """
    targets = {t.get("name"): t.get("url") for t in _read(bench.TARGETS, [])}
    url = targets.get(sid)
    if not url:
        return None
    if sync:
        sync_probe_proxy(routing, node["label"])
    status = _probe_bot_url(url)
    if status != 200:
        status = _probe_bot_url(url)
    node.setdefault("bot", {})[sid] = status
    node.setdefault("checks", {})[sid] = status
    node["seen"] = now_iso()
    node["coverage"] = sum(
        1 for k, v in (node.get("checks") or {}).items() if _ok(k, v)
    )
    logger.info("byparr probe %s via %s -> %s", sid, node["label"], status)
    return status


def probe_bot_node(node: dict, routing: dict) -> None:
    """Browser-probe every bot-protected service through this node's exit."""
    sync_probe_proxy(routing, node["label"])
    for sid in BOT_SERVICES:
        _probe_bot_service(node, sid, routing, sync=False)


async def _find_working_bot_exit(
    sid: str,
    state: dict,
    by_label: dict[str, dict],
    routing: dict,
    attempts: int,
) -> str | None:
    """Probe the active bot exit, then backups, and return the first 200."""
    active = state.get("active")
    order = [active] if active in by_label else []
    order += [
        b
        for b in state.get("backups") or []
        if b in by_label and b != active
    ]
    for label in order[:attempts]:
        status = await asyncio.to_thread(
            _probe_bot_service, by_label[label], sid, routing
        )
        if status == 200:
            return label
    return None


async def probe_bot_services(
    pool: list[dict], routing: dict, label: str | None = None
) -> None:
    """Validate bot services via Byparr, moving each to a working exit."""
    by_label = {n["label"]: n for n in pool}
    if label:
        node = by_label.get(label)
        if node is not None:
            await asyncio.to_thread(probe_bot_node, node, routing)
    else:
        for sid in BOT_SERVICES:
            state = (routing.get("services") or {}).get(sid) or {}
            await _find_working_bot_exit(
                sid, state, by_label, routing, len(by_label)
            )
    _write(NODES, pool)


async def full_refresh(reason: str = "schedule") -> dict:
    """Scrape, benchmark the pool plus candidates, reconcile, apply."""
    global _MUTATING
    if _LOCK.locked():
        logger.info("exit refresh already running; skipping (%s)", reason)
        return load_routing()
    async with _LOCK:
        _MUTATING = True
        try:
            ensure_targets()
            settings = bench.load_settings()
            pool = _seed_pool()
            logger.info(
                "exit refresh starting (%s): %d pool nodes", reason, len(pool)
            )
            await asyncio.to_thread(_scrape, settings)
            candidates = _candidates(
                pool, int(settings.get("max_proposed", MAX_CANDIDATES))
            )
            entries = pool + candidates
            report = await asyncio.to_thread(_run_bench, entries, DIR, 6)
            results = report.get("results", [])
            pool = _apply_report(pool, results)
            tested = {
                t.get("label"): t for t in _read(TESTED, []) if t.get("label")
            }
            for cand in candidates:
                if cand.get("label"):
                    tested[cand["label"]] = cand
            tested_list = list(tested.values())[-300:]
            _write(TESTED, tested_list)
            pool = _merge_candidates(pool, candidates, results, MAX_POOL)
            _write(NODES, pool)
            _write(
                MATRIX,
                {"generated": report.get("generated"), "results": results},
            )
            _enrich_geo(pool)
            _enrich_purity(pool)
            _write(NODES, pool)
            await probe_bot_services(pool, load_routing())
            routing = reconcile(pool, settings)
            routing["last_full"] = now_iso()
            routing["last_reason"] = reason
            settings["last_run"] = routing["last_full"]
            try:
                bench.save_settings(settings)
            except Exception:
                pass
            _write(ROUTING, routing)
            await apply_routing(pool, routing)
            logger.info("exit refresh done: %d nodes", len(pool))
            return routing
        finally:
            _MUTATING = False


def _service_urls() -> dict:
    targets = _read(bench.TARGETS, [])
    return {
        t.get("name"): t.get("url")
        for t in targets
        if t.get("name") and t.get("url")
    }


async def health_check() -> None:
    """Probe the active exit of every service; fail over immediately."""
    if _LOCK.locked():
        return
    async with _LOCK:
        settings = bench.load_settings()
        pool = load_nodes()
        routing = load_routing()
        ensure_targets()
        by_label = {n["label"]: n for n in pool}
        active = {}
        for sid, state in routing.get("services", {}).items():
            label = state.get("active")
            if label and label in by_label:
                active[sid] = label
        if not active:
            return
        nodes = {label: by_label[label] for label in set(active.values())}
        health_dir = os.path.join(DIR, "health")
        os.makedirs(health_dir, exist_ok=True)
        report = await asyncio.to_thread(
            _run_bench, list(nodes.values()), health_dir, 5
        )
        results = {r.get("label"): r for r in report.get("results", [])}
        geo_changed = False
        for label, item in results.items():
            if item.get("google_geo") and label in by_label:
                by_label[label]["google_geo"] = item["google_geo"]
                geo_changed = True
        changed = False
        probed = False
        for sid, label in list(active.items()):
            state = routing["services"].get(sid) or {}
            if sid in BOT_SERVICES:
                probed = True
                chosen = await _find_working_bot_exit(
                    sid, state, by_label, routing, 1 + BOT_FAILOVER_PROBES
                )
                if chosen == label:
                    continue
                logger.warning(
                    "service %s failed on %s; failover -> %s",
                    sid,
                    label,
                    chosen,
                )
                if chosen:
                    state["active"] = chosen
                    state["backups"] = [
                        b for b in state.get("backups") or [] if b != chosen
                    ]
                else:
                    state["active"] = None
                routing["services"][sid] = state
                changed = True
                continue
            item = results.get(label) or {}
            status = (item.get("checks") or {}).get(sid)
            if _ok(sid, status):
                continue
            # one retry to avoid dropping a node on a transient timeout
            retry = await asyncio.to_thread(
                _run_bench, [nodes[label]], health_dir, 5
            )
            retry_item = next(
                (
                    r
                    for r in retry.get("results", [])
                    if r.get("label") == label
                ),
                {},
            )
            retry_status = (retry_item.get("checks") or {}).get(sid)
            if _ok(sid, retry_status):
                continue
            backup = next(
                (
                    b
                    for b in state.get("backups") or []
                    if b in by_label and _service_ok(by_label[b], sid)
                ),
                None,
            )
            logger.warning(
                "service %s failed on %s; failover -> %s", sid, label, backup
            )
            # record the fresh failure so reconcile cannot pick it again, but
            # keep the node in the shared pool for every other service
            if label in by_label:
                by_label[label].setdefault("checks", {})[sid] = (
                    retry_status if retry_status is not None else status
                )
            if backup:
                state["active"] = backup
                state["backups"] = [
                    b for b in state.get("backups", []) if b != backup
                ]
            else:
                state["active"] = None
            routing["services"][sid] = state
            changed = True
        if probed or changed or geo_changed:
            _write(NODES, pool)
        if changed:
            routing = reconcile(pool, settings)
            routing["last_health"] = now_iso()
            _write(ROUTING, routing)
            await apply_routing(pool, routing)
            asyncio.create_task(full_refresh("failover"))


async def tick() -> None:
    """Scheduler entry: full refresh every interval_hours, health checks between."""
    try:
        settings = bench.load_settings()
        if not settings.get("enabled"):
            return
        routing = load_routing()
        last_full = routing.get("last_full")
        interval = max(1, float(settings.get("interval_hours", 3))) * 3600
        due = True
        if last_full:
            try:
                previous = datetime.fromisoformat(last_full)
                due = (
                    datetime.now(timezone.utc) - previous
                ).total_seconds() >= interval
            except Exception:
                due = True
        if due and not _LOCK.locked():
            asyncio.create_task(full_refresh("schedule"))
            return
        health_every = max(1, float(settings.get("health_minutes", 5))) * 60
        last_health = routing.get("last_health")
        health_due = True
        if last_health:
            try:
                previous = datetime.fromisoformat(last_health)
                health_due = (
                    datetime.now(timezone.utc) - previous
                ).total_seconds() >= health_every
            except Exception:
                health_due = True
        if health_due and not _LOCK.locked():
            routing["last_health"] = now_iso()
            _write(ROUTING, routing)
            asyncio.create_task(health_check())
    except Exception as exc:
        logger.warning("exit routing tick failed: %s", exc)


def refresh_node(label: str) -> dict:
    """Re-test one node synchronously and persist the result."""
    pool = load_nodes()
    node = next((n for n in pool if n["label"] == label), None)
    if node is None:
        return {"error": "node not found"}
    node_dir = os.path.join(DIR, "node")
    os.makedirs(node_dir, exist_ok=True)
    report = _run_bench([node], node_dir, 8)
    pool = _apply_report(pool, report.get("results", []))
    node = next((n for n in pool if n["label"] == label), node)
    probe_bot_node(node, load_routing())
    _write(NODES, pool)
    reconcile(pool, bench.load_settings())
    updated = next((n for n in pool if n["label"] == label), node)
    return updated


async def manual_refresh() -> None:
    asyncio.create_task(full_refresh("manual"))


def _display_names(pool: list[dict]) -> dict:
    """Location labels: US/Phoenix-01, numbered when a city repeats."""
    groups: dict[tuple, list[str]] = {}
    for node in sorted(pool, key=lambda n: n.get("label", "")):
        geo = node.get("geo") or {}
        cc = (
            geo.get("country") or node.get("country") or node.get("cc") or "??"
        )
        city = geo.get("city")
        groups.setdefault((cc, city), []).append(node["label"])
    names = {}
    for (cc, city), labels in groups.items():
        base = f"{cc}/{city}" if city else str(cc)
        for index, label in enumerate(labels, 1):
            names[label] = f"{base}-{index:02d}"
    return names


def routing_payload() -> dict:
    pool = load_nodes()
    by_label = {n["label"]: n for n in pool}
    routing = load_routing()
    names = _display_names(pool)

    def node_info(node: dict, sid: str) -> dict:
        checks = node.get("checks") or {}
        geo = node.get("geo") or {}
        return {
            "label": node["label"],
            "name": names.get(node["label"], node["label"]),
            "server": node.get("server") or node_server(node),
            "country": geo.get("country")
            or node.get("country")
            or node.get("cc")
            or "?",
            "google_country": _google_country(node) or None,
            "city": geo.get("city"),
            "lat": geo.get("lat"),
            "lon": geo.get("lon"),
            "coverage": node.get("coverage", 0),
            "speed": node.get("speed"),
            "online": _service_ok(node, sid),
            "services": {k: _service_ok(node, k) for k in checks},
        }

    services = []
    for svc in load_services():
        state = routing.get("services", {}).get(svc["id"]) or {}
        active = by_label.get(state.get("active") or "")
        backups = [
            by_label[b] for b in state.get("backups") or [] if b in by_label
        ]
        services.append(
            {
                "id": svc["id"],
                "name": svc["name"],
                "domains": svc["domains"],
                "icon": svc.get("icon", ""),
                "mode": get_mode(routing, svc["id"]),
                "required_google_country": svc.get(
                    "required_google_country"
                ),
                "unsatisfiable": bool(state.get("unsatisfiable")),
                "active": node_info(active, svc["id"]) if active else None,
                "backups": [node_info(n, svc["id"]) for n in backups],
            }
        )
    nodes = [
        {
            "label": n["label"],
            "name": names.get(n["label"], n["label"]),
            "server": n.get("server") or node_server(n),
            "country": (n.get("geo") or {}).get("country")
            or n.get("country")
            or n.get("cc")
            or "?",
            "google_country": _google_country(n) or None,
            "city": (n.get("geo") or {}).get("city"),
            "lat": (n.get("geo") or {}).get("lat"),
            "lon": (n.get("geo") or {}).get("lon"),
            "coverage": n.get("coverage", 0),
            "speed": n.get("speed"),
            "online": n.get("coverage", 0) > 0,
            "services": {
                k: _ok(k, v) for k, v in (n.get("checks") or {}).items()
            },
        }
        for n in pool
    ]
    return {
        "updated": routing.get("updated"),
        "last_full": routing.get("last_full"),
        "vps": vps_location(),
        "services": services,
        "nodes": nodes,
    }


def set_active(service_id: str, label: str) -> dict | None:
    """Promote one node to active for a service (or every service); the old
    active becomes a backup."""
    pool = load_nodes()
    by_label = {n["label"]: n for n in pool}
    ids = [svc["id"] for svc in load_services()]
    if label not in by_label or (
        service_id != "all" and service_id not in ids
    ):
        return None
    targets = ids if service_id == "all" else [service_id]
    routing = load_routing()
    for sid in targets:
        svc = next((s for s in load_services() if s["id"] == sid), {})
        required = _required_google_country(svc)
        if required and not _qualifies(by_label[label], required):
            return None
        state = routing.get("services", {}).get(sid) or {}
        previous = state.get("active")
        backups = [
            b for b in state.get("backups", []) if b not in (previous, label)
        ]
        if previous and previous != label:
            backups.insert(0, previous)
        entry = {
            "active": label,
            "backups": backups,
            "mode": state.get("mode") or default_mode(sid),
        }
        if required:
            entry["required_google_country"] = required
        routing.setdefault("services", {})[sid] = entry
    routing["updated"] = now_iso()
    _write(ROUTING, routing)
    return routing
