"""Split-tunnel rules for the sing-box subscription template.

Owns the CN-direct preset: domains and rule-sets that bypass the proxy, plus
the DNS split. Settings live under ``/var/lib/marzneshin`` and the generated
template is written to the custom templates directory.
"""

import json
import logging
import os

logger = logging.getLogger(__name__)

DIR = "/var/lib/marzneshin"
SETTINGS = os.path.join(DIR, "split.json")
OUT = os.path.join(DIR, "templates", "sing-box.json")
BASE = os.path.join(os.path.dirname(os.path.dirname(__file__)), "templates", "sing-box.json")
SCHEMA = 2

GEOSITE = "https://raw.githubusercontent.com/SagerNet/sing-geosite/rule-set/"

RULE_SET_DEFS = {
    "geosite-cn": {
        "label": "All CN domains (geosite-cn)",
        "type": "remote",
        "format": "binary",
        "url": GEOSITE + "geosite-cn.srs",
        "download_detour": "proxy",
    },
    "geosite-geolocation-cn": {
        "label": "CN geolocation domains",
        "type": "remote",
        "format": "binary",
        "url": GEOSITE + "geosite-geolocation-cn.srs",
        "download_detour": "proxy",
    },
    "geosite-alibaba": {
        "label": "Alibaba / Alipay",
        "type": "remote",
        "format": "binary",
        "url": GEOSITE + "geosite-alibaba.srs",
        "download_detour": "proxy",
    },
    "geosite-tencent": {
        "label": "Tencent / WeChat",
        "type": "remote",
        "format": "binary",
        "url": GEOSITE + "geosite-tencent.srs",
        "download_detour": "proxy",
    },
    "geosite-pinduoduo": {
        "label": "Pinduoduo",
        "type": "remote",
        "format": "binary",
        "url": GEOSITE + "geosite-pinduoduo.srs",
        "download_detour": "proxy",
    },
    "geosite-58tongcheng": {
        "label": "58 Tongcheng",
        "type": "remote",
        "format": "binary",
        "url": GEOSITE + "geosite-58tongcheng.srs",
        "download_detour": "proxy",
    },
    "geosite-meituan": {
        "label": "Meituan / Dianping",
        "type": "remote",
        "format": "binary",
        "url": GEOSITE + "geosite-meituan.srs",
        "download_detour": "proxy",
    },
    "geoip-cn": {
        "label": "CN IP ranges (geoip-cn)",
        "type": "remote",
        "format": "binary",
        "url": "https://raw.githubusercontent.com/SagerNet/sing-geoip/rule-set/geoip-cn.srs",
        "download_detour": "proxy",
    },
}

DEFAULT_DOMAINS = [
    ".cn",
    "edu.cn",
    "net.cn",
    "org.cn",
    "njxzc.17gz.org",
    "njxzc.edu.cn",
    "aetc.cn",
    # original cn-extra inline list
    "utdid.com",
    "alipay.net",
    "alipay-cloud.com",
    "alipay-inc.com",
    "alibabacloud.com",
    "aliyuncs.com",
    "alibaba-inc.net",
    "antsharecloud.com",
    "tmall.hk",
    "wechatpay.com",
    "weixincdn.com",
    "datong.com",
    "mqq.com",
    "vod.tencentapi.com",
]

DEFAULT_RULE_SETS = list(RULE_SET_DEFS)

DEFAULT = {
    "enabled": True,
    "preset_enabled": False,
    "schema": SCHEMA,
    "cn_domains": DEFAULT_DOMAINS,
    "cn_rule_sets": DEFAULT_RULE_SETS,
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
            stored = json.load(handle)
        settings.update(stored)
        if stored.get("schema") != SCHEMA:
            domains = list(dict.fromkeys(settings.get("cn_domains", []) + DEFAULT_DOMAINS))
            rule_sets = list(
                dict.fromkeys(settings.get("cn_rule_sets", []) + DEFAULT_RULE_SETS)
            )
            settings.update(
                {
                    "schema": SCHEMA,
                    "cn_domains": domains,
                    "cn_rule_sets": rule_sets,
                }
            )
            _write_settings(settings)
    except FileNotFoundError:
        pass
    except Exception as exc:
        logger.warning("split settings unreadable: %s", exc)
    return settings


def _write_settings(settings: dict) -> None:
    _ensure()
    tmp = SETTINGS + ".tmp"
    with open(tmp, "w", encoding="utf-8") as handle:
        json.dump(settings, handle, indent=2)
    os.replace(tmp, SETTINGS)


def save(settings: dict) -> dict:
    current = load()
    current.update(settings)
    current["schema"] = SCHEMA
    current["cn_domains"] = [
        d.strip() for d in current.get("cn_domains", []) if d and d.strip()
    ]
    current["cn_rule_sets"] = [
        r for r in current.get("cn_rule_sets", []) if r in RULE_SET_DEFS
    ]
    _write_settings(current)
    generate(current)
    return current


def build(settings: dict) -> dict:
    with open(BASE, encoding="utf-8") as handle:
        config = json.load(handle)

    preset_on = bool(settings.get("enabled")) and bool(settings.get("preset_enabled"))
    domains = settings.get("cn_domains") or []
    rule_sets = [r for r in settings.get("cn_rule_sets") or [] if r in RULE_SET_DEFS]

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
    route["rule_set"] = (
        [
            {key: value for key, value in defn.items() if key != "label"}
            | {"tag": tag}
            for tag, defn in RULE_SET_DEFS.items()
            if tag in rule_sets
        ]
        if preset_on
        else []
    )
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


def options() -> list[dict]:
    return [
        {"tag": tag, "label": defn["label"]}
        for tag, defn in RULE_SET_DEFS.items()
    ]
