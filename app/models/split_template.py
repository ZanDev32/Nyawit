from pydantic import BaseModel, Field


class SplitPreset(BaseModel):
    enabled: bool = False
    domains: list[str] = Field(default_factory=list)
    rule_sets: list[str] = Field(default_factory=list)


class SplitSettings(BaseModel):
    enabled: bool = True
    presets: dict[str, SplitPreset] = Field(default_factory=dict)
    dns_cn: str = "https://223.5.5.5/dns-query"
    dns_remote: str = "https://1.1.1.2/dns-query"
    dns_local: str = "local"
    dns_strategy: str = "prefer_ipv4"
    final: str = "proxy"


class SplitRuleSet(BaseModel):
    tag: str
    region: str
    label: str


class SplitRegion(BaseModel):
    id: str
    name: str
    flag: str
    rule_sets: list[str] = Field(default_factory=list)


class SplitOptions(BaseModel):
    regions: list[SplitRegion] = Field(default_factory=list)
    rule_sets: list[SplitRuleSet] = Field(default_factory=list)
