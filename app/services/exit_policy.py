"""Eligibility, ranking and per-service assignment for exit routing."""

import logging

from app.services import exit_state

logger = logging.getLogger(__name__)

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

BOT_SERVICES = {"chatgpt", "claude", "copilot"}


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


def _node_country(node: dict | None) -> str:
    """Effective exit country: Google's view when known, else ordinary geo."""
    google = _google_country(node)
    if google:
        return google
    if not node:
        return ""
    geo = node.get("geo") or {}
    return str(geo.get("country") or "").upper()


def _required_country(svc: dict, state: dict | None = None) -> str:
    return exit_state.service_country(svc, state) or ""


def _qualifies(node: dict, required: str) -> bool:
    return bool(required) and _node_country(node) == required.upper()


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
    routing = exit_state.load_routing()
    previous = routing.get("services", {})
    services = {}
    by_label = {n["label"]: n for n in pool}
    for svc in exit_state.load_services():
        sid = svc["id"]
        prev = previous.get(sid) or {}
        required = _required_country(svc, prev)
        mode = prev.get("mode") or exit_state.default_mode(sid)
        healthy = [n for n in pool if _service_ok(n, sid)]
        if required:
            # A mismatched exit (e.g. the SG-labelled exit Google reads as IR)
            # must never be selected; with no qualifying exit the service
            # stays direct.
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
        active = next(
            (n for n in healthy if n["label"] == prev.get("active")),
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
            # a cleaner exit available; do not cling to the hosting exit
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
                "service %s: no exit matches country %s; leaving direct",
                sid,
                required,
            )
            entry = {
                "active": None,
                "backups": [],
                "mode": mode,
                "unsatisfiable": True,
            }
            if svc.get("required_google_country"):
                entry["required_google_country"] = required
            if "country" in prev:
                entry["country"] = prev["country"]
            services[sid] = entry
            continue
        entry = {
            "active": active["label"] if active else None,
            "backups": [n["label"] for n in backups[:backups_n]],
            "mode": mode,
        }
        if svc.get("required_google_country"):
            entry["required_google_country"] = required
        if "country" in prev:
            entry["country"] = prev["country"]
        services[sid] = entry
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
    routing["updated"] = exit_state.now_iso()
    exit_state._write(exit_state.ROUTING, routing)
    return routing


def _enforce_required_countries(pool: list[dict], routing: dict) -> bool:
    """Drop actives that violate a service's country requirement.

    Runs before build_config so a stale routing.json (or a manual edit) can
    never push a service domain onto an exit outside its selected country.
    """
    by_label = {n["label"]: n for n in pool}
    changed = False
    for svc in exit_state.load_services():
        sid = svc["id"]
        svc_state = (routing.get("services") or {}).get(sid) or {}
        required = _required_country(svc, svc_state)
        if not required:
            continue
        svc_state = routing.setdefault("services", {}).setdefault(sid, {})
        label = svc_state.get("active")
        if label and not _qualifies(by_label.get(label), required):
            logger.warning(
                "service %s: exit %s is %s, required %s; leaving direct",
                sid,
                label,
                _node_country(by_label.get(label)) or "unknown",
                required,
            )
            svc_state["active"] = None
            svc_state["backups"] = []
            svc_state["unsatisfiable"] = True
            if svc.get("required_google_country"):
                svc_state["required_google_country"] = required
            changed = True
        elif label:
            svc_state.pop("unsatisfiable", None)
            if svc.get("required_google_country"):
                svc_state["required_google_country"] = required
    return changed


def set_active(service_id: str, label: str) -> dict | None:
    """Promote one node to active for a service (or every service); the old
    active becomes a backup."""
    pool = exit_state.load_nodes()
    by_label = {n["label"]: n for n in pool}
    ids = [svc["id"] for svc in exit_state.load_services()]
    if label not in by_label or (
        service_id != "all" and service_id not in ids
    ):
        return None
    targets = ids if service_id == "all" else [service_id]
    routing = exit_state.load_routing()
    for sid in targets:
        svc = next(
            (s for s in exit_state.load_services() if s["id"] == sid), {}
        )
        state = routing.get("services", {}).get(sid) or {}
        required = _required_country(svc, state)
        if required and not _qualifies(by_label[label], required):
            return None
        previous = state.get("active")
        backups = [
            b for b in state.get("backups", []) if b not in (previous, label)
        ]
        if previous and previous != label:
            backups.insert(0, previous)
        entry = {
            "active": label,
            "backups": backups,
            "mode": state.get("mode") or exit_state.default_mode(sid),
        }
        if svc.get("required_google_country"):
            entry["required_google_country"] = required
        if "country" in state:
            entry["country"] = state["country"]
        routing.setdefault("services", {})[sid] = entry
    routing["updated"] = exit_state.now_iso()
    exit_state._write(exit_state.ROUTING, routing)
    return routing
