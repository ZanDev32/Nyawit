import logging

from fastapi import APIRouter

from app.dependencies import SudoAdminDep
from app.models.split_template import SplitOptions, SplitSettings
from app.services import split_template

logger = logging.getLogger(__name__)

router = APIRouter(tags=["Split"], prefix="/split")


@router.get(
    "/settings",
    response_model=SplitSettings,
    name="split_get_settings",
    summary="Client split presets",
)
def get_split_config(admin: SudoAdminDep):
    return SplitSettings.model_validate(split_template.load())


@router.put(
    "/settings",
    response_model=SplitSettings,
    name="split_update_settings",
    summary="Update client split presets",
)
def update_split_config(admin: SudoAdminDep, payload: SplitSettings):
    saved = split_template.save(payload.model_dump())
    return SplitSettings.model_validate(saved)


@router.get(
    "/options",
    response_model=SplitOptions,
    name="split_options",
    summary="Regions and supported rule-sets",
)
def split_options(admin: SudoAdminDep):
    return SplitOptions.model_validate(split_template.options())


@router.get(
    "/preview",
    name="split_preview",
    summary="Preview generated sing-box template",
)
def preview_split_config(admin: SudoAdminDep):
    return split_template.preview()
