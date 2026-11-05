"""Probe one URL with Camoufox through an exit SOCKS listener.

Prints one JSON object: {"status": int|null, "blocked": bool, "title": str, "error": str}
"""

import argparse
import json
import os

os.environ.setdefault("MOZ_DISABLE_CONTENT_SANDBOX", "1")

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
    parser.add_argument("--proxy-port", type=int, default=0)
    parser.add_argument("--timeout", type=int, default=25)
    args = parser.parse_args()

    try:
        from camoufox.sync_api import Camoufox
    except Exception as exc:  # browser not installed
        print(json.dumps({"status": None, "blocked": False, "error": f"camoufox: {exc}"}))
        return 0

    options = {
        "headless": True,
        "firefox_user_prefs": {"security.sandbox.content.level": 0},
    }
    if args.proxy_port:
        options["proxy"] = {"server": f"socks5://127.0.0.1:{args.proxy_port}"}

    try:
        with Camoufox(**options) as browser:
            page = browser.new_page()
            response = page.goto(
                args.url, wait_until="domcontentloaded", timeout=args.timeout * 1000
            )
            html = page.content().lower()
            blocked = any(marker in html for marker in BLOCK_MARKERS)
            print(
                json.dumps(
                    {
                        "status": response.status if response else None,
                        "blocked": blocked,
                        "title": page.title()[:120],
                    }
                )
            )
    except Exception as exc:
        print(json.dumps({"status": None, "blocked": False, "error": str(exc)[:200]}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
