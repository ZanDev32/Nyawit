from pydantic import BaseModel, Field, field_validator


class ExitBenchResult(BaseModel):
    label: str
    source: str = "?"
    server: str = ""
    country: str | None = None
    latency_s: float | None = None
    checks: dict[str, int | None] = Field(default_factory=dict)
    verdict: str


class ExitBenchReport(BaseModel):
    generated: str | None = None
    report_path: str | None = None
    targets: list[str] = Field(default_factory=list)
    results: list[ExitBenchResult] = Field(default_factory=list)


class ExitBenchSettings(BaseModel):
    enabled: bool = False
    interval_hours: float = Field(default=3, ge=1, le=168)
    health_minutes: float = Field(default=5, ge=1, le=120)
    last_run: str | None = None
    sources: list[str] = Field(default_factory=list)
    max_proposed: int = Field(default=24, ge=0, le=60)
    backups_per_service: int = Field(default=8, ge=1, le=16)

    @field_validator("sources")
    @classmethod
    def clean_sources(cls, value: list[str]) -> list[str]:
        seen: set[str] = set()
        cleaned: list[str] = []
        for raw in value:
            url = (raw or "").strip()
            if not url:
                continue
            if not url.startswith(("http://", "https://")):
                raise ValueError(f"source must be an http(s) URL: {url}")
            if url not in seen:
                seen.add(url)
                cleaned.append(url)
        return cleaned


class ExitTestRequest(BaseModel):
    url: str


class ExitTestResult(BaseModel):
    server: str | None = None
    url: str | None = None
    status: int | None = None
    latency_s: float | None = None
    error: str | None = None


class ExitNodeInfo(BaseModel):
    label: str
    name: str = ""
    server: str = ""
    country: str = "?"
    google_country: str | None = None
    city: str | None = None
    lat: float | None = None
    lon: float | None = None
    coverage: int = 0
    speed: float | None = None
    online: bool = True
    services: dict[str, bool] = Field(default_factory=dict)


class ExitServiceInfo(BaseModel):
    id: str
    name: str
    domains: list[str] = Field(default_factory=list)
    icon: str = ""
    mode: str = "oversee"
    country: str | None = None
    required_google_country: str | None = None
    unsatisfiable: bool = False
    active: ExitNodeInfo | None = None
    backups: list[ExitNodeInfo] = Field(default_factory=list)


class ExitRoutingReport(BaseModel):
    updated: str | None = None
    last_full: str | None = None
    vps: dict = Field(default_factory=dict)
    services: list[ExitServiceInfo] = Field(default_factory=list)
    nodes: list[ExitNodeInfo] = Field(default_factory=list)


class ExitSetActiveRequest(BaseModel):
    label: str


class ExitServiceCreate(BaseModel):
    name: str
    url: str = ""
    domains: list[str] = Field(default_factory=list)
    icon: str = ""


class ExitSetModeRequest(BaseModel):
    mode: str


class ExitSetCountryRequest(BaseModel):
    country: str | None = None
