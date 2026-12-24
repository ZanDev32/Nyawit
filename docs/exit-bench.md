# Exit routing, benchmarks and the client split

Two related features live behind the panel:

- **Exit Routing** (server side): every VPN service can be sent out through the
  VPS directly or through an exit node, chosen automatically from a benchmarked
  pool.
- **Client Split** (device side): the sing-box subscription template decides
  which traffic enters the VPN at all (CN domains direct, everything else
  proxied).

Both are managed from the dashboard and need no configuration outside the
project. State lives under `/var/lib/nyawit/`.

## CLI

`tools/exit_bench.py` still works standalone (Python 3.10+, `curl`, `xray`):

```bash
# scrape candidates from subscription URLs
python3 tools/exit_bench.py scrape \
  --sources exits/sources.txt \
  --output exits/candidates.json \
  --saved /var/lib/nyawit/exit-bench/saved-all.json

# benchmark exits / candidates
python3 tools/exit_bench.py bench \
  --exits exits.json \
  --targets targets.json \
  --proposed candidates.json --max-proposed 12 \
  --report-dir bench/ --xray /usr/local/bin/xray

# one-off site test through the active exit
python3 tools/exit_bench.py test --exits exits.json \
  --url https://chatgpt.com/ --xray /usr/local/bin/xray
```

`bench --browser` uses Byparr for bot-protected services instead of curl.
Verdict is `PASS` only when every `required` target returns HTTP 200. Results
carry a `checks` map plus `latency_s` (median of successful requests).

## Autonomous routing (panel)

`app/services/exit_routing.py` (public facade over `exit_state.py`,
`exit_policy.py`, `exit_config.py` and `exit_ops.py`):

- full scrape + benchmark every `interval_hours` (default **3 h**);
- active-exit health probe every `health_minutes` (default **5 min**);
- up to `backups_per_service` (default **8**) verified backups per service;
- a healthy active exit is kept; a failing service is moved to its best backup
  and a scrape/refresh starts; the failing node stays in the shared pool for
  the other services;
- ranking is **fastest first, then the most covered services**, used to order
  backups and pick an exit when none is active;
- ChatGPT / Claude / Grok count only HTTP 200; ChatGPT, Claude and Copilot are
  validated with Byparr (Cloudflare solve) on every health pass, and a
  challenged active exit is replaced by the first backup that returns 200.

Routing is pushed to NyawitNode over gRPC (`RestartBackend`), so the panel needs
no host mount. Each service has a mode: `oversee` (exit node) or `current`
(machine exit). Defaults: chatgpt, claude, grok, copilot, play → `oversee`;
the rest → `current`.

QUIC (UDP/443) is rejected after the exit domain rules on both Xray and the
Hysteria2 ACL: a ClientHello split across datagrams can miss the sniffer and
would otherwise fall through to `direct`, exposing the VPS IP to the service.
Clients fall back to TCP, which the domain rules do match.

Each service can select its exit country (`country`, ISO 3166-1 alpha-2, or
`null` for any country) through `PUT /api/exits/services/{id}/country` or the
Exits dashboard. The effective country of an exit is `google_geo.country` when
the bench probed Google's view (`app/services/google_geo.py`: `google.com` html
`lang` and the `play.google.com` footer region), else `geo.country`. `play`
defaults to `ID` (`required_google_country`) when no override is stored.
`reconcile` only considers exits whose effective country matches, `set_active`
refuses a mismatched pick, and `build_config` raises if a service domain would
be sent to an exit outside its country. With no qualifying exit the service is
marked `unsatisfiable` in `routing.json` and its domains stay direct; the
SG-labelled exit Google reads as IR is refused.

Custom proxy lists are managed as `settings.sources` (one `http(s)://` URL per
line, validated and deduplicated). `tools/exit_bench.py scrape` fetches those
lists, parses `ss://` entries and merges them into the candidate pool on the
next refresh.

Free Indonesian HTTP/SOCKS proxies die often. `tools/id_exit_heal.py` runs
inside the panel container (host cron) and, when the active `play` exit is
dead or is a datacentre exit whose ordinary geo disagrees with `ID`, scans the
Indonesian proxy lists, verifies candidates against the Play endpoints and
Google's geo, adds them to the pool and promotes the best through the panel
API.

## API

All routes require a sudo-admin bearer token. Interactive docs:
`/docs` (Basic auth with a sudo admin), `/redoc`, `/openapi.json`.

| Method | Path | Purpose |
|---|---|---|
| GET | `/api/exits/report` | latest benchmark report |
| GET | `/api/exits/report/download` | report as a JSON attachment |
| GET | `/api/exits/routing` | per-service active/backups, nodes, geo |
| POST | `/api/exits/refresh` | scrape + benchmark + re-apply (202) |
| GET | `/api/exits/settings` | schedule, sources, backups |
| PUT | `/api/exits/settings` | update settings |
| POST | `/api/exits/services` | add a routed service |
| PUT | `/api/exits/services/{id}/active` | set active exit for a service |
| PUT | `/api/exits/services/{id}/mode` | `oversee` / `current` |
| PUT | `/api/exits/services/{id}/country` | set or clear exit country |
| POST | `/api/exits/nodes/{label}/refresh` | re-test one node |
| POST | `/api/exits/test` | test a URL through the active exit |
| GET | `/api/split/settings` | client split preset |
| PUT | `/api/split/settings` | update preset (regenerates template) |
| GET | `/api/split/options` | supported CN rule-sets |
| GET | `/api/split/preview` | preview generated sing-box template |

## Dashboard

- **Exit Routing** (`/exits`): world map with traffic arcs, 1:1 service grid,
  active/backup node list with speed, click-to-promote, run/refresh/download.
- **Client Split** (`/split`): CN Direct preset toggle (default off), editable
  domain chips / bulk editor, rule-set checkboxes, DNS split, template preview.

See `docs/split-tunnel.md` for the client-side design.

## Security

Scraped exits are untrusted infrastructure: their operators can see which
domains a client connects to and can disappear at any time. Treat them as
throwaway egress, not as a place for accounts you care about.
