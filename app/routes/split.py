import logging

from fastapi import APIRouter

from app.dependencies import SudoAdminDep
from app.models.split_template import SplitSettings
from app.services import split_template

logger = logging.getLogger(__name__)

router = APIRouter(tags=["Split"], prefix="/split")


@router.get("/config", response_model=SplitSettings)
def get_split_config(admin: SudoAdminDep):
    return SplitSettings.model_validate(split_template.load())


@router.put("/config", response_model=SplitSettings)
def update_split_config(admin: SudoAdminDep, payload: SplitSettings):
    saved = split_template.save(payload.model_dump())
    return SplitSettings.model_validate(saved)


@router.get("/preview")
def preview_split_config(admin: SudoAdminDep):
    return split_template.preview()


@router.get("/options")
def split_options(admin: SudoAdminDep):
    return split_template.options()
