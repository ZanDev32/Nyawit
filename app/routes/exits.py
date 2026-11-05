import json
import logging

from fastapi import APIRouter

from app.config import env
from app.dependencies import SudoAdminDep
from app.models.exits import ExitBenchReport

logger = logging.getLogger(__name__)

router = APIRouter(tags=["Exits"], prefix="/exits")


@router.get("/bench", response_model=ExitBenchReport)
def get_exit_bench(admin: SudoAdminDep):
    """Return the latest exit benchmark report, or an empty one.

    The report is produced by tools/exit_bench.py and written to
    EXIT_BENCH_REPORT (inside the panel's mounted /var/lib/marzneshin).
    """
    path = env.EXIT_BENCH_REPORT
    try:
        with open(path, "r", encoding="utf-8") as report:
            data = json.load(report)
            data["report_path"] = path
            return ExitBenchReport.model_validate(data)
    except FileNotFoundError:
        return ExitBenchReport(report_path=path)
    except Exception as exc:  # malformed report must not break the dashboard
        logger.warning("cannot read exit benchmark report: %s", exc)
        return ExitBenchReport(report_path=path)
