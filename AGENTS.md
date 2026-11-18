# AGENTS.md — `ZanDev32/marzneshin`

Panel + node backend for `nyawitvpn.tech`. Read before changing anything that
runs on the VPN host.

## Deploy contract

`master` is production. **Push = deploy**: Dokploy rebuilds the panel image from
this repo and recreates the stack (panel, node, byparr). There is no staging
branch and no manual build step.

```
git push origin master     # the only supported way to ship a change
```

**Never** make a change by writing into a running container or into a bind-mounted
state directory on the host (`/var/lib/marznode`, `/var/lib/nyawitnode`,
`/etc/dokploy/compose/...`). Those writes are invisible to git, die on rebuild, and
leave no history — put the change here instead.

Host-only state is out of scope for this repo and may be edited directly: cron
entries, `~/tools/bin` symlinks, runtime logs, and the knowledge base at `~/.vps-kb`.

## What lives where

| Path | Role |
|---|---|
| `app/` | panel API, routing rules (`services/exit_routing.py`), users, inbounds |
| `tools/` | `exit_bench.py` (exit benchmarking), `vpn-health` (node health check) |
| `docs/` | `exit-bench.md`, `split-tunnel.md`, `ops-node.md` (runtime + triage) |
| `nyawitnode/` | vendored copy of the node backend for local development |
| `deploy/` | deployment helpers |

The node container runs the `nyawitvpn/nyawitnode` image, built from the separate
`marznode` repo. Changing node-backend behaviour therefore requires that repo too;
`nyawitnode/` here is only a working copy.

## Restart semantics (matters for review)

Xray keeps inbound users in memory only. Every deploy restarts the backend and
drops all VLESS accounts until `resync_users` runs (panel startup, or after a
routing push). Hysteria2 keeps working because it authenticates through
`marznode-hysteria-auth` — so "Hy2 works, VLESS doesn't" means *users missing*,
not a protocol problem.

After any deploy that touches the node, run on the host:

```
~/projects/NyawitVPN/marzneshin/tools/vpn-health
```

Nine local checks, ~2 s, including a real subscription → REALITY → egress round
trip. It exits non-zero when users are actually broken.

## Conventions

- Routing rules are generated once and pushed to both Xray and the Hysteria2 ACL.
  Never hand-edit `hysteria_config.yaml`: it is overwritten on the next push and
  the two protocols drift.
- Exit selection modes are per service: `oversee` lets the panel move a service to
  a backup exit on failure. Services pinned for AI providers must not silently
  hop — a changed egress IP is an account-suspension signal.
- Do not put secrets in this repo. Tokens and keys live in `~/.ssh/`,
  `~/.dokploy_key`, and the compose `.env`.
- Keep diffs scoped; do not reformat unrelated code.
