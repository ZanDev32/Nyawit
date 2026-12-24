#!/usr/bin/env python3
"""Scrape, benchmark, and test proxy exits used by Nyawit nodes.

Subcommands
-----------
  scrape  Fetch ss:// nodes from subscription URLs into a candidates file.
  bench   Test exits against AI service targets through temporary Xray SOCKS
          listeners and write a report.
  test    Test one URL through one exit and print the result as JSON.

Only Python's standard library and `curl` are required. `bench` and `test`
additionally need an xray binary (default: `xray` on PATH).

Exit candidates may come from:
  --exits           a JSON list of {"label", "outbound"} (written by the panel)
  --current-config  an outbound tagged "exit" in a marznode xray config
  --saved           a nodes list such as ~/.config/xray-split/nodes.json
  --proposed        the output of `scrape`

Nothing is applied automatically: this tool reports, the operator decides.
"""

from __future__ import annotations

import argparse
import base64
import importlib.util
import statistics
import datetime
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
import urllib.parse
from concurrent.futures import ThreadPoolExecutor


def _load_google_geo():
    path = os.path.join(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
        "app",
        "services",
        "google_geo.py",
    )
    spec = importlib.util.spec_from_file_location("google_geo", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


google_geo = _load_google_geo()

GEO_TARGETS = {"google_lang": "lang", "play_region": "play_region"}

DEFAULT_UA = (
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/141.0.0.0 Safari/537.36"
)
SS_LINK_RE = re.compile(r"ss://[^\s\"'<>]+")

DEFAULT_TARGETS = [
    {"name": "chatgpt", "url": "https://chatgpt.com/", "required": True},
    {"name": "claude", "url": "https://claude.ai/", "required": False},
    {"name": "google-ai", "url": "https://gemini.google.com/", "required": True},
    {"name": "grok", "url": "https://grok.com/", "required": True},
    {"name": "perplexity", "url": "https://www.perplexity.ai/", "required": False},
    {"name": "copilot", "url": "https://copilot.microsoft.com/", "required": False},
    {"name": "deepseek", "url": "https://chat.deepseek.com/", "required": False},
    {"name": "mistral", "url": "https://chat.mistral.ai/", "required": False},
    {"name": "meta", "url": "https://www.meta.ai/", "required": False},
    {"name": "poe", "url": "https://poe.com/", "required": False},
]


# --------------------------------------------------------------------------
# subscription parsing
# --------------------------------------------------------------------------
def b64_text(value: str):
    """Decode base64 (standard or url-safe) with missing padding."""
    value = value.strip()
    if not value:
        return None
    value += "=" * (-len(value) % 4)
    for decoder in (base64.b64decode, base64.urlsafe_b64decode):
        try:
            return decoder(value).decode("utf-8", "ignore")
        except Exception:
            continue
    return None


def decode_subscription(text: str) -> str:
    """Return plain links, decoding a base64 subscription body if needed."""
    if "://" in text:
        return text
    decoded = b64_text(re.sub(r"\s+", "", text))
    return decoded if decoded and "://" in decoded else text


def parse_ss_uri(uri: str):
    """Parse a SIP002 or legacy ss:// URI into (method, password, host, port)."""
    body = uri[5:].split("#", 1)[0]
    if "plugin=" in body:
        return None
    try:
        if "@" in body:
            userinfo, hostpart = body.split("@", 1)
            hostpart = hostpart.split("?", 1)[0].split("/", 1)[0]
            host, port_text = hostpart.rsplit(":", 1)
            userinfo = urllib.parse.unquote(userinfo)
            creds = b64_text(userinfo)
            if creds is None or ":" not in creds:
                creds = userinfo
            if ":" not in creds:
                return None
            method, password = creds.split(":", 1)
        else:
            decoded = b64_text(body.split("?", 1)[0])
            if not decoded or "@" not in decoded:
                return None
            creds, hostpart = decoded.split("@", 1)
            if ":" not in creds:
                return None
            method, password = creds.split(":", 1)
            host, port_text = hostpart.rsplit(":", 1)
        port = int(port_text)
    except Exception:
        return None
    if not host or not method or not password or not 0 < port < 65536:
        return None
    return method, password, host, port


def outbound_for(method, password, host, port):
    return {
        "protocol": "shadowsocks",
        "settings": {
            "servers": [
                {
                    "address": host,
                    "port": port,
                    "method": method,
                    "password": password,
                }
            ]
        },
    }


def server_key(outbound) -> str:
    server = outbound["settings"]["servers"][0]
    return f"{server['address']}:{server['port']}"


# --------------------------------------------------------------------------
# candidate loading
# --------------------------------------------------------------------------
def read_json(path):
    with open(path, "r", encoding="utf-8") as handle:
        return json.load(handle)


def from_exits_file(path):
    candidates = []
    try:
        items = read_json(path)
    except FileNotFoundError:
        return candidates
    except Exception as exc:
        print(f"warn: cannot read {path}: {exc}", file=sys.stderr)
        return candidates
    for index, item in enumerate(items):
        outbound = item.get("outbound")
        if not outbound:
            continue
        candidates.append(
            {
                "label": item.get("label") or f"exit-{index}",
                "source": item.get("source", "exits"),
                "outbound": outbound,
            }
        )
    return candidates


def from_marznode_config(path):
    candidates = []
    try:
        data = read_json(path)
    except Exception as exc:
        print(f"warn: cannot read {path}: {exc}", file=sys.stderr)
        return candidates
    for outbound in data.get("outbounds", []):
        if outbound.get("tag") == "exit":
            clean = {k: v for k, v in outbound.items() if k != "tag"}
            candidates.append(
                {
                    "label": "current (marznode exit)",
                    "source": "marznode",
                    "outbound": clean,
                }
            )
    return candidates


def from_nodes_file(path):
    candidates = []
    try:
        nodes = read_json(path)
    except Exception as exc:
        print(f"warn: cannot read {path}: {exc}", file=sys.stderr)
        return candidates
    for index, node in enumerate(nodes):
        outbound = node.get("outbound")
        if not outbound:
            continue
        candidates.append(
            {
                "label": f"saved-{index} ({node.get('cc', '?')})",
                "source": "nodes",
                "outbound": outbound,
            }
        )
    return candidates


def from_candidates_file(path, limit):
    candidates = []
    try:
        items = read_json(path)
    except FileNotFoundError:
        return candidates
    except Exception as exc:
        print(f"warn: cannot read {path}: {exc}", file=sys.stderr)
        return candidates
    for index, item in enumerate(items[:limit]):
        outbound = item.get("outbound")
        if not outbound:
            continue
        candidates.append(
            {
                "label": item.get("label") or f"proposed-{index}",
                "source": item.get("source", "proposed"),
                "outbound": outbound,
            }
        )
    return candidates


def merge_candidates(*groups):
    """Deduplicate by address:port, preserving first-seen order."""
    merged, seen = [], set()
    for group in groups:
        for candidate in group:
            try:
                key = server_key(candidate["outbound"])
            except Exception:
                continue
            if key in seen:
                continue
            seen.add(key)
            merged.append(candidate)
    return merged


def load_targets(path):
    if not path:
        return DEFAULT_TARGETS
    try:
        targets = read_json(path)
    except Exception as exc:
        print(f"warn: cannot read targets {path}: {exc}", file=sys.stderr)
        return DEFAULT_TARGETS
    return targets or DEFAULT_TARGETS


# --------------------------------------------------------------------------
# network checks
# --------------------------------------------------------------------------
def run(cmd, timeout):
    try:
        return subprocess.run(
            cmd, capture_output=True, text=True, timeout=timeout
        )
    except Exception:
        return None


_PORT_LOCK = threading.Lock()


def free_port() -> int:
    with _PORT_LOCK:
        sock = socket.socket()
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
        sock.close()
    return port


def wait_port(port, timeout=6.0) -> bool:
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            with socket.create_connection(("127.0.0.1", port), 0.3):
                return True
        except OSError:
            time.sleep(0.1)
    return False


def curl_http(port, url, timeout):
    """Return (status, seconds) through the SOCKS listener."""
    result = run(
        [
            "curl", "-s", "-o", "/dev/null", "-w", "%{http_code} %{time_total}",
            "--max-time", str(timeout),
            "--socks5-hostname", f"127.0.0.1:{port}",
            "-A", DEFAULT_UA, url,
        ],
        timeout + 4,
    )
    if not result or not result.stdout:
        return None, None
    parts = result.stdout.split()
    try:
        code = int(parts[0])
        return (code or None), float(parts[1])
    except Exception:
        return None, None


def curl_json(port, url, timeout):
    result = run(
        [
            "curl", "-s", "--max-time", str(timeout),
            "--socks5-hostname", f"127.0.0.1:{port}",
            "-A", DEFAULT_UA, url,
        ],
        timeout + 4,
    )
    if not result or not result.stdout:
        return None
    try:
        return json.loads(result.stdout)
    except Exception:
        return None


def start_xray(outbound, xray):
    port = free_port()
    config = {
        "log": {"loglevel": "error"},
        "inbounds": [
            {
                "tag": "bench",
                "listen": "127.0.0.1",
                "port": port,
                "protocol": "socks",
                "settings": {"udp": False},
            }
        ],
        "outbounds": [dict(outbound, tag="proxy")],
    }
    handle = tempfile.NamedTemporaryFile(
        "w", suffix=".json", delete=False, encoding="utf-8"
    )
    json.dump(config, handle)
    handle.close()
    proc = subprocess.Popen(
        [xray, "run", "-config", handle.name],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    return port, proc, handle.name


def stop_xray(proc, path):
    proc.terminate()
    try:
        proc.wait(timeout=5)
    except Exception:
        proc.kill()
    try:
        os.unlink(path)
    except OSError:
        pass


BOT_PROTECTED = {"claude", "copilot"}
PROBE_SCRIPT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "browser_probe.py")


def browser_http(port, url, timeout):
    """Load a URL with Camoufox through the exit; return a curl-like status."""
    try:
        out = subprocess.run(
            [
                sys.executable, PROBE_SCRIPT,
                "--url", url,
                "--proxy-port", str(port),
                "--timeout", str(min(30, max(10, timeout))),
            ],
            capture_output=True, text=True, timeout=timeout + 25,
        )
        payload = json.loads((out.stdout or "").strip().splitlines()[-1])
    except Exception as exc:
        print(f"warn: browser probe failed: {exc}", file=sys.stderr)
        return None
    if payload.get("blocked"):
        return 403
    return payload.get("status")


def bench_candidate(candidate, xray, timeout, targets, browser=False):
    outbound = candidate["outbound"]
    port, proc, path = start_xray(outbound, xray)
    result = {
        "label": candidate["label"],
        "source": candidate.get("source", "?"),
        "server": server_key(outbound),
        "country": None,
        "latency_s": None,
        "checks": {},
        "verdict": "FAIL",
    }
    try:
        if not wait_port(port):
            result["verdict"] = "UNREACHABLE"
            return result
        if candidate.get("ip"):
            # egress already measured on a previous run; skip the lookup so a
            # parallel bench does not trip ipinfo/ipquery rate limits
            result["ip"] = candidate["ip"]
            result["country"] = candidate.get("egress_country") or None
        else:
            info = curl_json(port, "https://ipinfo.io/json", timeout)
            if not info:
                info = curl_json(
                    port, "https://api.ipify.org?format=json", timeout
                )
            if not info:
                # ipquery answers ip+country but rate-limits harder
                info = curl_json(
                    port, "https://api.ipquery.io/?format=json", timeout
                )
                if info:
                    info = {
                        "ip": info.get("ip"),
                        "country": (info.get("location") or {}).get(
                            "country_code"
                        ),
                        "city": (info.get("location") or {}).get("city"),
                    }
            if info:
                result["country"] = "%s/%s" % (
                    info.get("country", "?"),
                    info.get("city", "?"),
                )
                result["ip"] = info.get("ip")
        try:
            geo = google_geo.probe_port(port, timeout, force=True)
        except Exception:
            geo = {}
        if geo and (geo.get("country") or geo.get("lang") or geo.get("play_region")):
            result["google_geo"] = geo
        ok = True
        times = []
        for target in targets:
            name = target["name"]
            if name in GEO_TARGETS:
                field = GEO_TARGETS[name]
                status = 200 if (result.get("google_geo") or {}).get(field) else None
                result["checks"][name] = status
                continue
            if browser and name in BOT_PROTECTED:
                status, seconds = browser_http(port, target["url"], timeout), None
            else:
                status, seconds = curl_http(port, target["url"], timeout)
            result["checks"][name] = status
            if status is not None and 200 <= status < 400 and seconds:
                times.append(seconds)
            if target.get("required") and status != 200:
                ok = False
        if times:
            result["latency_s"] = round(statistics.median(times), 2)
        result["verdict"] = "PASS" if ok else "FAIL"
    finally:
        stop_xray(proc, path)
    return result


# --------------------------------------------------------------------------
# reporting
# --------------------------------------------------------------------------
def render(results, targets):
    generated = datetime.datetime.now().astimezone().isoformat(timespec="seconds")
    names = [target["name"] for target in targets]
    payload = {"generated": generated, "targets": names, "results": results}
    header = "| Exit | Source | Country | " + " | ".join(names) + " | Latency | Verdict |"
    divider = "|---|---|---|" + "---|" * len(names) + "---|---|"
    lines = ["# Exit benchmark", "", f"Generated: {generated}", "", header, divider]
    for item in results:
        cells = [item["checks"].get(name) for name in names]
        cells = ["-" if cell is None else str(cell) for cell in cells]
        lines.append(
            "| {label} | {source} | {country} | {cells} | {latency}s | {verdict} |".format(
                label=item["label"],
                source=item["source"],
                country=item["country"] or "-",
                cells=" | ".join(cells),
                latency="-" if item["latency_s"] is None else item["latency_s"],
                verdict=item["verdict"],
            )
        )
    current = next(
        (r for r in results if r["label"].startswith("current")), None
    )
    passing = [r for r in results if r["verdict"] == "PASS"]
    lines.append("")
    if current and current["verdict"] == "PASS":
        lines.append(f"**Current exit healthy.** {len(passing)} passing exit(s).")
    elif passing:
        lines.append(
            f"**Current exit failed. Best alternative: {passing[0]['label']} "
            f"({passing[0]['server']}).**"
        )
    else:
        lines.append("**No passing exit found.** Add candidates with `scrape`.")
    return payload, "\n".join(lines) + "\n"


# --------------------------------------------------------------------------
# subcommands
# --------------------------------------------------------------------------
def fetch(url):
    result = run(["curl", "-sL", "--max-time", "20", "-A", DEFAULT_UA, url], 30)
    return result.stdout if result else ""


def cmd_scrape(args):
    try:
        with open(args.sources, "r", encoding="utf-8") as handle:
            urls = [
                line.strip()
                for line in handle
                if line.strip() and not line.startswith("#")
            ]
    except FileNotFoundError:
        sys.exit(f"error: sources file not found: {args.sources}")
    if not urls:
        sys.exit(f"error: no URLs in {args.sources}")
    bad = [url for url in urls if not url.startswith(("http://", "https://"))]
    if bad:
        sys.exit(f"error: sources must be http(s) URLs: {bad[0]}")

    existing = []
    if args.merge and os.path.exists(args.output):
        try:
            existing = read_json(args.output)
        except Exception:
            existing = []
    seen = {server_key(item["outbound"]) for item in existing if "outbound" in item}
    if args.merge and args.saved:
        for node in from_nodes_file(args.saved):
            seen.add(server_key(node["outbound"]))

    added = 0
    for url in urls:
        body = decode_subscription(fetch(url))
        if not body:
            print(f"warn: empty response from {url}", file=sys.stderr)
            continue
        for uri in SS_LINK_RE.findall(body):
            parsed = parse_ss_uri(uri)
            if not parsed:
                continue
            method, password, host, port = parsed
            outbound = outbound_for(method, password, host, port)
            key = server_key(outbound)
            if key in seen:
                continue
            seen.add(key)
            existing.append(
                {
                    "label": f"{host}:{port}",
                    "cc": "?",
                    "source": url,
                    "outbound": outbound,
                }
            )
            added += 1
            if len(existing) >= args.limit:
                break

    with open(args.output, "w", encoding="utf-8") as handle:
        json.dump(existing, handle, indent=2)
    print(f"candidates: {len(existing)} total ({added} new) -> {args.output}")


def cmd_bench(args):
    candidates = merge_candidates(
        from_exits_file(args.exits) if args.exits else [],
        from_marznode_config(args.current_config) if args.current_config else [],
        from_nodes_file(args.saved) if args.saved else [],
        from_candidates_file(args.proposed, args.max_proposed) if args.proposed else [],
    )
    if not candidates:
        sys.exit("error: no candidates found")
    if not shutil.which(args.xray) and not os.path.exists(args.xray):
        sys.exit(f"error: xray binary not found: {args.xray}")

    targets = load_targets(args.targets)
    workers = max(1, min(int(getattr(args, "workers", 8) or 8), len(candidates)))

    def run_one(candidate):
        print(
            f"benchmarking {candidate['label']} "
            f"({server_key(candidate['outbound'])}) ...",
            file=sys.stderr,
        )
        return bench_candidate(
            candidate, args.xray, args.timeout, targets, args.browser
        )

    with ThreadPoolExecutor(max_workers=workers) as pool:
        results = list(pool.map(run_one, candidates))

    payload, markdown = render(results, targets)
    print(markdown)
    if args.report_dir:
        os.makedirs(args.report_dir, exist_ok=True)
        with open(os.path.join(args.report_dir, "latest.json"), "w") as handle:
            json.dump(payload, handle, indent=2)
        with open(os.path.join(args.report_dir, "latest.md"), "w") as handle:
            handle.write(markdown)

    current = next(
        (r for r in results if r["label"].startswith("current")), None
    )
    passing = [r for r in results if r["verdict"] == "PASS"]
    if current and current["verdict"] == "PASS":
        return 0
    return 2 if passing else 1


def cmd_test(args):
    candidates = from_exits_file(args.exits)
    if not candidates:
        sys.exit(f"error: no exits in {args.exits}")
    if args.server:
        candidates = [
            item for item in candidates if server_key(item["outbound"]) == args.server
        ]
        if not candidates:
            sys.exit(f"error: exit {args.server} not found")
    candidate = candidates[args.index]
    port, proc, path = start_xray(candidate["outbound"], args.xray)
    try:
        if not wait_port(port):
            sys.exit("error: exit did not start")
        status, seconds = curl_http(port, args.url, args.timeout)
        print(
            json.dumps(
                {
                    "server": server_key(candidate["outbound"]),
                    "url": args.url,
                    "status": status,
                    "latency_s": round(seconds, 2) if seconds is not None else None,
                },
                indent=2,
            )
        )
        return 0 if status is not None else 1
    finally:
        stop_xray(proc, path)


def main():
    parser = argparse.ArgumentParser(
        description="Scrape, benchmark, and test proxy exits for Nyawit nodes."
    )
    sub = parser.add_subparsers(dest="command", required=True)

    scrape = sub.add_parser("scrape", help="fetch ss:// nodes from subscriptions")
    scrape.add_argument("--sources", required=True, help="file with one URL per line")
    scrape.add_argument("--output", required=True, help="candidates JSON path")
    scrape.add_argument("--saved", help="also skip servers already in this nodes file")
    scrape.add_argument("--limit", type=int, default=300)
    scrape.add_argument(
        "--no-merge", dest="merge", action="store_false",
        help="replace the output file instead of merging",
    )
    scrape.set_defaults(func=cmd_scrape)

    bench = sub.add_parser("bench", help="test candidate exits")
    bench.add_argument("--exits", help="JSON list of {label, outbound}")
    bench.add_argument("--current-config", help="marznode xray config with tag 'exit'")
    bench.add_argument("--saved", help="nodes.json to include as saved backups")
    bench.add_argument("--proposed", help="candidates JSON (scrape output)")
    bench.add_argument("--targets", help="JSON list of {name, url, required}")
    bench.add_argument("--max-proposed", type=int, default=5)
    bench.add_argument("--xray", default="xray", help="xray binary (default: xray)")
    bench.add_argument("--timeout", type=int, default=10, help="per-request seconds")
    bench.add_argument(
        "--workers", type=int, default=8, help="exits benchmarked in parallel"
    )
    bench.add_argument(
        "--browser",
        action="store_true",
        help="use Camoufox for bot-protected services",
    )
    bench.add_argument("--report-dir", help="write latest.json and latest.md here")
    bench.set_defaults(func=cmd_bench)

    test = sub.add_parser("test", help="test one URL through one exit")
    test.add_argument("--exits", required=True, help="JSON list of exits")
    test.add_argument("--url", required=True, help="URL to test")
    test.add_argument("--server", help="address:port to use (default: first)")
    test.add_argument("--index", type=int, default=0)
    test.add_argument("--xray", default="xray")
    test.add_argument("--timeout", type=int, default=15)
    test.set_defaults(func=cmd_test)

    args = parser.parse_args()
    sys.exit(args.func(args))


if __name__ == "__main__":
    main()
