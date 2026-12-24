# Kubernetes deployment

A Kustomize bundle for running the panel stack (Marzneshin + PostgreSQL +
Byparr) in Kubernetes, with an optional NyawitNode manifest.

## What it creates

| Object | Purpose |
|---|---|
| `Namespace/nyawitvpn` | isolates the stack |
| `StatefulSet/postgres` + `Service` | PostgreSQL 16 with a PVC |
| `Deployment/marzneshin` + `Service` + PVC | API, dashboard and subscriptions |
| `Deployment/byparr` + `Service` | Cloudflare solver for exit probes |
| `Ingress/marzneshin` | HTTPS entry point |
| `Deployment/nyawitnode` (optional) | proxy node in the same cluster |

The panel container runs `alembic upgrade head` before starting, so migrations
are applied on every rollout. The panel keeps `replicas: 1`: its APScheduler
jobs (usage accounting, exit benchmarks, health checks) are in-process and must
not run twice.

## Prerequisites

- Kubernetes 1.27+
- A default `StorageClass`
- An ingress controller (the manifest assumes `ingressClassName: nginx`)
- Images pushed to a registry: `ghcr.io/zandev32/nyawitvpn:nightly` is built by
  the package workflow; build and push `nyawitnode/` if you use the node
  manifest.

## Configure

1. Edit `secret.yaml`: set `postgres-password`, `database-url` (same password,
   URL-encoded) and `webhook-secret`.
2. Edit `configmap.yaml`: set `SUBSCRIPTION_URL_PREFIX` to the public panel URL.
3. Edit `ingress.yaml`: set the host in `rules` and `tls`, and the TLS secret.
4. Change the image tag in `marzneshin.yaml` if you do not track `nightly`.

## Apply

```bash
kubectl apply -k deploy/kubernetes
kubectl -n nyawitvpn rollout status deploy/marzneshin
```

Create the first sudo admin:

```bash
kubectl -n nyawitvpn exec -it deploy/marzneshin -- \
  python3 nyawit-cli.py admin create -u admin --sudo
```

Then open the panel, sign in, and add nodes from **Nodes**.

## Optional proxy node

Apply `nyawitnode.yaml` (or uncomment it in `kustomization.yaml`) and register
the node with:

- address `nyawitnode-grpc`
- port `53042`
- connection backend `grpcio` (the manifest runs with `INSECURE=True`)

The `LoadBalancer` service exposes the proxy ports (`443/tcp`, `443/udp`,
`1080/tcp`, `1080/udp`) to clients. For TLS to the panel, set `INSECURE=False`,
export the panel certificate from **Nodes → settings** (`/api/nodes/settings`),
store it in a Secret, and mount it as `SSL_CLIENT_CERT_FILE`. The node then
listens with its generated keypair under `/var/lib/nyawitnode`.

## Validate locally

```bash
kubectl kustomize deploy/kubernetes > /tmp/nyawitvpn.yaml
kubeconform -strict -summary /tmp/nyawitvpn.yaml
kubeconform -strict -summary deploy/kubernetes/nyawitnode.yaml
```
