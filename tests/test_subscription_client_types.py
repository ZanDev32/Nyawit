import os
import re

os.environ.setdefault(
    "SQLALCHEMY_DATABASE_URL", "sqlite:///./test_subscription.db"
)

from app.routes import subscription  # noqa: E402

def _client_type_pattern() -> str:
    route = next(
        route
        for route in subscription.router.routes
        if getattr(route, "path", "").endswith("{client_type}")
    )
    field = route.dependant.path_params[0].field_info
    return next(
        meta.pattern
        for meta in field.metadata
        if getattr(meta, "pattern", None)
    )

def test_mihomet_is_an_accepted_client_type():
    pattern = _client_type_pattern()
    assert re.match(pattern, "mihomet")
    assert not re.match(pattern, "mihomo")

def test_mihomet_is_served_as_clash_meta():
    assert subscription.client_type_config_format["mihomet"] == "clash-meta"
    assert subscription.client_type_mime_type["clash-meta"] == "text/yaml"

def test_v2ray_alias_is_unchanged():
    assert subscription.client_type_config_format["v2ray"] == "links"
    assert subscription.client_type_mime_type["v2ray"] == "text/plain"
