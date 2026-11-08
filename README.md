<h1 align="center">NyawitVPN</h1>

<p align="center">
    Proxy management panel with exit routing, benchmarked failover and
    client split presets. Built on
    <a href="https://github.com/marzneshin/marzneshin">Marzneshin</a>.
</p>

<p align="center">
    <a href="docs/exit-bench.md">Exit routing</a> ·
    <a href="docs/split-tunnel.md">Client split</a> ·
    <a href="https://nyawitvpn.tech/docs">API docs</a>
</p>

## Table of Contents

- [Overview](#overview)
  - [Docs](#docs)
  - [Features](#features)
  - [Supported Languages](#supported-languages)
- [Marznode](#marznode)
- [Credits](#credits)
- [License](#license)
- [Contributors](#contributors)

# Overview

NyawitVPN is a censorship circumvention tool built on Marzneshin.

Marzneshin controls the [Marznodes](https://github.com/marzneshin/marznode)
connected to it; monitoring/disabling/enabling users on marznode instances while
marznode manages and interacts with vpn backends (such as xray).

### Docs

Marzneshin documentation may be found [here](https://docs.marzneshin.org).

Project-specific docs:

- [Exit routing and benchmarks](docs/exit-bench.md)
- [Client split tunnel (sing-box)](docs/split-tunnel.md)

Interactive API docs: `/docs` (Swagger) and `/redoc`, protected by HTTP Basic
auth with a sudo admin; the schema is at `/openapi.json`. All endpoints are
grouped under `Exits` and `Split` tags.

### Features

- **Web UI** Dashboard
- **Multi Nodes** support for traffic distribution, scalability, and fault tolerance
- Supports protocols **Vmess**, **VLESS**, **Trojan** and **Shadowsocks** as provided by xray
- **Multi-protocol** for a single user
- Manage users' access to inbounds separately using **services**
- **Multi-user** on a single inbound
- Limit users' data and set exire dates
- Reset traffic periodically (daily, weekly,...)
- **Subscription link** compatible with **V2ray** (e.g. V2RayNG, OneClick, Nekoray, etc.), **Clash** and **ClashMeta**
- Automated **Share link** and **QRcode** generator
- System, nodes, traffic statistics, users monitoring
- Integrated **Command Line Interface (CLI)**
- [**Multi-admin** support](https://github.com/marzneshin/marzneshin/issues/73) (WIP)
- Marzneshin is decoupled from VPN backends
- Resilient and fault tolerant node management

- **China split tunneling** in generated Xray and sing-box subscriptions: Chinese destinations, `njxzc.17gz.org`, `njxzc.edu.cn`, AETC, WeChat, Alipay, Taobao, Pinduoduo, Zhuanzhuan, and Dianping bypass the proxy while all other public traffic continues through NyawitVPN. Client DNS and direct connections use IPv4 to support Chinese services that publish unreachable IPv6 addresses.
- **Exit Routing**: per-service egress through the machine or a benchmarked exit
  node; scrape + benchmark every 3 h, health checks every 5 m, up to 8 verified
  backups per service, automatic failover, speed-first ranking, Byparr for
  bot-protected services, and a world-map dashboard.
- **Client split management** in the dashboard: CN / Iran / Russia presets and
  the DNS split are edited in `/split`; the sing-box subscription template is
  regenerated in the project volume — no external config files.

- **Source deployments** build the dashboard and backend together through the repository Dockerfile.

**Deployment and Developer Kit:**

- REST-full API
- Kubernetes and multiple deployment strategy and options (WIP)

### Supported Languages

- Russian (WIP)
- English
- Kurdish (Soranî, Kurmancî)
- Persian
- Arabic
- Simplified Chinese

# marznode

[marznode](https://github.com/marzneshin/marznode) is the backend needed to run proxy servers.

# Credits

NyawitVPN is built on [Marzneshin](https://github.com/marzneshin/marzneshin)
and [marznode](https://github.com/marzneshin/marznode) by Mardin and Dawsh.
Upstream design, documentation and licensing credit belongs to them.
Donation links from upstream are not carried over in this fork.

# License

Published under [AGPL-3.0](./LICENSE).

# Contributors

We ❤️‍🔥 contributors! If you'd like to contribute, please check out our [Contributing Guidelines](https://docs.marzneshin.org/docs/contribution-guideline) and
feel free to submit a pull request or open an issue. We also welcome you to join
our [Telegram](https://t.me/marzneshins) group for either support or contributing guidance.

Check [open issues](https://github.com/marzneshin/marzneshin/issues) to help the progress of this project.

<p align="center">
Thanks to all contributors who have helped Marzneshin:
</p>
<p align="center">
<a href="https://github.com/marzneshin/marzneshin/graphs/contributors">
  <img src="https://contrib.rocks/image?repo=marzneshin/marzneshin" />
</a>
</p>
<p align="center">
  Made with <a rel="noopener noreferrer" target="_blank" href="https://contrib.rocks">contrib.rocks</a>
</p>
