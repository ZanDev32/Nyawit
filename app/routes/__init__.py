from fastapi import APIRouter

from . import (
    admin,
    node,
    service,
    inbounds,
    subscription,
    system,
    user,
    exits,
    split,
    check,
    aetheria,
)

api_router = APIRouter()

api_router.include_router(admin.router, prefix="/api")
api_router.include_router(node.router, prefix="/api")
api_router.include_router(service.router, prefix="/api")
api_router.include_router(inbounds.router, prefix="/api")
api_router.include_router(subscription.router)
api_router.include_router(system.router, prefix="/api")
api_router.include_router(user.router, prefix="/api")
api_router.include_router(exits.router, prefix="/api")
api_router.include_router(split.router, prefix="/api")
api_router.include_router(check.router)
api_router.include_router(aetheria.router)

__all__ = ["api_router"]
