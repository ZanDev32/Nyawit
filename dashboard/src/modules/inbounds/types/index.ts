import { NodeType } from "@nyawit/modules/nodes";

export type ProtocolType =
    "wireguard"
    | "vless"
    | "vmess"
    | "trojan"
    | "shadowtls"
    | "shadowsocks"
    | "shadowsocks2022"
    | "hysteria2"
    | "aetheria"
    | "tuic"

export interface InboundType {
    id: number;
    tag: string;
    protocol: ProtocolType;
    network: string;
    node: NodeType;
    tls: string;
    port?: number;
}

export type Inbounds = InboundType[];
