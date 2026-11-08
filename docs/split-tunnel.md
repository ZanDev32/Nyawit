# Client split tunnel (sing-box template)

The panel owns the split-tunnel rules served to sing-box clients. There is no
template or rule list outside the project: settings live in
`/var/lib/marzneshin/split.json` and the generated template is written to
`/var/lib/marzneshin/templates/sing-box.json`, which
`SINGBOX_SUBSCRIPTION_TEMPLATE` points at.

## Behaviour

- Prebuilt regional presets: **China (CN)**, **Iran (IR)** and **Russia (RU)**.
  Each is **off by default**; turn one on to route its traffic direct.
- Every preset is editable (domains, rule-sets) but cannot be deleted.
- Matching traffic uses `dns-cn` and `direct`; everything else uses `proxy` with
  `dns-remote`.
- The template targets the sing-box 1.13+ schema (rule actions `sniff` /
  `hijack-dns`, typed DNS servers, `route.default_domain_resolver`). It is
  verified against `ghcr.io/sagernet/sing-box:v1.14.4` with
  `sing-box check`; deprecated fields (`override_android_vpn`, `store_rdrc`,
  legacy special outbounds) are removed.
- The preset can be edited (domains, rule-sets) but not deleted.
- Saving regenerates the template atomically; subscriptions pick it up on the
  next request.

Defaults (all presets off):

- suffixes: `.cn`, `edu.cn`, `net.cn`, `org.cn`, `njxzc.17gz.org`,
  `njxzc.edu.cn`, `aetc.cn`, plus the original inline `cn-extra` list
  (Alipay/Alibaba/Tencent: `utdid.com`, `alipay.net`, `alipay-cloud.com`,
  `alipay-inc.com`, `alibabacloud.com`, `aliyuncs.com`, `alibaba-inc.net`,
  `antsharecloud.com`, `tmall.hk`, `wechatpay.com`, `weixincdn.com`,
  `datong.com`, `mqq.com`, `vod.tencentapi.com`).
- CN rule-sets: `geosite-cn`, `geosite-geolocation-cn`, `geosite-alibaba`,
  `geosite-tencent`, `geosite-pinduoduo`, `geosite-58tongcheng`,
  `geosite-meituan`, `geoip-cn`.
- Iran: 25 domains (`.ir`, digikala, aparat, divar, snapp, banks, news…) plus
  `geosite-category-ir` + `geoip-ir` (same data the upstream Xray template uses
  via `.ir` / `geoip:ir`).
- Russia: 40 domains (`.ru`, `.su`, `.рф`, yandex, vk, mail.ru, ozon,
  wildberries, avito, sber, gosuslugi, rutube, telecoms…) plus
  `geosite-category-ru` + `geoip-ru`. Curated from
  [ru-routing-dat](https://github.com/GrimbirdUsers/ru-routing-dat) categories;
  that repo ships `.dat` only, so the sing-box rule-sets come from SagerNet.
- DNS: `https://223.5.5.5/dns-query` (cn), `https://1.1.1.2/dns-query`
  (remote), `local` (local), strategy `prefer_ipv4`, final `proxy`.

When the preset is off, the generated template contains only
`dns-remote`/`dns-local` and no CN rules.

## API

Sudo-admin bearer token required.

| Method | Path | Purpose |
|---|---|---|
| GET | `/api/split/settings` | current preset and DNS settings |
| PUT | `/api/split/settings` | save + regenerate template |
| GET | `/api/split/options` | supported rule-sets (tag + label) |
| GET | `/api/split/preview` | generated template JSON |

## Dashboard

`/split` (**Client Split**):

- preset status card with master + preset switches;
- domain chips (add/remove) with a bulk editor;
- labelled rule-set checkboxes;
- DNS split fields and default outbound;
- template preview + download.

## Schema

```json
{
  "enabled": true,
  "schema": 3,
  "presets": {
    "cn": {"enabled": false, "domains": ["..."], "rule_sets": ["geosite-cn"]},
    "ir": {"enabled": false, "domains": ["..."], "rule_sets": ["geosite-category-ir"]},
    "ru": {"enabled": false, "domains": ["..."], "rule_sets": ["geosite-category-ru"]}
  },
  "dns_cn": "https://223.5.5.5/dns-query",
  "dns_remote": "https://1.1.1.2/dns-query",
  "dns_local": "local",
  "dns_strategy": "prefer_ipv4",
  "final": "proxy"
}
```

Schema version 3 migrates the old single CN preset into `presets.cn` and adds
empty-off IR/RU presets, so upgrades do not silently drop sites.
