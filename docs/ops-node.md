# Node operations

Everything here is about the running `nyawitnode` backend, not the panel code.
Pair it with `docs/exit-bench.md` (exit benchmarking) and `docs/split-tunnel.md`
(China/DNS split).

## Runtime

| Item | Value |
|---|---|
| Container | `compose-generate-primary-application-3vhqem-nyawitnode-1` |
| Image | `nyawitvpn/nyawitnode:singbox-1.14.4` (marznode fork, `python3 nyawitnode.py`) |
| Processes | Xray + Hysteria 2. The `singbox` tag is historical; no sing-box process runs today |
| Config dir | `/var/lib/nyawitnode` (bind mount, same path on host) |
| Ports | 443/tcp+udp, 1080/tcp+udp |

`xray_config.json` holds inbounds, exits and routing. `hysteria_config.yaml` holds
the Hy2 listener, auth command and ACL. Xray is started with `-config stdin:` from
an in-memory object built at boot from that file, so **edits to the file take
effect only after a node restart**; the panel also fetches the live config over
gRPC, patches `routing`, pushes it back and re-saves it.

## Transport and kernel baseline

The node runs two transports: Xray VLESS+REALITY on 443/tcp with
`xtls-rprx-vision` and Chrome uTLS, and Hysteria 2 on 443/udp with ports
20000-20009 for hopping. When a host row leaves ALPN empty,
`app/utils/share.py` defaults it to `h2` for REALITY so the ClientHello matches
the h2 dest site. A host row can still override it.

Compose sets `tcp_fastopen=3`, `tcp_congestion_control=bbr` and
`somaxconn=4096` for the node container. `fq` and the UDP buffer sizes are
host-wide: they cannot be set through container sysctls on this Docker/runc
version (runc rejects `net.core.default_qdisc` and `net.core.rmem_max`), so keep
them in the host sysctl config. `tools/vpn-health` warns if the container is not
on bbr/fastopen or if the host qdisc is not `fq`.

## Restarts drop every VLESS user

The Xray inbound carries zero static `clients` — accounts are added through the
gRPC API and live in node memory only. Any backend restart (panel deploy, routing
push, crash recovery, `docker restart`) loses them until
`app/nyawitnode/operations.py:resync_users` runs, which happens on panel startup
and after a routing push (six attempts, 5 s apart).

Symptom: every VLESS client is rejected within ~15 ms while Hysteria2 keeps
working — Hy2 authenticates through `marznode-hysteria-auth`, a different path, so
"Hy2 is fine" does not mean the node is fine.

Recovery: push routing from the panel, or restart the panel container so
`nodes_startup()` resyncs.

## REALITY

One inbound on 443, `flow xtls-rprx-vision`, `fp chrome`, empty `shortId`, and a
**borrowed** `dest` (`www.dmm.com:443`, `serverNames: ["www.dmm.com"]`). Unauthenticated
probers are relayed to the real dest and receive its genuine certificate — that is
REALITY working, not a misconfiguration.

The dest is deliberately not a Cloudflare-fronted site: Xray's docs note that a
free-CDN target turns the node into that CDN's forwarder, and this one was moved off
`www.deepl.com` (AS13335) for that reason. `www.dmm.com` sits on CloudFront's HK edge
(sub-millisecond), speaks TLS 1.3 + h2, and its `*.dmm.com` certificate covers the SNI.
Any replacement must still pass the same checks: TLS 1.3, h2, a non-empty handshake
response, a certificate covering the SNI, and no redirect on the host.

`nyawitvpn.tech` is Cloudflare-proxied, so it cannot serve as `dest` without a
DNS-only hostname terminating TLS on this box. Switching dest is an all-or-nothing
change: the panel inbound `config.sni` and every issued subscription link carry the
SNI, so both change together and clients must refresh their subscription.

## Hysteria2 TLS

Hy2 serves the Let's Encrypt certificate Traefik already holds for
`nyawitvpn.tech` (`/etc/dokploy/traefik/dynamic/acme.json`), copied to
`/var/lib/nyawitnode/server.crt|key`. Host rows for Hy2 inbounds carry
`sni=nyawitvpn.tech` and `allowinsecure=0`, so links look like
`hysteria2://…@202.73.4.145:443?sni=nyawitvpn.tech` — trusted chain, nothing to
accept blindly.

Why it matters: clients (Hiddify 5.x, sing-box) refuse TLS in insecure mode
without a pinned certificate and warn "This proxy is not secure". Their link
parsers also drop `pinSHA256`, so pinning the old self-signed cert is not an
option — the certificate must verify against the public roots.

`tools/hy2-cert` owns this end to end: it extracts the cert from the ACME store
(root-owned, via a throwaway container), installs it, fixes the host rows, and
restarts **only** hysteria2 through the panel (xray untouched, so no VLESS
resync is needed). Cron runs it daily so the ~30-day LE renewal is picked up
automatically; `hy2-cert status` prints installed vs ACME fingerprints. The
previous self-signed pair is kept as `server.crt.selfsigned` / `.selfsigned.key`.

## Hysteria2 port hopping

Carriers throttle or block a single UDP port, so the node also answers on
`20000-20009/udp`. `docker-compose.yml` publishes each port onto the container's
`443/udp`, and Docker DNATs them to the one Hysteria2 listener — the server config
keeps `listen: :443` and knows nothing about the range.

The panel tells sing-box clients to hop: `HY2_HOP_PORTS=20000-20009` and
`HY2_HOP_INTERVAL=30s` (set in `docker-compose.yml`) make `app/utils/share.py`
rewrite Hysteria2 outbounds to `server_ports: ["20000:20009"]` plus `hop_interval`.
`server_port` is removed in the same step because sing-box rejects it alongside
`server_ports`. An empty `HY2_HOP_PORTS` disables the rewrite and keeps plain `:443`.

Clash has no Hysteria2 renderer and base64 link subscriptions cannot express a port
range, so those clients stay on `:443`. Client sing-box must be ≥1.11 for
`server_ports`. The provider security group must allow the whole UDP range; host DNAT
alone is not enough.

## Exit routing

Eleven Shadowsocks exits, resolved per service by `app/services/exit_routing.py`
and pushed to both backends:

- Xray gets `outbounds` plus `routing.rules`.
- Hysteria2 gets an `acl` whose `exit` outbound dials the `hy2-socks` inbound on
  `127.0.0.1:1082`, so Hy2 traffic re-enters Xray and hits the same rules.
  Hysteria's `sniff` is enabled for TCP 80/443 and UDP 443: its ACL can only
  match the address the client dialed, so a client that resolves the domain
  itself and dials the IP would otherwise miss every `suffix:` rule and go
  direct. Xray does the same through inbound sniffing.

Never hand-edit the Hy2 ACL: it is generated from the same rule set, and a manual
edit is overwritten on the next push while the two protocols silently drift.

Modes per service: `oversee` (panel may move the service to a backup exit when the
active one fails) and `current` (machine exit). Services in `oversee` change exit
IP on failure, which is exactly the pattern AI platforms score as account takeover;
treat an exit switch as an incident.

Known concentration risk: most of the backup pool sits in one `/24` behind two
provider passwords, so a single subnet block removes half the fallbacks.

## Access logging

`log.access` is enabled deliberately and writes every connection — client IP,
username, destination domain — to `/var/lib/nyawitnode/access.log`. It grows with
traffic, so keep it bounded (`vpn-health` warns at 50 MB, fails at 500 MB). Truncate
in place:

```bash
docker exec <node> sh -c ': > /var/lib/nyawitnode/access.log'
```

`loglevel` cannot be `none` or `error`: `backends/xray/_runner.py` forces it back
to `warning`, and the panel reads the process stream.

## Health check

`tools/vpn-health` (linked as `~/tools/bin/vpn-health`) runs nine local checks in
about two seconds: node processes, 443/1080 listeners, REALITY fallback
certificate, all exits reachable, a real subscription → tunnel → `gstatic` 204 +
`chatgpt.com` 200, panel, and access-log size. `vpn-health quick` skips the tunnel
round trip.

A cron entry runs the quick variant every five minutes into
`~/.vpn-health.log` (capped at 2000 lines). That log is the only history of node
health, and therefore what dates a block.

## Block triage

Decide *which* block before changing anything. Tier durations come from
USENIX'23 (180 s triple block) and IMC'20 (port blocks; one IP block lasting over a
week, with no Tor-style 12 h re-probe).

| Symptom | Tier | Action |
|---|---|---|
| Drops and recovers in 2–3 min | 180 s triple block (client IP + server IP + port) | nothing; changing ports does not help. Fix the protocol's outer shell, not the port |
| ICMP ok, TCP port dead, SSH ok | port block | move the port once from the panel; expect escalation if repeated |
| ICMP ok, all TCP dead, UDP alive | IP-level TCP drop | do **not** change ports. Move clients to Hysteria2/IPv6 and wait; expect ~a week, not hours |
| ICMP dead from CN, alive from abroad | same as above (ICMP may be filtered separately) | as above |
| dead everywhere | server/host problem | `docker ps`, provider status page |

Never rotate ports repeatedly on one IP: 2022 GFW Report data shows port blocks
escalating to whole-IP blocks.
