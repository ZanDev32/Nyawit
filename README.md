<h1 align="center">Nyawit</h1>

<p align="center">
    Proxy management panel with exit routing, benchmarked failover and
    client split presets for China, Iran and Russia.
</p>

Nyawit manages [NyawitNode](https://github.com/ZanDev32/nyawitnode) nodes
(Xray, sing-box and Hysteria backends) and serves subscriptions for V2Ray,
Clash/Meta and sing-box clients.

## Features

- **Dashboard** for users, services, nodes, hosts and admins.
- **Multi-node** deployment with traffic distribution and fault tolerance.
- **Protocols**: VMess, VLESS, Trojan, Shadowsocks (Xray); Hysteria2; sing-box
  inbounds.
- **Services** to grant users access per inbound, with data/expiry limits.
- **Subscriptions** for V2Ray, Clash, Clash Meta and sing-box.
- **Exit Routing**: per-service egress through the machine or a benchmarked
  exit node. Scrape and benchmark every 3 hours, health checks every 5 minutes,
  up to 8 verified backups per service, speed-first ranking and automatic
  failover. Bot-protected services are validated through Byparr.
- **Client Split**: dashboard-managed sing-box presets for China, Iran and
  Russia with a DNS split, generated into the subscription template.
- **Connection Check (`/check`)**: public self-check page for exit IP, split
  routing, IP quality (`ipquery.io` + `proxycheck.io`), WebRTC leaks,
  AI/streaming reachability and optional authoritative DNS-leak detection.
- **API**: OpenAPI/Swagger at `/docs` (protected by sudo-admin Basic auth).

## Documentation

- [Exit routing and benchmarks](docs/exit-bench.md)
- [Client split tunnel](docs/split-tunnel.md)
- [Kubernetes deployment](deploy/kubernetes/README.md)
- Interactive API docs: `/docs`, schema at `/openapi.json`

## Stack

| Component | Role |
|---|---|
| `Nyawit` (this repo) | API, dashboard and subscription server |
| [NyawitNode](https://github.com/ZanDev32/nyawitnode) | Node daemon running the proxy backends |
| Xray / sing-box / Hysteria | Protocol backends on the node |

Docker Compose files are in `docker-compose.yml`; the panel image builds the
dashboard and bundles Xray. NyawitNode is built from `nyawitnode/` with
sing-box 1.14 and the v2ray stats API. Kubernetes manifests live in
[`deploy/kubernetes`](deploy/kubernetes/README.md).

## License

AGPL-3.0. See [LICENSE](./LICENSE).

## Credits

Nyawit and NyawitNode are forks of
[Marzneshin](https://github.com/marzneshin/marzneshin) and
[marznode](https://github.com/marzneshin/marznode) by Mardin and Dawsh.
Upstream design, documentation and licensing credit belongs to them.
