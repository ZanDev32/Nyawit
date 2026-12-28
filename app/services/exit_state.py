"""State, service definitions and persistence for exit routing."""

import hashlib
import json
import os
import re
import time
from datetime import datetime, timezone

from app.services import exit_bench as bench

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

# Services that need an overseas exit by default; the rest use the machine exit.
OVERSEAS = {"chatgpt", "claude", "grok", "copilot", "play", "yandex"}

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
            "notebook.google",
            "notebook.google.com",
            "notebook.googleapis.com",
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
        "id": "yandex",
        "name": "Yandex",
        "url": "https://yandex.com/",
        "domains": [
            "yandex.com",
            "yandex.ru",
            "yandex.net",
            "yandex.com.tr",
            "ya.ru",
            "yastatic.net",
            "yandex.cloud",
            "yandexcloud.net",
            "yandexmetrica.com",
            "yandexwebcache.net",
        ],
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
            "android-safebrowsing.googleapis.com",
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


def default_mode(service_id: str) -> str:
    return "oversee" if service_id in OVERSEAS else "current"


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


_COUNTRY_RE = re.compile(r"^[A-Z]{2}$")


def normalize_country(value) -> str | None:
    if value is None:
        return None
    code = str(value).strip().upper()
    if not code:
        return None
    if not _COUNTRY_RE.match(code):
        raise ValueError("country must be a two-letter ISO 3166-1 code")
    return code


def service_country(svc: dict, state: dict | None) -> str | None:
    """Explicit per-service override, else the service's built-in default."""
    state = state or {}
    if "country" in state:
        return normalize_country(state.get("country"))
    return normalize_country(svc.get("required_google_country"))


def set_country(service_id: str, country: str | None) -> dict | None:
    services = {svc["id"]: svc for svc in load_services()}
    if service_id not in services:
        return None
    code = normalize_country(country)
    routing = load_routing()
    state = routing.setdefault("services", {}).setdefault(service_id, {})
    if code is None:
        state.pop("country", None)
    else:
        state["country"] = code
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
