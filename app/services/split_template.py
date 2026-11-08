"""Split-tunnel presets for the sing-box subscription template.

Each region preset (China, Iran, Russia) holds domains and rule-sets that
bypass the proxy. Settings live under ``/var/lib/marzneshin`` and the generated
template is written to the custom templates directory.
"""

import json
import logging
import os

logger = logging.getLogger(__name__)

DIR = "/var/lib/marzneshin"
SETTINGS = os.path.join(DIR, "split.json")
OUT = os.path.join(DIR, "templates", "sing-box.json")
BASE = os.path.join(
    os.path.dirname(os.path.dirname(__file__)), "templates", "sing-box.json"
)
SCHEMA = 3

GEOSITE = "https://raw.githubusercontent.com/SagerNet/sing-geosite/rule-set/"
GEOIP = "https://raw.githubusercontent.com/SagerNet/sing-geoip/rule-set/"

RULE_SET_DEFS = {
    # China
    "geosite-cn": ("cn", "All CN domains", GEOSITE + "geosite-cn.srs"),
    "geosite-geolocation-cn": (
        "cn",
        "CN geolocation domains",
        GEOSITE + "geosite-geolocation-cn.srs",
    ),
    "geosite-alibaba": (
        "cn",
        "Alibaba / Alipay",
        GEOSITE + "geosite-alibaba.srs",
    ),
    "geosite-tencent": (
        "cn",
        "Tencent / WeChat",
        GEOSITE + "geosite-tencent.srs",
    ),
    "geosite-pinduoduo": (
        "cn",
        "Pinduoduo",
        GEOSITE + "geosite-pinduoduo.srs",
    ),
    "geosite-58tongcheng": (
        "cn",
        "58 Tongcheng",
        GEOSITE + "geosite-58tongcheng.srs",
    ),
    "geosite-meituan": (
        "cn",
        "Meituan / Dianping",
        GEOSITE + "geosite-meituan.srs",
    ),
    "geoip-cn": ("cn", "CN IP ranges", GEOIP + "geoip-cn.srs"),
    # Iran
    "geosite-category-ir": (
        "ir",
        "Iranian sites",
        GEOSITE + "geosite-category-ir.srs",
    ),
    "geoip-ir": ("ir", "Iran IP ranges", GEOIP + "geoip-ir.srs"),
    # Russia
    "geosite-category-ru": (
        "ru",
        "Russian sites",
        GEOSITE + "geosite-category-ru.srs",
    ),
    "geoip-ru": ("ru", "Russia IP ranges", GEOIP + "geoip-ru.srs"),
}

REGIONS = {
    "cn": {"name": "China", "flag": "🇨🇳"},
    "ir": {"name": "Iran", "flag": "🇮🇷"},
    "ru": {"name": "Russia", "flag": "🇷🇺"},
}

CN_DOMAINS = [
    ".cn",
    "edu.cn",
    "net.cn",
    "org.cn",
    "njxzc.17gz.org",
    "njxzc.edu.cn",
    "aetc.cn",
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

IR_DOMAINS = [
    ".ir",
    "digikala.com",
    "aparat.com",
    "varzesh3.com",
    "divar.ir",
    "shad.ir",
    "irancell.ir",
    "mci.ir",
    "bmi.ir",
    "tejaratbank.ir",
    "bankmellat.ir",
    "refah-bank.ir",
    "snapp.ir",
    "tapsi.ir",
    "torob.com",
    "filimo.com",
    "namava.ir",
    "zoomg.ir",
    "khabaronline.ir",
    "isna.ir",
    "irna.ir",
    "mehrnews.com",
    "beytoote.com",
    "shomaresh.ir",
    "irnic.ir",
]

RU_DOMAINS = [
    ".ru",
    ".su",
    "xn--p1ai",
    "yandex.ru",
    "ya.ru",
    "yastatic.net",
    "yandex.net",
    "vk.com",
    "vk.ru",
    "vkvideo.ru",
    "ok.ru",
    "mail.ru",
    "rambler.ru",
    "dzen.ru",
    "rutube.ru",
    "kinopoisk.ru",
    "ozon.ru",
    "wildberries.ru",
    "avito.ru",
    "2gis.ru",
    "sber.ru",
    "sberbank.ru",
    "tinkoff.ru",
    "alfabank.ru",
    "gosuslugi.ru",
    "mos.ru",
    "nalog.ru",
    "cbr.ru",
    "mts.ru",
    "beeline.ru",
    "megafon.ru",
    "tele2.ru",
    "rt.ru",
    "rostelecom.ru",
    "lenta.ru",
    "ria.ru",
    "rbc.ru",
    "kommersant.ru",
    "gazeta.ru",
    "tass.ru",
]

DEFAULT_PRESETS = {
    "cn": {
        "enabled": False,
        "domains": CN_DOMAINS,
        "rule_sets": [k for k, v in RULE_SET_DEFS.items() if v[0] == "cn"],
    },
    "ir": {
        "enabled": False,
        "domains": IR_DOMAINS,
        "rule_sets": ["geosite-category-ir", "geoip-ir"],
    },
    "ru": {
        "enabled": False,
        "domains": RU_DOMAINS,
        "rule_sets": ["geosite-category-ru", "geoip-ru"],
    },
}

DEFAULT = {
    "enabled": True,
    "schema": SCHEMA,
    "presets": DEFAULT_PRESETS,
    "dns_cn": "https://223.5.5.5/dns-query",
    "dns_remote": "https://1.1.1.2/dns-query",
    "dns_local": "local",
    "dns_strategy": "prefer_ipv4",
    "final": "proxy",
}


def _host(value: str | None) -> str:
    value = (value or "").strip()
    for prefix in ("https://", "http://", "tls://", "quic://"):
        if value.startswith(prefix):
            value = value[len(prefix) :]
    return value.split("/")[0].split(":")[0] or "1.1.1.2"


def _ensure():
    os.makedirs(os.path.dirname(OUT), exist_ok=True)


def load() -> dict:
    settings = json.loads(json.dumps(DEFAULT))
    try:
        with open(SETTINGS, encoding="utf-8") as handle:
            stored = json.load(handle)
    except FileNotFoundError:
        return settings
    except Exception as exc:
        logger.warning("split settings unreadable: %s", exc)
        return settings

    settings.update({k: v for k, v in stored.items() if k != "presets"})
    presets = json.loads(json.dumps(DEFAULT_PRESETS))
    if stored.get("schema") == SCHEMA and isinstance(
        stored.get("presets"), dict
    ):
        for region, preset in stored["presets"].items():
            if region in presets and isinstance(preset, dict):
                presets[region].update(
                    {
                        "enabled": bool(preset.get("enabled")),
                        "domains": [
                            d
                            for d in preset.get("domains", [])
                            if isinstance(d, str)
                        ],
                        "rule_sets": [
                            r
                            for r in preset.get("rule_sets", [])
                            if r in RULE_SET_DEFS
                            and RULE_SET_DEFS[r][0] == region
                        ],
                    }
                )
    else:
        # migrate the old single CN preset
        presets["cn"].update(
            {
                "enabled": bool(stored.get("preset_enabled")),
                "domains": stored.get("cn_domains") or CN_DOMAINS,
                "rule_sets": stored.get("cn_rule_sets")
                or [k for k, v in RULE_SET_DEFS.items() if v[0] == "cn"],
            }
        )
    settings["presets"] = presets
    settings["schema"] = SCHEMA
    return settings


def save(settings: dict) -> dict:
    current = load()
    incoming = settings.get("presets") or {}
    for region in REGIONS:
        preset = incoming.get(region) or {}
        current["presets"][region] = {
            "enabled": bool(preset.get("enabled")),
            "domains": [
                d.strip()
                for d in preset.get("domains", [])
                if isinstance(d, str) and d.strip()
            ],
            "rule_sets": [
                r
                for r in preset.get("rule_sets", [])
                if r in RULE_SET_DEFS and RULE_SET_DEFS[r][0] == region
            ],
        }
    for key in (
        "enabled",
        "dns_cn",
        "dns_remote",
        "dns_local",
        "dns_strategy",
        "final",
    ):
        if key in settings:
            current[key] = settings[key]
    current["schema"] = SCHEMA
    _write_settings(current)
    generate(current)
    return current


def _write_settings(settings: dict) -> None:
    _ensure()
    tmp = SETTINGS + ".tmp"
    with open(tmp, "w", encoding="utf-8") as handle:
        json.dump(settings, handle, indent=2)
    os.replace(tmp, SETTINGS)


def build(settings: dict) -> dict:
    with open(BASE, encoding="utf-8") as handle:
        config = json.load(handle)

    active = [
        preset
        for preset in (settings.get("presets") or {}).values()
        if preset.get("enabled")
    ]
    domains = []
    rule_sets = []
    for preset in active:
        for domain in preset.get("domains") or []:
            if domain not in domains:
                domains.append(domain)
        for tag in preset.get("rule_sets") or []:
            if tag in RULE_SET_DEFS and tag not in rule_sets:
                rule_sets.append(tag)

    dns = config.setdefault("dns", {})
    servers = []
    if active:
        servers.append(
            {
                "type": "https",
                "tag": "dns-cn",
                "server": _host(settings.get("dns_cn")),
                "detour": "direct",
            }
        )
    servers.append(
        {
            "type": "https",
            "tag": "dns-remote",
            "server": _host(settings.get("dns_remote")),
            "detour": "proxy",
        }
    )
    servers.append({"type": "local", "tag": "dns-local"})
    dns["servers"] = servers

    dns_rules = []
    for tag in rule_sets:
        dns_rules.append({"rule_set": tag, "server": "dns-cn"})
    if domains:
        dns_rules.append({"domain_suffix": domains, "server": "dns-cn"})
    dns["rules"] = dns_rules
    dns["final"] = "dns-remote"
    dns["strategy"] = settings.get("dns_strategy") or "prefer_ipv4"

    route = config.setdefault("route", {})
    route["rule_set"] = [
        {
            "tag": tag,
            "type": "remote",
            "format": "binary",
            "url": RULE_SET_DEFS[tag][2],
            "download_detour": "proxy",
        }
        for tag in rule_sets
    ]
    route_rules = [
        {"action": "sniff"},
        {"protocol": "dns", "action": "hijack-dns"},
    ]
    if domains:
        route_rules.append(
            {"domain_suffix": domains, "action": "route", "outbound": "direct"}
        )
    if rule_sets:
        route_rules.append(
            {"rule_set": rule_sets, "action": "route", "outbound": "direct"}
        )
    route_rules.append(
        {"ip_is_private": True, "action": "route", "outbound": "direct"}
    )
    route["rules"] = route_rules
    route["default_domain_resolver"] = {
        "server": "dns-cn" if active else "dns-local"
    }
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


def options() -> dict:
    return {
        "regions": [
            {
                "id": region,
                "name": meta["name"],
                "flag": meta["flag"],
                "rule_sets": [
                    tag for tag, v in RULE_SET_DEFS.items() if v[0] == region
                ],
            }
            for region, meta in REGIONS.items()
        ],
        "rule_sets": [
            {"tag": tag, "region": v[0], "label": v[1]}
            for tag, v in RULE_SET_DEFS.items()
        ],
    }
