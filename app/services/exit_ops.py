"""Benchmarking, health probes and scheduler for exit routing."""

import asyncio
import json
import logging
import os
import random
import signal
import socket
import subprocess
import sys
import time
import urllib.request
from datetime import datetime, timezone

from app.services import exit_bench as bench
from app.services import exit_config, exit_policy, exit_state

logger = logging.getLogger(__name__)

# backups probed on a health failure before giving up on a bot service
BOT_FAILOVER_PROBES = 4
BOT_PROBE_TIMEOUT = 200
MAX_POOL = 64
MAX_CANDIDATES = 24

_LOCK = asyncio.Lock()
_MUTATING = False


def _scrape(settings: dict) -> int:
    if not settings.get("sources"):
        return 0
    try:
        bench.save_settings(settings)
        saved = []
        seen = set()
        for item in (
            exit_state._read(bench.EXITS, [])
            + exit_state.load_nodes()
            + exit_state._read(exit_state.TESTED, [])
        ):
            label = item.get("label")
            if label and label not in seen and item.get("outbound"):
                seen.add(label)
                saved.append({"label": label, "outbound": item["outbound"]})
        exit_state._write(exit_state.SAVED_ALL, saved)
        result = subprocess.run(
            [
                sys.executable,
                exit_state.TOOL,
                "scrape",
                "--sources",
                bench.SOURCES,
                "--output",
                bench.PROPOSED,
                "--saved",
                exit_state.SAVED_ALL,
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
    proposed = exit_state._read(bench.PROPOSED, [])
    fresh = [
        p
        for p in proposed
        if p.get("label") and p["label"] not in known and p.get("outbound")
    ]
    random.shuffle(fresh)
    return fresh[:limit]


def _run_bench(entries: list[dict], report_dir: str, timeout: int) -> dict:
    exit_state._write(exit_state.BENCH_SET, entries)
    command = [
        sys.executable,
        exit_state.TOOL,
        "bench",
        "--exits",
        exit_state.BENCH_SET,
        "--report-dir",
        report_dir,
        "--xray",
        exit_state.XRAY,
        "--timeout",
        str(timeout),
    ]
    targets = exit_state._targets_file()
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
    report = exit_state._read(
        os.path.join(report_dir, "latest.json"), {"results": []}
    )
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
        node["coverage"] = sum(
            1 for k, v in checks.items() if exit_policy._ok(k, v)
        )
        latency = item.get("latency_s")
        if isinstance(latency, (int, float)) and len(checks) >= 3:
            node["speed"] = round(float(latency), 2)
        node["country"] = item.get("country") or node.get("country")
        if item.get("ip"):
            node["egress_country"] = str(item.get("country") or "").split("/")[0]
        node["ip"] = item.get("ip") or node.get("ip")
        if item.get("google_geo"):
            node["google_geo"] = item["google_geo"]
        node["seen"] = exit_state.now_iso()
    return pool


def _merge_candidates(
    pool: list[dict], candidates: list[dict], results: list[dict], limit: int
) -> list[dict]:
    """Add candidates that passed at least one service; keep the pool bounded."""
    passed = {}
    for item in results:
        checks = item.get("checks") or {}
        score = sum(1 for k, v in checks.items() if exit_policy._ok(k, v))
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
            "server": exit_state.node_server(cand),
            "cc": cand.get("cc") or "?",
            "outbound": cand["outbound"],
            "checks": checks,
            "coverage": score,
            "seen": exit_state.now_iso(),
        }
        if geo_by_label.get(label):
            node["google_geo"] = geo_by_label[label]
        pool.append(node)
    pool = [n for n in pool if n.get("coverage", 0) > 0]
    pool.sort(key=lambda n: n.get("coverage", 0), reverse=True)
    return pool[:limit]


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
        if (
            purity.get("ip") == ip
            and now - purity.get("ts", 0) < exit_policy.PURITY_TTL
        ):
            continue
        try:
            row = json.loads(
                urllib.request.urlopen(
                    exit_policy.PURITY_URL.format(ip=ip), timeout=8
                ).read()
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
    cached = exit_state._read(exit_state.VPS_GEO, {})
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
            exit_state._write(exit_state.VPS_GEO, cached)
    except Exception as exc:
        logger.info("vps geo lookup failed: %s", exc)
    return cached


def _probe_bot_url(url: str) -> int | None:
    try:
        out = subprocess.run(
            [
                sys.executable,
                os.path.join(os.path.dirname(exit_state.TOOL), "browser_probe.py"),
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
    targets = {
        t.get("name"): t.get("url")
        for t in exit_state._read(bench.TARGETS, [])
    }
    url = targets.get(sid)
    if not url:
        return None
    if sync:
        exit_config.sync_probe_proxy(routing, node["label"])
    status = _probe_bot_url(url)
    if status != 200:
        status = _probe_bot_url(url)
    node.setdefault("bot", {})[sid] = status
    node.setdefault("checks", {})[sid] = status
    node["seen"] = exit_state.now_iso()
    node["coverage"] = sum(
        1
        for k, v in (node.get("checks") or {}).items()
        if exit_policy._ok(k, v)
    )
    logger.info("byparr probe %s via %s -> %s", sid, node["label"], status)
    return status


def probe_bot_node(node: dict, routing: dict) -> None:
    """Browser-probe every bot-protected service through this node's exit."""
    exit_config.sync_probe_proxy(routing, node["label"])
    for sid in exit_policy.BOT_SERVICES:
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
        for sid in exit_policy.BOT_SERVICES:
            state = (routing.get("services") or {}).get(sid) or {}
            await _find_working_bot_exit(
                sid, state, by_label, routing, len(by_label)
            )
    exit_state._write(exit_state.NODES, pool)


async def full_refresh(reason: str = "schedule") -> dict:
    """Scrape, benchmark the pool plus candidates, reconcile, apply."""
    global _MUTATING
    if _LOCK.locked():
        logger.info("exit refresh already running; skipping (%s)", reason)
        return exit_state.load_routing()
    async with _LOCK:
        _MUTATING = True
        try:
            exit_state.ensure_targets()
            settings = bench.load_settings()
            pool = exit_state._seed_pool()
            logger.info(
                "exit refresh starting (%s): %d pool nodes", reason, len(pool)
            )
            await asyncio.to_thread(_scrape, settings)
            candidates = _candidates(
                pool, int(settings.get("max_proposed", MAX_CANDIDATES))
            )
            entries = pool + candidates
            report = await asyncio.to_thread(
                _run_bench, entries, exit_state.DIR, 6
            )
            results = report.get("results", [])
            pool = _apply_report(pool, results)
            tested = {
                t.get("label"): t
                for t in exit_state._read(exit_state.TESTED, [])
                if t.get("label")
            }
            for cand in candidates:
                if cand.get("label"):
                    tested[cand["label"]] = cand
            tested_list = list(tested.values())[-300:]
            exit_state._write(exit_state.TESTED, tested_list)
            pool = _merge_candidates(pool, candidates, results, MAX_POOL)
            exit_state._write(exit_state.NODES, pool)
            exit_state._write(
                exit_state.MATRIX,
                {"generated": report.get("generated"), "results": results},
            )
            _enrich_geo(pool)
            _enrich_purity(pool)
            exit_state._write(exit_state.NODES, pool)
            await probe_bot_services(pool, exit_state.load_routing())
            routing = exit_policy.reconcile(pool, settings)
            routing["last_full"] = exit_state.now_iso()
            routing["last_reason"] = reason
            settings["last_run"] = routing["last_full"]
            try:
                bench.save_settings(settings)
            except Exception:
                pass
            exit_state._write(exit_state.ROUTING, routing)
            await exit_config.apply_routing(pool, routing)
            logger.info("exit refresh done: %d nodes", len(pool))
            return routing
        finally:
            _MUTATING = False


def _service_urls() -> dict:
    targets = exit_state._read(bench.TARGETS, [])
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
        pool = exit_state.load_nodes()
        routing = exit_state.load_routing()
        exit_state.ensure_targets()
        by_label = {n["label"]: n for n in pool}
        active = {}
        for sid, state in routing.get("services", {}).items():
            label = state.get("active")
            if label and label in by_label:
                active[sid] = label
        if not active:
            return
        nodes = {label: by_label[label] for label in set(active.values())}
        health_dir = os.path.join(exit_state.DIR, "health")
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
            if sid in exit_policy.BOT_SERVICES:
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
            if exit_policy._ok(sid, status):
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
            if exit_policy._ok(sid, retry_status):
                continue
            backup = next(
                (
                    b
                    for b in state.get("backups") or []
                    if b in by_label
                    and exit_policy._service_ok(by_label[b], sid)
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
            exit_state._write(exit_state.NODES, pool)
        if changed:
            routing = exit_policy.reconcile(pool, settings)
            routing["last_health"] = exit_state.now_iso()
            exit_state._write(exit_state.ROUTING, routing)
            await exit_config.apply_routing(pool, routing)
            asyncio.create_task(full_refresh("failover"))


async def tick() -> None:
    """Scheduler entry: full refresh every interval_hours, health checks between."""
    try:
        settings = bench.load_settings()
        if not settings.get("enabled"):
            return
        routing = exit_state.load_routing()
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
        health_every = max(
            1, float(settings.get("health_minutes", 5))
        ) * 60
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
            routing["last_health"] = exit_state.now_iso()
            exit_state._write(exit_state.ROUTING, routing)
            asyncio.create_task(health_check())
    except Exception as exc:
        logger.warning("exit routing tick failed: %s", exc)


def refresh_node(label: str) -> dict:
    """Re-test one node synchronously and persist the result."""
    pool = exit_state.load_nodes()
    node = next((n for n in pool if n["label"] == label), None)
    if node is None:
        return {"error": "node not found"}
    node_dir = os.path.join(exit_state.DIR, "node")
    os.makedirs(node_dir, exist_ok=True)
    report = _run_bench([node], node_dir, 8)
    pool = _apply_report(pool, report.get("results", []))
    node = next((n for n in pool if n["label"] == label), node)
    probe_bot_node(node, exit_state.load_routing())
    exit_state._write(exit_state.NODES, pool)
    exit_policy.reconcile(pool, bench.load_settings())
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
    pool = exit_state.load_nodes()
    by_label = {n["label"]: n for n in pool}
    routing = exit_state.load_routing()
    names = _display_names(pool)

    def node_info(node: dict, sid: str) -> dict:
        checks = node.get("checks") or {}
        geo = node.get("geo") or {}
        return {
            "label": node["label"],
            "name": names.get(node["label"], node["label"]),
            "server": node.get("server") or exit_state.node_server(node),
            "country": geo.get("country")
            or node.get("country")
            or node.get("cc")
            or "?",
            "google_country": exit_policy._google_country(node) or None,
            "city": geo.get("city"),
            "lat": geo.get("lat"),
            "lon": geo.get("lon"),
            "coverage": node.get("coverage", 0),
            "speed": node.get("speed"),
            "online": exit_policy._service_ok(node, sid),
            "services": {
                k: exit_policy._service_ok(node, k) for k in checks
            },
        }

    services = []
    for svc in exit_state.load_services():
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
                "mode": exit_state.get_mode(routing, svc["id"]),
                "country": exit_state.service_country(svc, state),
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
            "server": n.get("server") or exit_state.node_server(n),
            "country": (n.get("geo") or {}).get("country")
            or n.get("country")
            or n.get("cc")
            or "?",
            "google_country": exit_policy._google_country(n) or None,
            "city": (n.get("geo") or {}).get("city"),
            "lat": (n.get("geo") or {}).get("lat"),
            "lon": (n.get("geo") or {}).get("lon"),
            "coverage": n.get("coverage", 0),
            "speed": n.get("speed"),
            "online": n.get("coverage", 0) > 0,
            "services": {
                k: exit_policy._ok(k, v)
                for k, v in (n.get("checks") or {}).items()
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
