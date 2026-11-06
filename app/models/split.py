from pydantic import BaseModel, Field


class SplitNodeInfo(BaseModel):
    label: str
    name: str = ""
    country: str = "?"
    city: str | None = None
    speed: float | None = None
    coverage: int = 0
    online: bool = True


class SplitStatus(BaseModel):
    enabled: bool = False
    port: int = 1081
    running: bool = False
    node: SplitNodeInfo | None = None
    verified_at: str | None = None
    exit_ip: str | None = None
    exit_country: str | None = None
    started_at: str | None = None


class SplitUpdate(BaseModel):
    enabled: bool = False
    port: int = Field(default=1081, ge=1024, le=65535)
    node_label: str | None = None


class SplitVerifyResult(BaseModel):
    ok: bool = False
    exit_ip: str | None = None
    country: str | None = None
    latency_s: float | None = None
    error: str | None = None


class SplitLogs(BaseModel):
    lines: list[str] = Field(default_factory=list)
