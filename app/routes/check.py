"""Public client connection check page and API (/check)."""

from __future__ import annotations

import asyncio
import re

from fastapi import APIRouter, HTTPException, Path, Request
from fastapi.responses import HTMLResponse, JSONResponse

from app.services import netcheck
from app.templates import render_template

router = APIRouter(tags=["Check"], prefix="/check")

_TOKEN_RE = re.compile(r"^[0-9a-f]{16}$")


def _no_store(payload: dict, status_code: int = 200) -> JSONResponse:
    return JSONResponse(
        content=payload,
        status_code=status_code,
        headers={"Cache-Control": "no-store"},
    )


@router.get("", response_class=HTMLResponse, include_in_schema=False)
@router.get("/", response_class=HTMLResponse, include_in_schema=False)
def check_page():
    return HTMLResponse(
        render_template(
            "check/index.html",
            {"dns_enabled": bool(netcheck.get_dns_store().zone)},
        ),
        headers={"Cache-Control": "no-store"},
    )


@router.get("/api/ip")
async def check_ip(request: Request):
    ip = netcheck.client_ip_from_request(request)
    if not ip:
        raise HTTPException(status_code=400, detail="unable to determine client IP")
    intel = await netcheck.lookup_ip_intel(ip)
    intel["dns_enabled"] = bool(netcheck.get_dns_store().zone)
    return _no_store(intel)


@router.post("/api/dns/start")
def check_dns_start():
    store = netcheck.get_dns_store()
    if not store.zone:
        return _no_store(
            {
                "enabled": False,
                "token": None,
                "hosts": [],
                "reason": "dns_leak_not_configured",
            }
        )
    token = store.create_token()
    hosts = netcheck.dns_probe_hosts(token)
    return _no_store({"enabled": True, "token": token, "hosts": hosts})


@router.get("/api/dns/{token}")
async def check_dns_result(
    request: Request,
    token: str = Path(pattern=r"^[0-9a-f]{16}$"),
):
    store = netcheck.get_dns_store()
    if not store.zone:
        return _no_store({"enabled": False, "resolvers": [], "verdict": {"status": "disabled"}})
    if not _TOKEN_RE.match(token):
        raise HTTPException(status_code=400, detail="invalid token")
    ips = store.resolvers_for(token)
    if ips is None:
        raise HTTPException(status_code=404, detail="unknown or expired token")

    client_ip = netcheck.client_ip_from_request(request)
    client_intel, *resolver_intels = await asyncio.gather(
        netcheck.lookup_ip_intel(client_ip) if client_ip else asyncio.sleep(0, result={}),
        *(netcheck.lookup_ip_intel(ip) for ip in ips),
    )
    verdict = netcheck.classify_dns_leak(
        (client_intel or {}).get("country_code"),
        resolver_intels,
    )
    return _no_store(
        {
            "enabled": True,
            "token": token,
            "client_country_code": (client_intel or {}).get("country_code"),
            "resolvers": resolver_intels,
            "verdict": verdict,
        }
    )
