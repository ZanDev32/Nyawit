import asyncio
import logging
import os

from fastapi import APIRouter, BackgroundTasks, HTTPException, status
from fastapi.responses import FileResponse

from app.dependencies import SudoAdminDep
from app.models.exits import (
    ExitBenchReport,
    ExitBenchSettings,
    ExitRoutingReport,
    ExitServiceCreate,
    ExitServiceInfo,
    ExitSetActiveRequest,
    ExitSetCountryRequest,
    ExitSetModeRequest,
    ExitTestRequest,
    ExitTestResult,
)
from app.services import exit_bench, exit_routing

logger = logging.getLogger(__name__)

router = APIRouter(tags=["Exits"], prefix="/exits")


@router.get(
    "/report",
    response_model=ExitBenchReport,
    name="exits_get_report",
    summary="Latest benchmark report",
)
def get_exit_bench(admin: SudoAdminDep):
    data = exit_bench.load_report()
    data["report_path"] = exit_bench.REPORT
    data.setdefault("targets", [])
    data.setdefault("results", [])
    return ExitBenchReport.model_validate(data)


@router.get(
    "/report/download",
    name="exits_download_report",
    summary="Download benchmark report",
)
def download_exit_bench(admin: SudoAdminDep):
    if not os.path.exists(exit_bench.REPORT):
        raise HTTPException(
            status.HTTP_404_NOT_FOUND, "no benchmark report yet"
        )
    return FileResponse(
        exit_bench.REPORT,
        media_type="application/json",
        filename="exit-bench-latest.json",
    )


@router.get(
    "/routing",
    response_model=ExitRoutingReport,
    name="exits_get_routing",
    summary="Per-service routing state",
)
async def get_exit_routing(admin: SudoAdminDep):
    payload = await asyncio.to_thread(exit_routing.routing_payload)
    return ExitRoutingReport.model_validate(payload)


@router.post(
    "/refresh",
    status_code=status.HTTP_202_ACCEPTED,
    name="exits_refresh",
    summary="Scrape, benchmark and re-apply routing",
)
async def refresh_exit_routing(admin: SudoAdminDep):
    asyncio.create_task(exit_routing.full_refresh("manual"))
    return {"started": True}


@router.post(
    "/nodes/{label}/refresh",
    name="exits_test_node",
    summary="Re-test one exit node",
)
async def refresh_exit_node(admin: SudoAdminDep, label: str):
    node = await asyncio.to_thread(exit_routing.refresh_node, label)
    if "error" in node:
        raise HTTPException(status.HTTP_404_NOT_FOUND, node["error"])
    return node


@router.get(
    "/settings",
    response_model=ExitBenchSettings,
    name="exits_get_settings",
    summary="Routing settings",
)
def get_exit_bench_settings(admin: SudoAdminDep):
    return ExitBenchSettings(**exit_bench.load_settings())


@router.put(
    "/settings",
    response_model=ExitBenchSettings,
    name="exits_update_settings",
    summary="Update routing settings",
)
def update_exit_bench_settings(
    admin: SudoAdminDep, payload: ExitBenchSettings
):
    exit_bench.save_settings(payload.model_dump())
    return payload


@router.post(
    "/services",
    response_model=ExitServiceInfo,
    name="exits_create_service",
    summary="Add a routed service",
)
async def create_exit_service(admin: SudoAdminDep, payload: ExitServiceCreate):
    service = exit_routing.add_service(
        payload.name, payload.url, payload.domains, payload.icon
    )
    if service is None:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_ENTITY, "name is required"
        )
    asyncio.create_task(exit_routing.full_refresh("new-service"))
    return ExitServiceInfo.model_validate(
        {
            "id": service["id"],
            "name": service["name"],
            "domains": service["domains"],
            "icon": service.get("icon", ""),
            "mode": exit_routing.default_mode(service["id"]),
            "active": None,
            "backups": [],
        }
    )


@router.post(
    "/test",
    response_model=ExitTestResult,
    name="exits_test_site",
    summary="Test a URL through the active exit",
)
def test_site(admin: SudoAdminDep, payload: ExitTestRequest):
    if not payload.url.startswith(("http://", "https://")):
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_ENTITY,
            "url must start with http(s)://",
        )
    result = exit_bench.run_test(payload.url)
    return ExitTestResult(**result)


@router.put(
    "/services/{service_id}/active",
    response_model=ExitRoutingReport,
    name="exits_set_service_active",
    summary="Set the active exit for a service",
)
async def set_exit_service_active(
    admin: SudoAdminDep, service_id: str, payload: ExitSetActiveRequest
):
    routing = exit_routing.set_active(service_id, payload.label)
    if routing is None:
        raise HTTPException(
            status.HTTP_404_NOT_FOUND, "node or service not found"
        )
    await exit_routing.apply_routing(exit_routing.load_nodes(), routing)
    return ExitRoutingReport.model_validate(
        await asyncio.to_thread(exit_routing.routing_payload)
    )


@router.put(
    "/services/{service_id}/mode",
    response_model=ExitRoutingReport,
    name="exits_set_service_mode",
    summary="Set overseas/machine mode for a service",
)
async def set_exit_service_mode(
    admin: SudoAdminDep, service_id: str, payload: ExitSetModeRequest
):
    routing = exit_routing.set_mode(service_id, payload.mode)
    if routing is None:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_ENTITY, "invalid service or mode"
        )
    await exit_routing.apply_routing(exit_routing.load_nodes(), routing)
    return ExitRoutingReport.model_validate(
        await asyncio.to_thread(exit_routing.routing_payload)
    )


@router.put(
    "/services/{service_id}/country",
    response_model=ExitRoutingReport,
    name="exits_set_service_country",
    summary="Set the exit country for a service",
)
async def set_exit_service_country(
    admin: SudoAdminDep, service_id: str, payload: ExitSetCountryRequest
):
    try:
        routing = exit_routing.set_country(service_id, payload.country)
    except ValueError as exc:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_ENTITY, str(exc)
        ) from exc
    if routing is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "service not found")
    await exit_routing.apply_routing(exit_routing.load_nodes(), routing)
    return ExitRoutingReport.model_validate(
        await asyncio.to_thread(exit_routing.routing_payload)
    )
