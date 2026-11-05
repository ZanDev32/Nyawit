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
    ExitSetModeRequest,
    ExitTestRequest,
    ExitTestResult,
)
from app.services import exit_bench, exit_routing

logger = logging.getLogger(__name__)

router = APIRouter(tags=["Exits"], prefix="/exits")


@router.get("/bench", response_model=ExitBenchReport)
def get_exit_bench(admin: SudoAdminDep):
    data = exit_bench.load_report()
    data["report_path"] = exit_bench.REPORT
    data.setdefault("targets", [])
    data.setdefault("results", [])
    return ExitBenchReport.model_validate(data)


@router.get("/bench/download")
def download_exit_bench(admin: SudoAdminDep):
    if not os.path.exists(exit_bench.REPORT):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "no benchmark report yet")
    return FileResponse(
        exit_bench.REPORT,
        media_type="application/json",
        filename="exit-bench-latest.json",
    )


@router.post("/run", status_code=status.HTTP_202_ACCEPTED)
async def run_exit_bench(admin: SudoAdminDep):
    asyncio.create_task(exit_routing.full_refresh("manual"))
    return {"started": True}


@router.get("/routing", response_model=ExitRoutingReport)
async def get_exit_routing(admin: SudoAdminDep):
    payload = await asyncio.to_thread(exit_routing.routing_payload)
    return ExitRoutingReport.model_validate(payload)


@router.post("/refresh", status_code=status.HTTP_202_ACCEPTED)
async def refresh_exit_routing(admin: SudoAdminDep):
    asyncio.create_task(exit_routing.full_refresh("manual"))
    return {"started": True}


@router.post("/nodes/{label}/refresh")
async def refresh_exit_node(admin: SudoAdminDep, label: str):
    node = await asyncio.to_thread(exit_routing.refresh_node, label)
    if "error" in node:
        raise HTTPException(status.HTTP_404_NOT_FOUND, node["error"])
    return node


@router.get("/settings", response_model=ExitBenchSettings)
def get_exit_bench_settings(admin: SudoAdminDep):
    return ExitBenchSettings(**exit_bench.load_settings())


@router.put("/settings", response_model=ExitBenchSettings)
def update_exit_bench_settings(admin: SudoAdminDep, payload: ExitBenchSettings):
    exit_bench.save_settings(payload.model_dump())
    return payload


@router.post("/services", response_model=ExitServiceInfo)
async def create_exit_service(admin: SudoAdminDep, payload: ExitServiceCreate):
    service = exit_routing.add_service(payload.name, payload.url, payload.domains, payload.icon)
    if service is None:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "name is required")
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


@router.post("/test", response_model=ExitTestResult)
def test_site(admin: SudoAdminDep, payload: ExitTestRequest):
    if not payload.url.startswith(("http://", "https://")):
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_ENTITY, "url must start with http(s)://"
        )
    result = exit_bench.run_test(payload.url)
    return ExitTestResult(**result)


@router.post("/services/{service_id}/active", response_model=ExitRoutingReport)
async def set_exit_service_active(
    admin: SudoAdminDep, service_id: str, payload: ExitSetActiveRequest
):
    routing = exit_routing.set_active(service_id, payload.label)
    if routing is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "node or service not found")
    await exit_routing.apply_routing(exit_routing.load_nodes(), routing)
    return ExitRoutingReport.model_validate(
        await asyncio.to_thread(exit_routing.routing_payload)
    )


@router.post("/services/{service_id}/mode", response_model=ExitRoutingReport)
async def set_exit_service_mode(
    admin: SudoAdminDep, service_id: str, payload: ExitSetModeRequest
):
    routing = exit_routing.set_mode(service_id, payload.mode)
    if routing is None:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "invalid service or mode")
    await exit_routing.apply_routing(exit_routing.load_nodes(), routing)
    return ExitRoutingReport.model_validate(
        await asyncio.to_thread(exit_routing.routing_payload)
    )
