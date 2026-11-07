from pydantic import BaseModel, Field


class SplitSettings(BaseModel):
    enabled: bool = True
    preset_enabled: bool = False
    cn_domains: list[str] = Field(default_factory=list)
    cn_rule_sets: list[str] = Field(default_factory=list)
    dns_cn: str = "https://223.5.5.5/dns-query"
    dns_remote: str = "https://1.1.1.2/dns-query"
    dns_local: str = "local"
    dns_strategy: str = "prefer_ipv4"
    final: str = "proxy"
