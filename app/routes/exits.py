import logging
import os

from fastapi import APIRouter, BackgroundTasks, HTTPException, status
from fastapi.responses import FileResponse

from app.dependencies import SudoAdminDep
from app.models.exits import (
    ExitBenchReport,
    ExitBenchSettings,
    ExitTestRequest,
    ExitTestResult,
)
from app.services import exit_bench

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
def run_exit_bench(admin: SudoAdminDep, tasks: BackgroundTasks):
    tasks.add_task(exit_bench.run_bench)
    return {"started": True}


@router.get("/settings", response_model=ExitBenchSettings)
def get_exit_bench_settings(admin: SudoAdminDep):
    return ExitBenchSettings(**exit_bench.load_settings())


@router.put("/settings", response_model=ExitBenchSettings)
def update_exit_bench_settings(admin: SudoAdminDep, payload: ExitBenchSettings):
    exit_bench.save_settings(payload.model_dump())
    return payload


@router.post("/test", response_model=ExitTestResult)
def test_site(admin: SudoAdminDep, payload: ExitTestRequest):
    if not payload.url.startswith(("http://", "https://")):
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_ENTITY, "url must start with http(s)://"
        )
    result = exit_bench.run_test(payload.url)
    return ExitTestResult(**result)
