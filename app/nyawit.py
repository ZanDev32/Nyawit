import logging
from contextlib import asynccontextmanager
from typing import AsyncGenerator

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from fastapi import Depends, FastAPI, HTTPException, Request, status
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.openapi.docs import get_redoc_html, get_swagger_ui_html
from fastapi.security import HTTPBasic, HTTPBasicCredentials
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi_pagination import add_pagination
from starlette.staticfiles import StaticFiles
from uvicorn import Config, Server

from app.config.env import (
    DEBUG,
    DOCS,
    HOME_PAGE_TEMPLATE,
    UVICORN_HOST,
    UVICORN_PORT,
    UVICORN_SSL_CERTFILE,
    UVICORN_SSL_KEYFILE,
    UVICORN_UDS,
    DASHBOARD_PATH,
    TASKS_RECORD_USER_USAGES_INTERVAL,
    TASKS_REVIEW_USERS_INTERVAL,
    TASKS_EXPIRE_DAYS_REACHED_INTERVAL,
    TASKS_RESET_USER_DATA_USAGE,
)
from app.templates import render_template
from . import __version__
from .db import GetDB, crud
from .models.admin import AdminInDB
from .routes import api_router
from .tasks import (
    nodes_startup,
    record_user_usages,
    reset_user_data_usage,
    review_users,
    expire_days_reached,
)
from .webhooks import webhooks_router
from .services import exit_routing, split_template, netcheck

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    await nodes_startup()
    try:
        split_template.generate()
    except Exception as exc:
        logger.warning("cannot generate split template: %s", exc)
    try:
        exit_routing.sync_probe_proxy(exit_routing.load_routing())
    except Exception as exc:
        logger.warning("cannot start byparr probe proxy: %s", exc)
    try:
        # xray is skipped when its config hash matches, but hysteria2 has its
        # own generated config and must pick up ACL/sniffing changes on deploy
        await exit_routing.apply_routing(
            exit_routing.load_nodes(), exit_routing.load_routing()
        )
    except Exception as exc:
        logger.warning("cannot apply exit routing: %s", exc)
    await netcheck.start_dns_server()
    yield
    netcheck.stop_dns_server()
    scheduler.shutdown()


app = FastAPI(
    title="Nyawit API",
    description="Nyawit — unified proxy management, built on Marzneshin.",
    version=__version__,
    lifespan=lifespan,
    docs_url=None,
    redoc_url=None,
    openapi_url=None,
    openapi_tags=[
        {
            "name": "Exits",
            "description": "Exit pool, benchmarks and per-service routing.",
        },
        {
            "name": "Split",
            "description": "Client split tunnel preset for sing-box subscriptions.",
        },
    ],
)

app.webhooks.include_router(webhooks_router)

_docs_basic = HTTPBasic(auto_error=False)


def _docs_auth(
    credentials: HTTPBasicCredentials | None = Depends(_docs_basic),
):
    unauthorized = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Not authenticated",
        headers={"WWW-Authenticate": "Basic"},
    )
    if credentials is None:
        raise unauthorized
    with GetDB() as db:
        dbadmin = crud.get_admin(db, credentials.username)
        if dbadmin is None or not AdminInDB.model_validate(
            dbadmin
        ).verify_password(credentials.password):
            raise unauthorized
        if not dbadmin.is_sudo:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Sudo admin required",
            )
    return True


if DOCS:

    @app.get(
        "/docs", include_in_schema=False, dependencies=[Depends(_docs_auth)]
    )
    def swagger_ui():
        return get_swagger_ui_html(
            openapi_url="/openapi.json", title="Nyawit API — docs"
        )

    @app.get(
        "/redoc", include_in_schema=False, dependencies=[Depends(_docs_auth)]
    )
    def redoc_ui():
        return get_redoc_html(
            openapi_url="/openapi.json", title="Nyawit API — docs"
        )

    @app.get(
        "/openapi.json",
        include_in_schema=False,
        dependencies=[Depends(_docs_auth)],
    )
    def openapi_spec():
        return JSONResponse(app.openapi())


app.include_router(api_router)
add_pagination(app)


@app.get("/", response_class=HTMLResponse)
def home_page():
    return render_template(HOME_PAGE_TEMPLATE)


app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

scheduler = AsyncIOScheduler(timezone="UTC")
scheduler.add_job(
    record_user_usages,
    "interval",
    coalesce=True,
    seconds=TASKS_RECORD_USER_USAGES_INTERVAL,
)
scheduler.add_job(
    review_users,
    "interval",
    seconds=TASKS_REVIEW_USERS_INTERVAL,
    coalesce=True,
    max_instances=1,
)
scheduler.add_job(
    expire_days_reached,
    "interval",
    seconds=TASKS_EXPIRE_DAYS_REACHED_INTERVAL,
    coalesce=True,
    max_instances=1,
)
scheduler.add_job(
    reset_user_data_usage,
    "interval",
    seconds=TASKS_RESET_USER_DATA_USAGE,
    coalesce=True,
)
scheduler.add_job(
    exit_routing.tick,
    "interval",
    seconds=60,
    coalesce=True,
    max_instances=1,
)


@app.exception_handler(RequestValidationError)
def validation_exception_handler(
    request: Request, exc: RequestValidationError
):
    details = {}
    for error in exc.errors():
        details[error["loc"][-1]] = error.get("msg")
    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        content=jsonable_encoder({"detail": details}),
    )


async def main():
    if not DEBUG:
        app.mount(
            DASHBOARD_PATH,
            StaticFiles(directory="dashboard/dist", html=True),
            name="dashboard",
        )
        app.mount(
            "/static/",
            StaticFiles(directory="dashboard/dist/static"),
            name="static",
        )
        app.mount(
            "/locales/",
            StaticFiles(directory="dashboard/dist/locales"),
            name="locales",
        )
    scheduler.start()
    cfg = Config(
        app=app,
        host=UVICORN_HOST,
        port=UVICORN_PORT,
        uds=(None if DEBUG else UVICORN_UDS),
        ssl_certfile=UVICORN_SSL_CERTFILE,
        ssl_keyfile=UVICORN_SSL_KEYFILE,
        workers=1,
        reload=DEBUG,
        log_level=logging.DEBUG if DEBUG else logging.INFO,
    )
    server = Server(cfg)
    await server.serve()
