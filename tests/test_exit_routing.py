import asyncio
import base64
import json
import subprocess
import sys
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import pytest
from fastapi import HTTPException
from pydantic import ValidationError

from app.models.exits import ExitBenchSettings, ExitSetCountryRequest
from app.routes import exits as exits_routes
from app.services import exit_bench, exit_config, exit_ops, exit_state, exit_routing

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def sandbox(tmp_path, monkeypatch):
    monkeypatch.setattr(exit_bench, "DIR", str(tmp_path))
    for name in ("SETTINGS", "EXITS", "PROPOSED", "TARGETS"):
        monkeypatch.setattr(
            exit_bench, name, str(tmp_path / f"{name.lower()}.json")
        )
    monkeypatch.setattr(exit_bench, "SOURCES", str(tmp_path / "sources.txt"))
    monkeypatch.setattr(exit_state, "DIR", str(tmp_path))
    for name in (
        "NODES",
        "ROUTING",
        "MATRIX",
        "HEALTH_REPORT",
        "BENCH_SET",
        "TESTED",
        "CUSTOM_SERVICES",
        "SAVED_ALL",
        "HEALTH_SET",
        "VPS_GEO",
    ):
        monkeypatch.setattr(
            exit_state, name, str(tmp_path / f"{name.lower()}.json")
        )
    monkeypatch.setattr(
        exit_config, "PROBE_CONFIG", str(tmp_path / "probe-xray.json")
    )
    exit_state._write(
        exit_state.VPS_GEO, {"ip": "1.2.3.4", "country": "HK", "ts": 9e9}
    )
    return tmp_path


def make_node(label, *, geo=None, google=None, checks=None, speed=1.0):
    node = {
        "label": label,
        "server": f"{label}:443",
        "outbound": {
            "protocol": "shadowsocks",
            "settings": {"servers": [{"address": "198.51.100.1", "port": 1}]},
        },
        "checks": checks or {},
        "coverage": len(checks or {}),
        "speed": speed,
    }
    if geo:
        node["geo"] = {"country": geo, "city": "City", "lat": 1, "lon": 2}
    if google:
        node["google_geo"] = {"country": google}
    return node


def service_country(payload, sid):
    return next(s for s in payload["services"] if s["id"] == sid)["country"]


def test_country_endpoint_sets_clears_and_validates(sandbox):
    exit_state._write(
        exit_state.NODES,
        [make_node("us", geo="US", checks={"chatgpt": 200})],
    )
    report = asyncio.run(
        exits_routes.set_exit_service_country(
            None, "chatgpt", ExitSetCountryRequest(country="id")
        )
    )
    assert next(s for s in report.services if s.id == "chatgpt").country == "ID"
    payload = exit_routing.routing_payload()
    assert service_country(payload, "chatgpt") == "ID"

    report = asyncio.run(
        exits_routes.set_exit_service_country(
            None, "chatgpt", ExitSetCountryRequest(country=None)
        )
    )
    assert next(s for s in report.services if s.id == "chatgpt").country is None

    with pytest.raises(HTTPException) as exc:
        asyncio.run(
            exits_routes.set_exit_service_country(
                None, "chatgpt", ExitSetCountryRequest(country="ZZZ")
            )
        )
    assert exc.value.status_code == 422

    with pytest.raises(HTTPException) as exc:
        asyncio.run(
            exits_routes.set_exit_service_country(
                None, "nope", ExitSetCountryRequest(country="US")
            )
        )
    assert exc.value.status_code == 404


def test_reconcile_respects_per_service_country(sandbox):
    pool = [
        make_node("us-slow", geo="US", checks={"chatgpt": 200}, speed=2.0),
        make_node("de-fast", geo="DE", checks={"chatgpt": 200}, speed=0.2),
        make_node("id-play", geo="ID", google="ID", checks={"play": 302}),
        make_node("ir-play", geo="DE", google="IR", checks={"play": 302}),
    ]
    exit_state._write(exit_state.NODES, pool)
    exit_routing.set_country("chatgpt", "US")
    routing = exit_routing.reconcile(pool, {"backups_per_service": 8})
    chatgpt = routing["services"]["chatgpt"]
    assert chatgpt["active"] == "us-slow"
    assert "de-fast" not in chatgpt["backups"]
    play = routing["services"]["play"]
    assert play["active"] == "id-play"
    assert "ir-play" not in play["backups"]


def test_country_match_prefers_google_geo_over_geo(sandbox):
    pool = [
        make_node("split", geo="US", google="DE", checks={"chatgpt": 200}),
        make_node("plain", geo="US", checks={"chatgpt": 200}),
    ]
    exit_state._write(exit_state.NODES, pool)
    exit_routing.set_country("chatgpt", "US")
    routing = exit_routing.reconcile(pool, {})
    # Google says DE, so the split node is not eligible despite geo US
    assert routing["services"]["chatgpt"]["active"] == "plain"
    assert "split" not in routing["services"]["chatgpt"]["backups"]


def test_set_active_rejects_mismatched_country(sandbox):
    exit_state._write(
        exit_state.NODES, [make_node("us", geo="US"), make_node("de", geo="DE")]
    )
    exit_routing.set_country("chatgpt", "US")
    assert exit_routing.set_active("chatgpt", "de") is None
    routing = exit_routing.set_active("chatgpt", "us")
    assert routing["services"]["chatgpt"]["active"] == "us"


def test_build_config_refuses_mismatched_country(sandbox):
    pool = [make_node("de", geo="DE"), make_node("us", geo="US")]
    config = {
        "outbounds": [{"tag": "direct", "protocol": "freedom"}],
        "inbounds": [],
    }
    routing = {
        "services": {
            "chatgpt": {
                "active": "de",
                "backups": [],
                "mode": "oversee",
                "country": "US",
            }
        }
    }
    with pytest.raises(ValueError):
        exit_routing.build_config(config, pool, routing)
    routing["services"]["chatgpt"]["active"] = "us"
    built = exit_routing.build_config(config, pool, routing)
    rule = next(
        r
        for r in built["routing"]["rules"]
        if "domain:chatgpt.com" in (r.get("domain") or [])
    )
    assert rule["outboundTag"] == exit_routing.node_tag("us")


def test_play_keeps_default_indonesia_country(sandbox):
    pool = [make_node("ir", geo="DE", google="IR")]
    routing = {
        "services": {"play": {"active": "ir", "backups": [], "mode": "oversee"}}
    }
    config = {"outbounds": [], "inbounds": []}
    with pytest.raises(ValueError):
        exit_routing.build_config(config, pool, routing)
    assert exit_routing.service_country(
        next(s for s in exit_routing.load_services() if s["id"] == "play"), {}
    ) == "ID"


def test_settings_sources_validate_dedupe_and_persist(sandbox):
    payload = ExitBenchSettings(
        sources=[
            " https://a.example/list.txt ",
            "https://a.example/list.txt",
            "http://b.example/x",
        ]
    )
    result = exits_routes.update_exit_bench_settings(None, payload)
    assert result.sources == [
        "https://a.example/list.txt",
        "http://b.example/x",
    ]
    assert exit_bench.load_settings()["sources"] == result.sources
    assert (sandbox / "sources.txt").read_text() == (
        "https://a.example/list.txt\nhttp://b.example/x\n"
    )
    with pytest.raises(ValidationError):
        ExitBenchSettings(sources=["ftp://bad.example/list"])


def test_scrape_custom_source_adds_candidate(sandbox):
    creds = base64.b64encode(b"aes-128-gcm:secret").decode()
    body = f"ss://{creds}@198.51.100.7:8388#Fixture\n".encode()

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            self.send_response(200)
            self.send_header("Content-Type", "text/plain")
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *args):
            pass

    server = HTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        url = f"http://127.0.0.1:{server.server_port}/list.txt"
        sources = sandbox / "custom-sources.txt"
        sources.write_text(url + "\n")
        output = sandbox / "proposed.json"
        saved = sandbox / "saved.json"
        saved.write_text("[]")
        script = ROOT / "tools" / "exit_bench.py"
        subprocess.run(
            [
                sys.executable,
                str(script),
                "scrape",
                "--sources",
                str(sources),
                "--output",
                str(output),
                "--saved",
                str(saved),
            ],
            check=True,
            capture_output=True,
            text=True,
        )
        data = json.loads(output.read_text())
    finally:
        server.shutdown()
        server.server_close()
    assert [c["label"] for c in data] == ["198.51.100.7:8388"]
    assert data[0]["source"] == url
    assert [c["label"] for c in exit_ops._candidates([], 5)] == [
        "198.51.100.7:8388"
    ]
