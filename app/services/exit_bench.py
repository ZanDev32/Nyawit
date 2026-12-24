"""Exit benchmark execution and scheduling for the panel."""

import json
import logging
import os
import random
import subprocess
import sys
import threading
import time
from datetime import datetime, timezone

logger = logging.getLogger(__name__)

DIR = "/var/lib/nyawit/exit-bench"
EXITS = os.path.join(DIR, "exits.json")
TARGETS = os.path.join(DIR, "targets.json")
REPORT = os.path.join(DIR, "latest.json")
SETTINGS = os.path.join(DIR, "settings.json")
SOURCES = os.path.join(DIR, "sources.txt")
PROPOSED = os.path.join(DIR, "proposed.json")
TOOL = "/app/tools/exit_bench.py"
XRAY = "/usr/local/bin/xray"

DEFAULT_SETTINGS = {
    "enabled": False,
    "interval_hours": 3,
    "health_minutes": 5,
    "last_run": None,
    "sources": [],
    "max_proposed": 12,
    "backups_per_service": 8,
}
_LOCK = threading.Lock()


def clean_source(url: str) -> str:
    value = (url or "").strip()
    if not value:
        return ""
    if not value.startswith(("http://", "https://")):
        raise ValueError(f"source must be an http(s) URL: {value}")
    return value


def clean_sources(raw) -> list[str]:
    seen: set[str] = set()
    out: list[str] = []
    for item in raw or []:
        url = clean_source(str(item))
        if url and url not in seen:
            seen.add(url)
            out.append(url)
    return out


def _lenient_sources(raw) -> list[str]:
    out: list[str] = []
    for item in raw or []:
        try:
            url = clean_source(str(item))
        except ValueError:
            continue
        if url and url not in out:
            out.append(url)
    return out


def _ensure_dir():
    os.makedirs(DIR, exist_ok=True)


def read_json(path, default):
    try:
        with open(path, "r", encoding="utf-8") as handle:
            return json.load(handle)
    except Exception:
        return default


def write_json(path, data):
    _ensure_dir()
    tmp = f"{path}.tmp"
    with open(tmp, "w", encoding="utf-8") as handle:
        json.dump(data, handle, indent=2)
    os.replace(tmp, path)


def load_settings():
    settings = dict(DEFAULT_SETTINGS)
    settings.update(read_json(SETTINGS, {}))
    if not settings.get("sources") and os.path.exists(SOURCES):
        try:
            with open(SOURCES, "r", encoding="utf-8") as handle:
                settings["sources"] = [
                    line.strip()
                    for line in handle
                    if line.strip() and not line.startswith("#")
                ]
        except OSError:
            settings["sources"] = []
    settings["sources"] = _lenient_sources(settings.get("sources"))
    return settings


def save_settings(settings):
    write_json(SETTINGS, settings)
    sources = clean_sources(settings.get("sources", []))
    settings["sources"] = sources
    with open(SOURCES, "w", encoding="utf-8") as handle:
        handle.write("\n".join(sources) + ("\n" if sources else ""))
    return settings


def load_report():
    return read_json(REPORT, {"generated": None, "targets": [], "results": []})


def run_bench():
    """Run the benchmark synchronously; safe to call from a worker thread."""
    if not _LOCK.acquire(blocking=False):
        logger.info("exit benchmark already running; skipping")
        return False
    try:
        if not os.path.exists(EXITS):
            logger.warning("exit benchmark skipped: %s missing", EXITS)
            return False
        settings = load_settings()
        if settings.get("sources"):
            save_settings(settings)  # sync sources.txt for the scraper
            logger.info("scraping exit sources")
            scrape = subprocess.run(
                [
                    sys.executable,
                    TOOL,
                    "scrape",
                    "--sources",
                    SOURCES,
                    "--output",
                    PROPOSED,
                    "--saved",
                    EXITS,
                ],
                capture_output=True,
                text=True,
                timeout=180,
            )
            if scrape.returncode != 0:
                logger.warning(
                    "exit scrape failed: %s", (scrape.stderr or "")[-300:]
                )
        command = [
            sys.executable,
            TOOL,
            "bench",
            "--exits",
            EXITS,
            "--report-dir",
            DIR,
            "--xray",
            XRAY,
            "--timeout",
            "8",
        ]
        if os.path.exists(TARGETS):
            command += ["--targets", TARGETS]
        if os.path.exists(PROPOSED):
            try:
                pool = read_json(PROPOSED, [])
                count = max(0, int(settings.get("max_proposed", 5)))
                if pool and count:
                    sample = random.sample(pool, min(count, len(pool)))
                    selected = os.path.join(DIR, "selected.json")
                    write_json(selected, sample)
                    command += [
                        "--proposed",
                        selected,
                        "--max-proposed",
                        str(len(sample)),
                    ]
            except Exception as exc:
                logger.warning("cannot select proposed exits: %s", exc)
        logger.info("running exit benchmark")
        started = time.time()
        result = subprocess.run(
            command, capture_output=True, text=True, timeout=900
        )
        report_fresh = (
            os.path.exists(REPORT) and os.path.getmtime(REPORT) >= started
        )
        if result.returncode not in (0, 2) or not report_fresh:
            logger.warning(
                "exit benchmark failed (rc=%s, fresh=%s): %s",
                result.returncode,
                report_fresh,
                (result.stderr or "")[-500:],
            )
            return False
        settings = load_settings()
        settings["last_run"] = datetime.now(timezone.utc).isoformat(
            timespec="seconds"
        )
        save_settings(settings)
        return True
    except Exception as exc:
        logger.warning("exit benchmark failed: %s", exc)
        return False
    finally:
        _LOCK.release()


def run_test(url):
    """Test one URL through the first configured exit; return a result dict."""
    if not os.path.exists(EXITS):
        return {"error": f"no exits configured at {EXITS}"}
    if not os.path.exists(XRAY):
        return {"error": "xray binary not installed"}
    try:
        result = subprocess.run(
            [
                sys.executable,
                TOOL,
                "test",
                "--exits",
                EXITS,
                "--url",
                url,
                "--xray",
                XRAY,
                "--timeout",
                "15",
            ],
            capture_output=True,
            text=True,
            timeout=120,
        )
        if result.returncode != 0 and not result.stdout.strip():
            return {"error": (result.stderr or "test failed")[-300:]}
        return json.loads(result.stdout)
    except Exception as exc:
        return {"error": str(exc)}


def is_due(settings, now=None):
    if not settings.get("enabled"):
        return False
    now = now or datetime.now(timezone.utc)
    last_run = settings.get("last_run")
    if not last_run:
        return True
    try:
        previous = datetime.fromisoformat(last_run)
    except ValueError:
        return True
    if previous.tzinfo is None:
        previous = previous.replace(tzinfo=timezone.utc)
    hours = max(1, int(settings.get("interval_hours", 6)))
    return (now - previous).total_seconds() >= hours * 3600


def tick():
    """Called by the scheduler every minute."""
    try:
        settings = load_settings()
        if is_due(settings):
            run_bench()
    except Exception as exc:
        logger.warning("exit benchmark tick failed: %s", exc)
