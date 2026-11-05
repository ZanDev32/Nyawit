from pydantic import BaseModel, Field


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
    interval_hours: int = Field(default=6, ge=1, le=168)
    last_run: str | None = None
    sources: list[str] = Field(default_factory=list)
    max_proposed: int = Field(default=5, ge=0, le=20)


class ExitTestRequest(BaseModel):
    url: str


class ExitTestResult(BaseModel):
    server: str | None = None
    url: str | None = None
    status: int | None = None
    latency_s: float | None = None
    error: str | None = None
