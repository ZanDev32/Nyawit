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

Verdict is `PASS` only when every target marked `required` returns HTTP 200.
Targets default to the major AI services (ChatGPT, Claude, Gemini, Grok,
Perplexity, Copilot, DeepSeek, Mistral, Meta AI, Poe) and can be overridden with
`--targets` (JSON list of `{name, url, required}`). Each result carries a
`checks` map. Output is a Markdown table on stdout plus `latest.md` and
`latest.json`.

Exit codes: `0` current exit healthy, `2` current failed but an alternative
passed, `1` nothing passed.

## Scheduled runs

The panel runs the benchmark itself; the image ships an `xray` binary. Settings
live in `/var/lib/marzneshin/exit-bench/settings.json` and are edited from the
dashboard: enable it, pick an interval (1-168 hours), and list subscription URLs
under **Exit sources**. Each scheduled run:

1. scrapes those sources into `proposed.json` (skipping exits already in
   `exits.json`),
2. benchmarks `exits.json` plus a random sample of up to `max_proposed` new
   candidates (so fresh nodes rotate across runs),
3. writes `latest.json`.

Scraped nodes are benchmarked only — they are never applied to a node
automatically. Targets come from `targets.json` (defaults cover the major AI
services).

The tool never rewrites a node config and never restarts a service. Switching
an exit stays a manual, reviewable change.

## Dashboard

The panel exposes these sudo-admin endpoints and an **Exits** page:

| Endpoint | Purpose |
|---|---|
| `GET /api/exits/bench` | latest report |
| `GET /api/exits/bench/download` | report as a JSON attachment |
| `POST /api/exits/run` | run the benchmark now (background) |
| `GET/PUT /api/exits/settings` | schedule (enabled, interval_hours) |
| `POST /api/exits/test` | test one URL through the first configured exit |

The page shows the report (dynamic target columns), a manual **Refresh**, **Run
now** (polls until the background run finishes), **Download**, and a **Settings**
sheet with the schedule and the custom site tester. `/var/lib/marzneshin` is
root-owned for the host user, so host-side writes go through `docker exec`.

## Autonomous routing

Every AI service must stay reachable; there is no "minimum active" concept.
`app/services/exit_routing.py` keeps the pool healthy:

- a full scrape + benchmark runs every `interval_hours` (default **3h**);
- the active exit is probed every `health_minutes` (default **5m**); a failing
  service is switched to its best backup immediately, the broken exit is
  removed from the pool, and a new scrape starts in the background;
- each service keeps up to `backups_per_service` (default **8**) verified
  backups;
- the active exit for a service is the node covering the most services;
- routing is pushed to marznode over gRPC (`RestartBackend`) — the panel does
  not need a host mount;
- ChatGPT/Gemini/Grok count only HTTP 200; bot-protected services count any
  non-5xx response.

The dashboard `/exits` page shows a world map (VPS + active exits with traffic
arcs), a 1:1 grid of AI services, and the active/backup node list for the
selected service with per-node refresh.

Dokploy rebuilds the image on every push to `master`, including the dashboard
and the bundled xray.

## Security

Public subscription nodes are untrusted infrastructure. Their operators can see
which domains a client connects to, and can rate-limit or disappear at any
time. TLS protects credentials, but metadata still leaks. Use scraped exits for
throwaway traffic, not for accounts you care about; prefer an exit you control.
