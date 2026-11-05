# Exit benchmark and scraper

`tools/exit_bench.py` keeps the proxy exits behind the panel honest. It
benchmarks the exit currently used by a marznode, the exits saved in a nodes
file, and newly scraped candidates, then reports which ones still pass.

## Why

Node health (`nodes.status`) only proves the panel can reach marznode. It says
nothing about whether the node's egress IP is accepted by services that gate by
region or reputation. A free or datacenter exit can keep working for general
traffic and still fail for `chatgpt.com` or `gemini.google.com`.

## Requirements

- Python 3.10+
- `curl`
- `xray` on `PATH` (or pass `--xray`)

No third-party Python packages.

## Scrape

```bash
python3 tools/exit_bench.py scrape \
  --sources exits/sources.txt \
  --output exits/candidates.json \
  --saved ~/.config/xray-split/nodes.json
```

`sources.txt` holds one subscription URL per line. Plain link lists and base64
subscription bodies are both accepted; only `ss://` entries are imported.
Merging is on by default and deduplicates by `address:port`.

## Bench

```bash
python3 tools/exit_bench.py bench \
  --current-config /var/lib/marznode/xray_config.json \
  --saved ~/.config/xray-split/nodes.json \
  --proposed exits/candidates.json \
  --max-proposed 5 \
  --report-dir bench/
```

Each candidate gets a temporary local Xray SOCKS listener and is checked for:

| Check | Pass condition |
|---|---|
| `ipinfo.io` | reports a country (informational) |
| `chatgpt.com` | HTTP 200 |
| `api.openai.com/v1/models` | HTTP 401 (reachable) |
| `gemini.google.com` | HTTP 200 |

Verdict is `PASS` only when both OpenAI checks succeed. Output is a Markdown
table on stdout plus `bench/latest.md` and `bench/latest.json`.

Exit codes: `0` current exit healthy, `2` current failed but an alternative
passed, `1` nothing passed.

## Cron example (report only)

```cron
23 4 * * *  cd /path/to/marzneshin && python3 tools/exit_bench.py scrape --sources exits/sources.txt --output exits/candidates.json --saved ~/.config/xray-split/nodes.json >> bench/scrape.log 2>&1
17 */6 * * * cd /path/to/marzneshin && python3 tools/exit_bench.py bench --current-config /var/lib/marznode/xray_config.json --saved ~/.config/xray-split/nodes.json --proposed exits/candidates.json --report-dir bench/ >> bench/cron.log 2>&1
```

The tool never rewrites a node config and never restarts a service. Switching
an exit stays a manual, reviewable change.

## Dashboard

The panel exposes `GET /api/exits/bench` (sudo admin) and an **Exits** page under
Management. It reads `EXIT_BENCH_REPORT` (default
`/var/lib/marzneshin/exit-bench/latest.json`), so write the bench output there:

```bash
python3 tools/exit_bench.py bench ... --report-dir /tmp/exit-bench
docker exec -i <marzneshin-container> sh -c \
  'mkdir -p /var/lib/marzneshin/exit-bench && cat > /var/lib/marzneshin/exit-bench/latest.json' \
  < /tmp/exit-bench/latest.json
```

No restart is needed; the page refetches every 60 seconds. The page has a manual
**Refresh** button and a **Settings** panel (auto-refresh interval, only-failing
filter, report path), persisted in browser localStorage. `/var/lib/marzneshin`
is mounted read-only for the host user, so the `docker exec` write (container
root) is the supported path. On this deployment Dokploy rebuilds the image on
every push to `master`, including the dashboard.

## Security

Public subscription nodes are untrusted infrastructure. Their operators can see
which domains a client connects to, and can rate-limit or disappear at any
time. TLS protects credentials, but metadata still leaks. Use scraped exits for
throwaway traffic, not for accounts you care about; prefer an exit you control.
