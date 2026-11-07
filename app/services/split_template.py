"""Split-tunnel rules for the sing-box subscription template.

The panel serves sing-box subscriptions from a template file. This service owns
the CN-direct rules inside that template: domains and rule-sets that bypass the
proxy, plus the DNS split. Settings live under ``/var/lib/marzneshin`` and the
generated template is written to the custom templates directory.
"""

import json
import logging
import os

logger = logging.getLogger(__name__)

DIR = "/var/lib/marzneshin"
SETTINGS = os.path.join(DIR, "split.json")
OUT = os.path.join(DIR, "templates", "sing-box.json")
BASE = os.path.join(os.path.dirname(os.path.dirname(__file__)), "templates", "sing-box.json")

DEFAULT = {
    "enabled": True,
    "preset_enabled": False,
    "cn_domains": [
        ".cn",
        "edu.cn",
        "net.cn",
        "org.cn",
        "njxzc.17gz.org",
        "njxzc.edu.cn",
        "aetc.cn",
    ],
    "cn_rule_sets": [
        "geosite-tencent",
        "geosite-alibaba",
        "geosite-pinduoduo",
        "geosite-58tongcheng",
        "geosite-meituan",
        "geosite-cn",
        "geoip-cn",
    ],
    "dns_cn": "https://223.5.5.5/dns-query",
    "dns_remote": "https://1.1.1.2/dns-query",
    "dns_local": "local",
    "dns_strategy": "prefer_ipv4",
    "final": "proxy",
}


def _ensure():
    os.makedirs(os.path.dirname(OUT), exist_ok=True)


def load() -> dict:
    settings = json.loads(json.dumps(DEFAULT))
    try:
        with open(SETTINGS, encoding="utf-8") as handle:
            settings.update(json.load(handle))
    except Exception:
        pass
    return settings


def save(settings: dict) -> dict:
    _ensure()
    current = load()
    current.update(settings)
    current["cn_domains"] = [
        d.strip() for d in current.get("cn_domains", []) if d and d.strip()
    ]
    current["cn_rule_sets"] = [
        r.strip() for r in current.get("cn_rule_sets", []) if r and r.strip()
    ]
    tmp = SETTINGS + ".tmp"
    with open(tmp, "w", encoding="utf-8") as handle:
        json.dump(current, handle, indent=2)
    os.replace(tmp, SETTINGS)
    generate(current)
    return current


def build(settings: dict) -> dict:
    with open(BASE, encoding="utf-8") as handle:
        config = json.load(handle)

    preset_on = bool(settings.get("enabled")) and bool(settings.get("preset_enabled"))
    domains = settings.get("cn_domains") or []
    rule_sets = settings.get("cn_rule_sets") or []

    dns = config.setdefault("dns", {})
    servers = []
    if preset_on and domains:
        servers.append(
            {
                "tag": "dns-cn",
                "address": settings.get("dns_cn") or "https://223.5.5.5/dns-query",
                "detour": "direct",
            }
        )
    servers.append(
        {
            "tag": "dns-remote",
            "address": settings.get("dns_remote") or "https://1.1.1.2/dns-query",
            "detour": "proxy",
        }
    )
    servers.append(
        {
            "tag": "dns-local",
            "address": settings.get("dns_local") or "local",
            "detour": "direct",
        }
    )
    dns["servers"] = servers

    dns_rules = []
    if preset_on:
        for tag in rule_sets:
            dns_rules.append({"rule_set": tag, "server": "dns-cn"})
        if domains:
            dns_rules.append({"domain_suffix": domains, "server": "dns-cn"})
    dns_rules.append({"outbound": "any", "server": "dns-local"})
    dns["rules"] = dns_rules
    dns["final"] = "dns-remote"
    dns["strategy"] = settings.get("dns_strategy") or "prefer_ipv4"

    route = config.setdefault("route", {})
    route_rules = [{"protocol": "dns", "outbound": "dns-out"}]
    if preset_on:
        if domains:
            route_rules.append({"domain_suffix": domains, "outbound": "direct"})
        if rule_sets:
            route_rules.append({"rule_set": rule_sets, "outbound": "direct"})
    route_rules.append({"ip_is_private": True, "outbound": "direct"})
    route["rules"] = route_rules
    route["final"] = settings.get("final") or "proxy"
    return config


def generate(settings: dict | None = None) -> dict:
    settings = settings or load()
    config = build(settings)
    _ensure()
    tmp = OUT + ".tmp"
    with open(tmp, "w", encoding="utf-8") as handle:
        json.dump(config, handle, indent=2)
    os.replace(tmp, OUT)
    logger.info("split template written to %s", OUT)
    return config


def preview() -> dict:
    return build(load())
