import asyncio
import json
import os
import socket
import struct

os.environ.setdefault("SQLALCHEMY_DATABASE_URL", "sqlite:///./test_check.db")

from starlette.requests import Request  # noqa: E402

from app.routes import check as check_routes  # noqa: E402
from app.nyawit import app  # noqa: E402
from app.services import netcheck  # noqa: E402
def _make_dns_query(txid: int, qname: str, qtype: int = 1, qclass: int = 1) -> bytes:
    header = struct.pack("!HHHHHH", txid, 0x0100, 1, 0, 0, 0)
    labels = b"".join(
        bytes([len(p)]) + p.encode("ascii") for p in qname.strip(".").split(".") if p
    )
    return header + labels + b"\x00" + struct.pack("!HH", qtype, qclass)


def test_client_ip_precedence():
    class FakeReq:
        def __init__(self, headers, host="10.0.0.2"):
            self.headers = headers
            self.client = type("C", (), {"host": host})()

    assert netcheck.client_ip_from_request(
        FakeReq({"cf-connecting-ip": "1.2.3.4", "x-forwarded-for": "5.6.7.8"})
    ) == "1.2.3.4"
    assert netcheck.client_ip_from_request(
        FakeReq({"x-forwarded-for": "bad, 5.6.7.8, 9.9.9.9"})
    ) == "5.6.7.8"
    assert netcheck.client_ip_from_request(FakeReq({}, "198.51.100.7")) == "198.51.100.7"


def test_merge_intel_combines_sources():
    ipq = {
        "ip": "203.0.113.10",
        "isp": {"asn": "AS13335", "org": "OrgA", "isp": "IspA"},
        "location": {"country": "Japan", "country_code": "JP", "city": "Tokyo", "state": "Tokyo"},
        "risk": {"is_vpn": False, "is_proxy": False, "is_tor": False, "is_datacenter": True, "is_mobile": False, "risk_score": 12},
    }
    pc = {
        "status": "ok",
        "203.0.113.10": {"proxy": "yes", "type": "VPN"},
    }
    merged = netcheck.merge_intel("203.0.113.10", ipq, pc)
    assert merged["country_code"] == "JP"
    assert merged["flags"]["datacenter"] is True
    assert merged["flags"]["vpn"] is True
    assert merged["flags"]["proxy"] is True
    assert merged["risk_score"] == 12
    assert set(merged["sources"]) == {"ipquery", "proxycheck"}


def test_dns_store_records_token_and_ignores_unrelated():
    store = netcheck.DnsLeakStore("dnsleak.example.com", "192.0.2.1")
    token = store.create_token()

    # Valid A query for <nonce>.<token>.dnsleak.example.com
    pkt = _make_dns_query(0xBEEF, f"a1b2.{token}.dnsleak.example.com", qtype=1)
    reply = netcheck.build_dns_reply(pkt, "223.5.5.5", store)
    assert reply is not None
    r_txid, r_flags, r_qd, r_an, _, _ = struct.unpack("!HHHHHH", reply[:12])
    assert r_txid == 0xBEEF
    assert r_flags & 0x8400 == 0x8400  # QR + AA
    assert (r_flags & 0x000F) == 0
    assert (r_qd, r_an) == (1, 1)
    assert reply[-4:] == socket.inet_aton("192.0.2.1")
    assert store.resolvers_for(token) == ["223.5.5.5"]

    # AAAA query -> NODATA (RCODE=0, ANCOUNT=0)
    pkt6 = _make_dns_query(0xCAFE, f"c3d4.{token}.dnsleak.example.com", qtype=28)
    reply6 = netcheck.build_dns_reply(pkt6, "223.6.6.6", store)
    assert reply6 is not None
    _, r6_flags, _, r6_an, _, _ = struct.unpack("!HHHHHH", reply6[:12])
    assert (r6_flags & 0x000F) == 0 and r6_an == 0
    assert store.resolvers_for(token) == ["223.5.5.5", "223.6.6.6"]

    # Out-of-zone query -> REFUSED (RCODE=5)
    out = _make_dns_query(0x1111, "evil.other.com", qtype=1)
    reply_out = netcheck.build_dns_reply(out, "8.8.8.8", store)
    assert reply_out is not None
    _, out_flags, _, _, _, _ = struct.unpack("!HHHHHH", reply_out[:12])
    assert (out_flags & 0x000F) == 5

    # Unknown token is not recorded
    unk = _make_dns_query(0x2222, "deadbeef12345678.dnsleak.example.com", qtype=1)
    netcheck.build_dns_reply(unk, "9.9.9.9", store)
    assert store.resolvers_for("deadbeef12345678") is None


def test_classify_dns_leak():
    assert netcheck.classify_dns_leak("US", [])["status"] == "none"
    assert (
        netcheck.classify_dns_leak(
            "US", [{"ip": "223.5.5.5", "country_code": "CN"}]
        )["leaked"]
        is True
    )
    assert (
        netcheck.classify_dns_leak(
            "CN", [{"ip": "223.5.5.5", "country_code": "CN"}]
        )["leaked"]
        is False
    )
    assert (
        netcheck.classify_dns_leak(
            "JP", [{"ip": "8.8.8.8", "country_code": "US"}]
        )["leaked"]
        is False
    )


def test_udp_dns_loopback_roundtrip():
    async def run():
        store = netcheck.DnsLeakStore("dnsleak.example.com", "192.0.2.1")
        token = store.create_token()
        loop = asyncio.get_running_loop()
        transport, _ = await loop.create_datagram_endpoint(
            lambda: netcheck._DnsProtocol(store),
            local_addr=("127.0.0.1", 0),
        )
        port = transport.get_extra_info("sockname")[1]
        try:
            sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            sock.setblocking(False)
            try:
                await loop.sock_sendto(
                    sock,
                    _make_dns_query(0x4242, f"aa11.{token}.dnsleak.example.com"),
                    ("127.0.0.1", port),
                )
                data, _ = await asyncio.wait_for(
                    loop.sock_recvfrom(sock, 512), timeout=2.0
                )
            finally:
                sock.close()
            assert data[:2] == b"\x42\x42"
            assert data[-4:] == socket.inet_aton("192.0.2.1")
            assert store.resolvers_for(token) == ["127.0.0.1"]
        finally:
            transport.close()

    asyncio.run(run())

def _make_request(headers: dict[str, str] | None = None, client_host: str = "10.0.0.2") -> Request:
    raw_headers = [
        (k.lower().encode("latin-1"), v.encode("latin-1"))
        for k, v in (headers or {}).items()
    ]
    scope = {
        "type": "http",
        "method": "GET",
        "path": "/check/api/ip",
        "headers": raw_headers,
        "client": (client_host, 12345),
    }
    return Request(scope)


def test_check_routes_end_to_end(monkeypatch):
    async def fake_intel(ip: str):
        return {
            "ip": ip,
            "country": "United States",
            "country_code": "US",
            "region": "California",
            "city": "San Jose",
            "asn": "AS13335",
            "org": "Cloudflare",
            "isp": "Cloudflare",
            "type": "Datacenter",
            "flags": {
                "vpn": False,
                "proxy": False,
                "tor": False,
                "datacenter": True,
                "mobile": False,
            },
            "risk_score": 0,
            "sources": ["ipquery"],
        }

    monkeypatch.setattr(netcheck, "lookup_ip_intel", fake_intel)

    paths = {getattr(r, "path", "") for r in app.routes}
    assert {"/check", "/check/api/ip", "/check/api/dns/start", "/check/api/dns/{token}"} <= paths

    page = check_routes.check_page()
    assert page.status_code == 200
    assert "Connection Check" in page.body.decode("utf-8")

    ip_res = asyncio.run(check_routes.check_ip(_make_request({"CF-Connecting-IP": "1.1.1.1"})))
    assert ip_res.status_code == 200
    ip_body = json.loads(ip_res.body)
    assert ip_body["ip"] == "1.1.1.1"
    assert ip_body["flags"]["datacenter"] is True

    dns_off = check_routes.check_dns_start()
    assert dns_off.status_code == 200
    assert json.loads(dns_off.body)["enabled"] is False

    store = netcheck.DnsLeakStore("dnsleak.example.com", "192.0.2.1")
    monkeypatch.setattr(netcheck, "get_dns_store", lambda: store)
    dns_on = check_routes.check_dns_start()
    body = json.loads(dns_on.body)
    assert body["enabled"] is True
    assert len(body["hosts"]) == 6
    store.record(body["token"], "223.5.5.5")

    res = asyncio.run(
        check_routes.check_dns_result(
            _make_request({"CF-Connecting-IP": "1.1.1.1"}),
            body["token"],
        )
    )
    assert res.status_code == 200
    res_body = json.loads(res.body)
    assert res_body["resolvers"][0]["ip"] == "223.5.5.5"
    assert res_body["verdict"]["status"] == "ok"
