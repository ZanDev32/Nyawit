FROM tobyxdd/hysteria:v2 AS hysteria-image
FROM golang:1.25-alpine AS sing-box-build
RUN apk add --no-cache git \
 && git clone --depth 1 --branch v1.14.4 https://github.com/SagerNet/sing-box.git /src
WORKDIR /src
RUN CGO_ENABLED=0 go build -tags with_v2ray_api -trimpath \
    -ldflags "-X github.com/sagernet/sing-box/constant.Version=v1.14.4" \
    -o /sing-box ./cmd/sing-box

FROM python:3.12-alpine

ENV PYTHONUNBUFFERED=1

COPY --from=hysteria-image /usr/local/bin/hysteria /usr/local/bin/hysteria
COPY --from=sing-box-build /sing-box /usr/local/bin/sing-box

WORKDIR /app

COPY . .

RUN apk add --no-cache curl unzip

RUN ARCH="$(uname -m)" && \
    case "$ARCH" in \
      x86_64)   MACHINE='64' ;; \
      aarch64)  MACHINE='arm64-v8a' ;; \
      armv7l)   MACHINE='arm32-v7a' ;; \
      armv6l)   MACHINE='arm32-v6' ;; \
      riscv64)  MACHINE='riscv64' ;; \
      s390x)    MACHINE='s390x' ;; \
      *) echo "unsupported arch: $ARCH" && exit 1 ;; \
    esac && \
    TMP_DIR="$(mktemp -d)" && \
    ZIP_FILE="${TMP_DIR}/Xray-linux-${MACHINE}.zip" && \
    curl -fsSL -o "$ZIP_FILE" "https://github.com/XTLS/Xray-core/releases/download/v26.3.27/Xray-linux-${MACHINE}.zip" && \
    unzip -q "$ZIP_FILE" -d "$TMP_DIR" && \
    install -m 755 "${TMP_DIR}/xray" /usr/local/bin/xray && \
    install -d /usr/local/share/xray/ && \
    install -m 644 "${TMP_DIR}/geoip.dat" /usr/local/share/xray/geoip.dat && \
    install -m 644 "${TMP_DIR}/geosite.dat" /usr/local/share/xray/geosite.dat && \
    rm -rf "$TMP_DIR"

ENV XRAY_EXECUTABLE_PATH=/usr/local/bin/xray \
    XRAY_ASSETS_PATH=/usr/local/share/xray \
    XRAY_CONFIG_PATH=/etc/xray/config.json

RUN apk add --no-cache alpine-sdk libffi-dev && pip install --no-cache-dir -r /app/requirements.txt && apk del -r alpine-sdk libffi-dev curl unzip

CMD ["python3", "nyawitnode.py"]
