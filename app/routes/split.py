import logging

from fastapi import APIRouter

from app.dependencies import SudoAdminDep
from app.models.split_template import SplitSettings
from app.services import split_template

logger = logging.getLogger(__name__)

router = APIRouter(tags=["Split"], prefix="/split")


@router.get("/settings", response_model=SplitSettings, name="split_get_settings", summary="Client split settings")
def get_split_config(admin: SudoAdminDep):
    return SplitSettings.model_validate(split_template.load())


@router.put("/settings", response_model=SplitSettings, name="split_update_settings", summary="Update client split preset")
def update_split_config(admin: SudoAdminDep, payload: SplitSettings):
    saved = split_template.save(payload.model_dump())
    return SplitSettings.model_validate(saved)


@router.get("/preview", name="split_preview", summary="Preview generated sing-box template")
def preview_split_config(admin: SudoAdminDep):
    return split_template.preview()


@router.get("/options", name="split_options", summary="Supported CN rule-sets")
def split_options(admin: SudoAdminDep):
    return split_template.options()
