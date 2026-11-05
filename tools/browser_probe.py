"""Probe one URL through Byparr (Cloudflare solver).

Prints one JSON object: {"status": int|null, "blocked": bool, "title": str, "error": str}
The Byparr service uses the proxy configured in its environment (see compose).
"""

import argparse
import json
import os
import urllib.request

BYPARR_URL = os.environ.get("BYPARR_URL", "http://byparr:8191/v1")

BLOCK_MARKERS = (
    "just a moment",
    "attention required",
    "cf-challenge",
    "verify you are human",
    "captcha",
    "unavailable in region",
)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", required=True)
    parser.add_argument("--proxy-port", type=int, default=0,
                        help="unused; kept for bench compatibility")
    parser.add_argument("--timeout", type=int, default=25)
    args = parser.parse_args()

    payload = {
        "cmd": "request.get",
        "url": args.url,
        "maxTimeout": max(180000, args.timeout * 1000),
    }
    try:
        request = urllib.request.Request(
            BYPARR_URL,
            data=json.dumps(payload).encode(),
            headers={"Content-Type": "application/json"},
        )
        raw = urllib.request.urlopen(request, timeout=args.timeout + 150).read()
        data = json.loads(raw)
        solution = data.get("solution") or {}
        html = (solution.get("response") or "").lower()
        status = solution.get("status")
        blocked = any(marker in html for marker in BLOCK_MARKERS)
        print(json.dumps({"status": status, "blocked": blocked, "title": ""}))
    except Exception as exc:
        print(json.dumps({"status": None, "blocked": False, "error": str(exc)[:200]}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
