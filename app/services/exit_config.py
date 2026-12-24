"""Xray/Hysteria config generation and push for exit routing."""

import asyncio
import hashlib
import json
import logging
import os
import subprocess
import time

import yaml

from app import nyawitnode
from app.services import exit_bench as bench
from app.services import exit_policy, exit_state

logger = logging.getLogger(__name__)

CONFIG_FORMAT_JSON = 1
CONFIG_FORMAT_YAML = 2
PROBE_PORT = 20000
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
PROBE_CONFIG = os.path.join(exit_state.DIR, "probe-xray.json")
_PROBE_PROC = None


def _service_domains() -> dict:
    return {s["id"]: s["domains"] for s in exit_state.load_services()}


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
            for e in exit_state._read(bench.EXITS, [])
            if str(e.get("label", "")).startswith("current")
        ),
        None,
    )
    used = {}
    for svc in exit_state.load_services():
        sid = svc["id"]
        state = routing["services"].get(sid) or {}
        mode = exit_state.get_mode(routing, sid)
        required = exit_policy._required_country(svc, state)
        if required and mode != "oversee":
            continue
        labels = (
            [current_label]
            if mode == "current"
            else [state.get("active")] + list(state.get("backups") or [])
        )
        for label in labels:
            if label and label in by_label and label not in used:
                if required and not exit_policy._qualifies(
                    by_label[label], required
                ):
                    continue
                used[label] = by_label[label]
    order = sorted(
        used, key=lambda l: by_label[l].get("coverage", 0), reverse=True
    )
    for label in order:
        node = by_label[label]
        outbound = dict(node["outbound"])
        outbound["tag"] = exit_state.node_tag(label)
        outbounds.append(outbound)

    old_rules = [
        r
        for r in config.get("routing", {}).get("rules", [])
        if not (r.get("outboundTag") or "").startswith("exit")
    ]
    rules = []
    for svc in exit_state.load_services():
        sid = svc["id"]
        state = routing["services"].get(sid) or {}
        mode = exit_state.get_mode(routing, sid)
        required = exit_policy._required_country(svc, state)
        if required:
            if mode != "oversee":
                # machine exit cannot satisfy the required country
                continue
            label = state.get("active")
            if not label:
                continue
            if not exit_policy._qualifies(by_label.get(label), required):
                raise ValueError(
                    f"service {sid} requires country {required}; "
                    f"exit {label} is "
                    f"{exit_policy._node_country(by_label.get(label)) or 'unknown'}"
                )
        else:
            label = current_label if mode == "current" else state.get("active")
        if not label or label not in used:
            continue
        rules.append(
            {
                "type": "field",
                "domain": [f"domain:{d}" for d in domains[sid]],
                "outboundTag": exit_state.node_tag(label),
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
    for svc in exit_state.load_services():
        sid = svc["id"]
        state = routing["services"].get(sid) or {}
        if exit_state.get_mode(routing, sid) != "oversee" or not state.get(
            "active"
        ):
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
    pool = exit_state.load_nodes()
    by_label = {n["label"]: n for n in pool}
    if label and label in by_label:
        return by_label[label].get("outbound")
    for sid in ("claude", "chatgpt", "grok", "copilot"):
        state = routing.get("services", {}).get(sid) or {}
        if exit_state.get_mode(routing, sid) != "oversee":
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
        exit_state._write(PROBE_CONFIG, config)
        if _PROBE_PROC is not None and _PROBE_PROC.poll() is None:
            _PROBE_PROC.terminate()
            try:
                _PROBE_PROC.wait(timeout=5)
            except Exception:
                _PROBE_PROC.kill()
        _PROBE_PROC = subprocess.Popen(
            [exit_state.XRAY, "run", "-config", PROBE_CONFIG],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        logger.info("byparr probe proxy synced")
    except Exception as exc:
        logger.warning("cannot start byparr probe proxy: %s", exc)


async def apply_routing(pool: list[dict], routing: dict) -> bool:
    exit_policy._enforce_required_countries(pool, routing)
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
            exit_state._write(exit_state.ROUTING, routing)
        return True
    backup = os.path.join(
        exit_state.DIR, f"config-{int(time.time())}.json"
    )
    try:
        exit_state._write(backup, config)
    except Exception:
        pass
    if not await _push_config(patched):
        return False
    # the backend restart wiped the in-memory inbound users
    await nyawitnode.operations.resync_users()
    await _push_hysteria_routing(routing)
    routing["config_hash"] = digest
    routing["applied"] = exit_state.now_iso()
    exit_state._write(exit_state.ROUTING, routing)
    sync_probe_proxy(routing)
    logger.info("exit routing applied")
    return True
