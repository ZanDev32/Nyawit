"""Authenticate Aetheria clients against Nyawit users."""

import hmac

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.db.models import Inbound, User
from app.models.proxy import ProxyTypes
from app.utils.keygen import gen_password

router = APIRouter(prefix="/api/aetheria", tags=["Aetheria"])


class AetheriaAuthRequest(BaseModel):
    addr: str = ""
    auth: str = ""
    tx: int = 0


class AetheriaAuthResponse(BaseModel):
    ok: bool
    id: str = ""


def get_db():
    from app.db import GetDB

    with GetDB() as db:
        yield db


@router.post("/auth", response_model=AetheriaAuthResponse)
def aetheria_auth(
    payload: AetheriaAuthRequest,
    db: Session = Depends(get_db),
):
    ident = None
    credential = payload.auth
    if ":" in credential:
        ident, credential = credential.split(":", 1)

    users = (
        db.query(User)
        .filter(User.inbounds.any(Inbound.protocol == ProxyTypes.Aetheria))
        .all()
    )
    for user in users:
        if not user.is_active:
            continue
        if ident is not None and ident.lower() not in (
            user.username.lower(),
            str(user.id),
            user.key,
        ):
            continue
        expected = gen_password(user.key)
        if hmac.compare_digest(expected, credential) or hmac.compare_digest(
            user.key, credential
        ):
            return AetheriaAuthResponse(ok=True, id=user.username)
    return AetheriaAuthResponse(ok=False)
