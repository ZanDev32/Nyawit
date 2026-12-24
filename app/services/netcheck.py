"""Client connection self-check: IP quality lookup and DNS leak responder."""

from __future__ import annotations

import asyncio
import ipaddress
import logging
import secrets
import socket
import struct
import time
from collections import OrderedDict
from typing import Any

import aiohttp
from fastapi import Request

from app.config.env import (
    DNS_LEAK_ANSWER_IP,
    DNS_LEAK_DOMAIN,
    DNS_LEAK_PORT,
)

logger = logging.getLogger(__name__)

_CACHE_TTL = 600.0
_CACHE_MAX = 1024
_HTTP_TIMEOUT = 5.0

_TOKEN_TTL = 300.0
_TOKEN_MAX = 4096
_TOKEN_MAX_IPS = 32
_QUERY_WINDOW_MAX = 16  # max probe queries rendered/checked per token

# High-censorship / split-rule countries: a resolver located here while the
# HTTP exit is elsewhere is a concrete DNS-leak signal.
_SPLIT_COUNTRIES = frozenset({"CN", "IR", "RU"})

# In-memory cache: ip -> (fetched_at_monotonic, dict)
_INTEL_CACHE: OrderedDict[str, tuple[float, dict[str, Any]]] = OrderedDict()

# Simple sliding-window limiter for *uncached* upstream intel calls so forged
# X-Forwarded-For headers cannot drain free-tier quotas.
_UPSTREAM_HITS: list[float] = []
_UPSTREAM_PER_MIN = 30


def _valid_ip(raw: str | None) -> str | None:
    if not raw:
        return None
    cand = raw.strip().split("%", 1)[0]
    try:
        return str(ipaddress.ip_address(cand))
    except ValueError:
        return None


def client_ip_from_request(request: Request) -> str:
    """Resolve visitor IP behind Cloudflare -> Traefik -> Uvicorn."""
    cf = _valid_ip(request.headers.get("cf-connecting-ip"))
    if cf:
        return cf
    xff = request.headers.get("x-forwarded-for", "")
    if xff:
        for part in xff.split(","):
            ip = _valid_ip(part)
            if ip:
                return ip
    xri = _valid_ip(request.headers.get("x-real-ip"))
    if xri:
        return xri
    if request.client and request.client.host:
        ip = _valid_ip(request.client.host)
        if ip:
            return ip
    return ""


def _is_global_ip(ip: str) -> bool:
    try:
        return ipaddress.ip_address(ip).is_global
    except ValueError:
        return False


def _allow_upstream() -> bool:
    now = time.monotonic()
    cutoff = now - 60.0
    while _UPSTREAM_HITS and _UPSTREAM_HITS[0] < cutoff:
        _UPSTREAM_HITS.pop(0)
    if len(_UPSTREAM_HITS) >= _UPSTREAM_PER_MIN:
        return False
    _UPSTREAM_HITS.append(now)
    return True


def merge_intel(
    ip: str,
    ipquery: dict[str, Any] | None,
    proxycheck: dict[str, Any] | None,
) -> dict[str, Any]:
    """Normalize and merge ipquery.io + proxycheck.io payloads for one IP."""
    sources: list[str] = []
    isp_info = (ipquery or {}).get("isp") or {}
    loc_info = (ipquery or {}).get("location") or {}
    risk_info = (ipquery or {}).get("risk") or {}

    pc_entry: dict[str, Any] = {}
    if proxycheck and proxycheck.get("status") == "ok":
        raw_entry = proxycheck.get(ip)
        if isinstance(raw_entry, dict):
            pc_entry = raw_entry
            sources.append("proxycheck")

    if ipquery and ipquery.get("ip"):
        sources.append("ipquery")

    country = loc_info.get("country") or pc_entry.get("country")
    country_code = (
        loc_info.get("country_code") or pc_entry.get("isocode") or ""
    ).upper() or None
    city = loc_info.get("city") or pc_entry.get("city")
    region = loc_info.get("state") or pc_entry.get("region")
    asn = isp_info.get("asn") or pc_entry.get("asn")
    org = isp_info.get("org") or pc_entry.get("organisation")
    isp = isp_info.get("isp") or pc_entry.get("provider")

    pc_type_raw = pc_entry.get("type")
    pc_type = pc_type_raw.lower() if isinstance(pc_type_raw, str) else ""
    pc_proxy_flag = str(pc_entry.get("proxy", "")).lower() == "yes"

    flags = {
        "vpn": bool(risk_info.get("is_vpn")) or pc_type == "vpn",
        "proxy": bool(risk_info.get("is_proxy")) or pc_proxy_flag,
        "tor": bool(risk_info.get("is_tor")) or pc_type == "tor",
        "datacenter": bool(risk_info.get("is_datacenter"))
        or pc_type in {"hosting", "datacenter", "server", "business"},
        "mobile": bool(risk_info.get("is_mobile")) or pc_type == "wireless",
    }

    ip_type = pc_type_raw or (
        "Datacenter"
        if flags["datacenter"]
        else ("Mobile" if flags["mobile"] else None)
    )

    risk_score = risk_info.get("risk_score")
    if isinstance(risk_score, bool) or not isinstance(risk_score, (int, float)):
        risk_score = None

    return {
        "ip": ip,
        "country": country,
        "country_code": country_code,
        "region": region,
        "city": city,
        "asn": asn,
        "org": org,
        "isp": isp,
        "type": ip_type,
        "flags": flags,
        "risk_score": risk_score,
        "sources": sources,
    }


async def _fetch_json(
    session: aiohttp.ClientSession, url: str
) -> dict[str, Any] | None:
    try:
        async with session.get(url) as resp:
            if resp.status != 200:
                return None
            data = await resp.json(content_type=None)
            return data if isinstance(data, dict) else None
    except Exception:
        return None


async def lookup_ip_intel(ip: str) -> dict[str, Any]:
    """Return cached geo + quality metadata for a global IP address."""
    norm = _valid_ip(ip)
    if not norm:
        return {"ip": ip, "error": "invalid_ip", "flags": {}, "sources": []}
    if not _is_global_ip(norm):
        return {
            "ip": norm,
            "error": "non_global_ip",
            "flags": {},
            "sources": [],
        }

    now = time.monotonic()
    cached = _INTEL_CACHE.get(norm)
    if cached and (now - cached[0]) < _CACHE_TTL:
        _INTEL_CACHE.move_to_end(norm)
        return cached[1]

    if not _allow_upstream():
        if cached:
            return cached[1]
        return {
            "ip": norm,
            "error": "rate_limited",
            "flags": {},
            "sources": [],
        }

    timeout = aiohttp.ClientTimeout(total=_HTTP_TIMEOUT)
    async with aiohttp.ClientSession(timeout=timeout) as session:
        ipquery, proxycheck = await asyncio.gather(
            _fetch_json(session, f"https://api.ipquery.io/{norm}"),
            _fetch_json(
                session, f"https://proxycheck.io/v2/{norm}?vpn=1&asn=1"
            ),
        )

    merged = merge_intel(norm, ipquery, proxycheck)
    if merged["sources"]:
        _INTEL_CACHE[norm] = (now, merged)
        _INTEL_CACHE.move_to_end(norm)
        while len(_INTEL_CACHE) > _CACHE_MAX:
            _INTEL_CACHE.popitem(last=False)
    else:
        merged["error"] = "lookup_unavailable"
    return merged


# ---------------------------------------------------------------------------
# Authoritative DNS-leak responder (UDP, stdlib-only, RFC 1035 subset)
# ---------------------------------------------------------------------------


def normalize_domain(domain: str) -> str:
    return domain.strip().strip(".").lower()


def _encode_name(name: str) -> bytes:
    parts = [p for p in name.strip(".").split(".") if p]
    out = bytearray()
    for p in parts:
        enc = p.encode("ascii", errors="ignore")[:63]
        out.append(len(enc))
        out.extend(enc)
    out.append(0)
    return bytes(out)


def _decode_qname(data: bytes, offset: int) -> tuple[str, int] | None:
    """Decode an uncompressed QNAME starting at offset; return (name, next_off)."""
    labels: list[str] = []
    pos = offset
    length = len(data)
    while pos < length:
        lab_len = data[pos]
        if lab_len == 0:
            pos += 1
            return ".".join(labels), pos
        if lab_len & 0xC0:
            # Compression pointers are invalid in the first QNAME and risky to follow
            return None
        pos += 1
        if pos + lab_len > length or len(labels) > 64:
            return None
        try:
            labels.append(data[pos : pos + lab_len].decode("ascii"))
        except UnicodeDecodeError:
            return None
        pos += lab_len
    return None


def extract_token(qname: str, zone: str) -> str | None:
    """Return the token if qname is `<sub->.<zone>` or `<token>.<zone>`."""
    zone = normalize_domain(zone)
    if not zone:
        return None
    name = qname.strip(".").lower()
    if name == zone:
        return None
    suffix = "." + zone
    if not name.endswith(suffix):
        return None
    prefix = name[: -len(suffix)]
    # Subdomain layout is `<nonce>.<token>.<zone>` or `<token>-<n>.<zone>`.
    labels = [lab for lab in prefix.split(".") if lab]
    if not labels:
        return None
    candidate = labels[-1]
    if "-" in candidate:
        candidate = candidate.split("-", 1)[0]
    if len(candidate) < 8 or len(candidate) > 32:
        return None
    if not all(ch in "0123456789abcdef" for ch in candidate):
        return None
    return candidate


class DnsLeakStore:
    """Bounded TTL store mapping active probe tokens to observed resolver IPs."""

    def __init__(self, zone: str, answer_ip: str = "192.0.2.1") -> None:
        self.zone = normalize_domain(zone)
        self.answer_ip = answer_ip
        self._tokens: OrderedDict[str, tuple[float, OrderedDict[str, float]]] = (
            OrderedDict()
        )

    def _prune(self, now: float) -> None:
        cutoff = now - _TOKEN_TTL
        while self._tokens:
            first_key, (created, _) = next(iter(self._tokens.items()))
            if created < cutoff or len(self._tokens) > _TOKEN_MAX:
                self._tokens.pop(first_key, None)
            else:
                break

    def create_token(self) -> str:
        now = time.monotonic()
        self._prune(now)
        token = secrets.token_hex(8)  # 16 hex chars
        self._tokens[token] = (now, OrderedDict())
        return token

    def has_token(self, token: str) -> bool:
        now = time.monotonic()
        entry = self._tokens.get(token)
        if not entry:
            return False
        if (now - entry[0]) > _TOKEN_TTL:
            self._tokens.pop(token, None)
            return False
        return True

    def record(self, token: str, resolver_ip: str) -> bool:
        now = time.monotonic()
        entry = self._tokens.get(token)
        if not entry or (now - entry[0]) > _TOKEN_TTL:
            return False
        ips = entry[1]
        if resolver_ip not in ips:
            if len(ips) >= _TOKEN_MAX_IPS:
                return False
            ips[resolver_ip] = now
        return True

    def resolvers_for(self, token: str) -> list[str] | None:
        now = time.monotonic()
        entry = self._tokens.get(token)
        if not entry or (now - entry[0]) > _TOKEN_TTL:
            self._tokens.pop(token, None)
            return None
        return list(entry[1].keys())


def build_dns_reply(
    packet: bytes,
    src_ip: str,
    store: DnsLeakStore,
) -> bytes | None:
    """Parse one DNS query datagram, record token hits, return wire reply."""
    if len(packet) < 12 or not store.zone:
        return None
    txid, flags, qdcount, _ancount, _nscount, _arcount = struct.unpack(
        "!HHHHHH", packet[:12]
    )
    if flags & 0x8000:  # already a response; ignore
        return None
    opcode = (flags >> 11) & 0x0F
    rd = flags & 0x0100

    if opcode != 0 or qdcount != 1:
        # NOTIMP / FORMERR minimal header
        rcode = 4 if opcode != 0 else 1
        resp_flags = 0x8000 | (opcode << 11) | rd | rcode
        return struct.pack("!HHHHHH", txid, resp_flags, 0, 0, 0, 0)

    decoded = _decode_qname(packet, 12)
    if decoded is None:
        resp_flags = 0x8000 | rd | 1  # FORMERR
        return struct.pack("!HHHHHH", txid, resp_flags, 0, 0, 0, 0)

    qname, end_off = decoded
    if end_off + 4 > len(packet):
        resp_flags = 0x8000 | rd | 1
        return struct.pack("!HHHHHH", txid, resp_flags, 0, 0, 0, 0)

    qtype, qclass = struct.unpack("!HH", packet[end_off : end_off + 4])
    question_wire = packet[12 : end_off + 4]
    norm_name = qname.strip(".").lower()
    in_zone = norm_name == store.zone or norm_name.endswith("." + store.zone)

    if not in_zone:
        resp_flags = 0x8000 | rd | 5  # REFUSED
        return (
            struct.pack("!HHHHHH", txid, resp_flags, 1, 0, 0, 0)
            + question_wire
        )

    token = extract_token(norm_name, store.zone)
    if token:
        store.record(token, src_ip)

    # Answer A queries inside the zone with the configured non-routable / sink
    # IP at TTL=0; AAAA / TXT / HTTPS / apex queries get empty NOERROR (NODATA)
    # so QNAME minimization continues cleanly without caching.
    if qclass == 1 and qtype in (1, 255):
        try:
            rdata = socket.inet_aton(store.answer_ip)
        except OSError:
            rdata = socket.inet_aton("192.0.2.1")
        resp_flags = 0x8400 | rd  # QR + AA + RD, RCODE=0
        answer = struct.pack("!HHHIH", 0xC00C, 1, 1, 0, 4) + rdata
        return (
            struct.pack("!HHHHHH", txid, resp_flags, 1, 1, 0, 0)
            + question_wire
            + answer
        )

    resp_flags = 0x8400 | rd  # QR + AA + RD, NODATA
    return (
        struct.pack("!HHHHHH", txid, resp_flags, 1, 0, 0, 0) + question_wire
    )


class _DnsProtocol(asyncio.DatagramProtocol):
    def __init__(self, store: DnsLeakStore) -> None:
        self.store = store
        self.transport: asyncio.DatagramTransport | None = None

    def connection_made(self, transport: asyncio.BaseTransport) -> None:
        self.transport = transport  # type: ignore[assignment]

    def datagram_received(self, data: bytes, addr: tuple[str, int]) -> None:
        if not self.transport or len(data) > 1500:
            return
        src_ip = _valid_ip(addr[0]) or addr[0]
        reply = build_dns_reply(data, src_ip, self.store)
        if reply:
            self.transport.sendto(reply, addr)


_DNS_STORE = DnsLeakStore(DNS_LEAK_DOMAIN, DNS_LEAK_ANSWER_IP)
_DNS_TRANSPORT: asyncio.DatagramTransport | None = None


def get_dns_store() -> DnsLeakStore:
    return _DNS_STORE


def dns_probe_hosts(token: str, count: int = 6) -> list[str]:
    zone = get_dns_store().zone
    if not zone:
        return []
    n = max(1, min(count, _QUERY_WINDOW_MAX))
    return [f"{secrets.token_hex(4)}.{token}.{zone}" for _ in range(n)]


def classify_dns_leak(
    client_country_code: str | None,
    resolvers: list[dict[str, Any]],
) -> dict[str, Any]:
    """Evaluate resolver geolocations against the HTTP exit country."""
    if not resolvers:
        return {
            "status": "none",
            "leaked": False,
            "reason": "no_queries_received",
        }
    exit_cc = (client_country_code or "").upper() or None
    flagged: list[str] = []
    for r in resolvers:
        rc = (r.get("country_code") or "").upper() or None
        if not rc:
            continue
        if exit_cc and rc == exit_cc:
            continue
        if rc in _SPLIT_COUNTRIES:
            flagged.append(r["ip"])
    if flagged:
        return {
            "status": "leak",
            "leaked": True,
            "reason": "domestic_resolver_seen_for_foreign_exit",
            "flagged_ips": flagged,
        }
    return {
        "status": "ok",
        "leaked": False,
        "reason": "no_domestic_resolver_leak_detected",
    }


async def start_dns_server() -> None:
    """Bind UDP DNS responder if DNS_LEAK_DOMAIN is configured."""
    global _DNS_TRANSPORT
    if not _DNS_STORE.zone:
        logger.info("DNS leak responder disabled (DNS_LEAK_DOMAIN unset)")
        return
    loop = asyncio.get_running_loop()
    try:
        transport, _ = await loop.create_datagram_endpoint(
            lambda: _DnsProtocol(_DNS_STORE),
            local_addr=("0.0.0.0", DNS_LEAK_PORT),
        )
        _DNS_TRANSPORT = transport
        logger.info(
            "DNS leak responder listening on 0.0.0.0:%d/udp for *.%s",
            DNS_LEAK_PORT,
            _DNS_STORE.zone,
        )
    except OSError as exc:
        logger.warning(
            "cannot bind DNS leak responder on :%d/udp: %s",
            DNS_LEAK_PORT,
            exc,
        )


def stop_dns_server() -> None:
    global _DNS_TRANSPORT
    if _DNS_TRANSPORT is not None:
        _DNS_TRANSPORT.close()
        _DNS_TRANSPORT = None
