"""Google's own country view of an exit.

The panel ranks exits with ipinfo/ipquery, but Google Play decides the
storefront from Google's IP geolocation. These probes read that view through
an exit's SOCKS listener: the google.com html ``lang`` attribute and the
default region in the play.google.com footer.

Only the standard library is used so ``tools/exit_bench.py`` can load this
module standalone as well as inside the panel.
"""

from __future__ import annotations

import asyncio
import re
import subprocess
import time

CACHE_TTL = 6 * 3600
_CACHE: dict[str, tuple[float, dict]] = {}

_LANG_RE = re.compile(
    r'<html[^>]*\blang="([A-Za-z]{2,3}(?:-[A-Za-z0-9]+)*)"'
)
_REGION_RE = re.compile(r'<div class="yVZQTb">([^<]+)</div>')

DEFAULT_UA = (
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/141.0.0.0 Safari/537.36"
)

# Play footer region name -> ISO 3166-1 alpha-2. Covers the countries in the
# exit pool and the common storefronts; unknown names fall back to the lang
# region suffix.
_REGION_NAMES = {
    "singapore": "SG",
    "united states": "US",
    "united kingdom": "GB",
    "south africa": "ZA",
    "netherlands": "NL",
    "germany": "DE",
    "france": "FR",
    "italy": "IT",
    "spain": "ES",
    "canada": "CA",
    "australia": "AU",
    "japan": "JP",
    "south korea": "KR",
    "india": "IN",
    "indonesia": "ID",
    "malaysia": "MY",
    "thailand": "TH",
    "vietnam": "VN",
    "philippines": "PH",
    "taiwan": "TW",
    "hong kong": "HK",
    "china": "CN",
    "brazil": "BR",
    "mexico": "MX",
    "argentina": "AR",
    "chile": "CL",
    "colombia": "CO",
    "peru": "PE",
    "switzerland": "CH",
    "austria": "AT",
    "sweden": "SE",
    "norway": "NO",
    "denmark": "DK",
    "finland": "FI",
    "poland": "PL",
    "portugal": "PT",
    "ireland": "IE",
    "belgium": "BE",
    "czechia": "CZ",
    "czech republic": "CZ",
    "romania": "RO",
    "turkey": "TR",
    "türkiye": "TR",
    "ukraine": "UA",
    "russia": "RU",
    "israel": "IL",
    "united arab emirates": "AE",
    "saudi arabia": "SA",
    "egypt": "EG",
    "nigeria": "NG",
    "kenya": "KE",
    "iran": "IR",
    "pakistan": "PK",
    "bangladesh": "BD",
    "sri lanka": "LK",
    "new zealand": "NZ",
    "greece": "GR",
    "hungary": "HU",
    "bulgaria": "BG",
    "serbia": "RS",
    "croatia": "HR",
    "slovenia": "SI",
    "slovakia": "SK",
    "lithuania": "LT",
    "latvia": "LV",
    "estonia": "EE",
    "moldova": "MD",
    "georgia": "GE",
    "armenia": "AM",
    "kazakhstan": "KZ",
    "uzbekistan": "UZ",
    "kyrgyzstan": "KG",
    "mongolia": "MN",
    "myanmar": "MM",
    "cambodia": "KH",
    "nepal": "NP",
    "qatar": "QA",
    "kuwait": "KW",
    "bahrain": "BH",
    "oman": "OM",
    "jordan": "JO",
    "lebanon": "LB",
    "iraq": "IQ",
    "morocco": "MA",
    "tunisia": "TN",
    "algeria": "DZ",
    "ghana": "GH",
    "ethiopia": "ET",
    "tanzania": "TZ",
    "uganda": "UG",
    "zimbabwe": "ZW",
    "zambia": "ZM",
    "mozambique": "MZ",
    "angola": "AO",
    "senegal": "SN",
    "cameroon": "CM",
}


def parse_lang(html: str) -> str:
    match = _LANG_RE.search(html or "")
    return match.group(1) if match else ""


def parse_play_region(html: str) -> str:
    match = _REGION_RE.search(html or "")
    if not match:
        return ""
    return match.group(1).split(" (", 1)[0].strip()


def country_from_lang(lang: str) -> str:
    if "-" not in (lang or ""):
        return ""
    return lang.rsplit("-", 1)[1].upper()


def country_from_region(region: str) -> str:
    return _REGION_NAMES.get((region or "").strip().lower(), "")


def build_geo(lang: str, play_region: str) -> dict:
    """Combine both probes; the Play storefront region wins when known."""
    return {
        "country": country_from_region(play_region)
        or country_from_lang(lang),
        "lang": lang,
        "play_region": play_region,
        "ts": time.time(),
    }


def _curl(proxy_url: str, url: str, timeout: float) -> str:
    try:
        result = subprocess.run(
            [
                "curl",
                "-sS",
                "--max-time",
                str(timeout),
                "-x",
                proxy_url,
                "-A",
                DEFAULT_UA,
                url,
            ],
            capture_output=True,
            text=True,
            timeout=timeout + 4,
        )
    except Exception:
        return ""
    return result.stdout or ""


def probe_sync(
    proxy_url: str,
    timeout: float = 15,
    cache_key: str | None = None,
    force: bool = False,
) -> dict:
    """Probe google.com and play.google.com through an exit SOCKS proxy."""
    key = cache_key or proxy_url
    now = time.time()
    if not force:
        hit = _CACHE.get(key)
        if hit and now - hit[0] < CACHE_TTL:
            return dict(hit[1])
    lang = parse_lang(_curl(proxy_url, "https://www.google.com/", timeout))
    region = parse_play_region(
        _curl(proxy_url, "https://play.google.com/store/apps", timeout)
    )
    geo = build_geo(lang, region)
    geo["ts"] = now
    _CACHE[key] = (now, geo)
    return dict(geo)


async def probe(
    proxy_url: str,
    timeout: float = 15,
    cache_key: str | None = None,
    force: bool = False,
) -> dict:
    return await asyncio.to_thread(
        probe_sync, proxy_url, timeout, cache_key, force
    )


def probe_port(
    port: int,
    timeout: float = 15,
    cache_key: str | None = None,
    force: bool = False,
) -> dict:
    return probe_sync(
        f"socks5h://127.0.0.1:{port}", timeout, cache_key, force
    )
