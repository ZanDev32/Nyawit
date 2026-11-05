from pydantic import BaseModel, Field


class ExitBenchResult(BaseModel):
    label: str
    source: str = "?"
    server: str = ""
    country: str | None = None
    chatgpt: int | None = None
    api: int | None = None
    gemini: int | None = None
    latency_s: float | None = None
    verdict: str


class ExitBenchReport(BaseModel):
    generated: str | None = None
    report_path: str | None = None
    results: list[ExitBenchResult] = Field(default_factory=list)
