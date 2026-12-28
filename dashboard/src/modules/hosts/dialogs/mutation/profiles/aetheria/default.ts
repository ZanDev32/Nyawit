import { AetheriaSchemaType } from "./schema";

export const aetheriaProfileDefaultValue: AetheriaSchemaType = {
    sni: "bing.com",
    port: 3479,
    address: "",
    weight: 1,
    remark: "",
    alpn: "",
    allowinsecure: true,
    is_disabled: false,
    pin_sha256: "",
    header_type: "webrtc",
};
