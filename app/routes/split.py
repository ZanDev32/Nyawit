import logging

from fastapi import APIRouter, Query

from app.dependencies import SudoAdminDep
from app.models.split import (
    SplitLogs,
    SplitStatus,
    SplitUpdate,
    SplitVerifyResult,
)
from app.services import split_tunnel

logger = logging.getLogger(__name__)

router = APIRouter(tags=["Split"], prefix="/split")


@router.get("", response_model=SplitStatus)
def get_split(admin: SudoAdminDep):
    return SplitStatus.model_validate(split_tunnel.status())


@router.put("", response_model=SplitStatus)
def update_split(admin: SudoAdminDep, payload: SplitUpdate):
    split_tunnel.update(payload.enabled, payload.port, payload.node_label)
    return SplitStatus.model_validate(split_tunnel.status())


@router.post("/start", response_model=SplitStatus)
def start_split(admin: SudoAdminDep):
    split_tunnel.start()
    return SplitStatus.model_validate(split_tunnel.status())


@router.post("/stop", response_model=SplitStatus)
def stop_split(admin: SudoAdminDep):
    split_tunnel.stop()
    return SplitStatus.model_validate(split_tunnel.status())


@router.post("/verify", response_model=SplitVerifyResult)
def verify_split(admin: SudoAdminDep):
    return SplitVerifyResult.model_validate(split_tunnel.verify())


@router.get("/logs", response_model=SplitLogs)
def split_logs(admin: SudoAdminDep, lines: int = Query(default=100, ge=1, le=500)):
    return SplitLogs(lines=split_tunnel.logs(lines))
