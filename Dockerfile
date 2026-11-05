FROM node:20-slim AS dashboard-build

WORKDIR /app/dashboard

RUN corepack enable && corepack prepare pnpm@9.15.9 --activate

COPY dashboard/package.json dashboard/pnpm-lock.yaml ./
RUN pnpm install --frozen-lockfile

COPY dashboard/ ./
RUN VITE_LATEST_APP_VERSION=self-hosted pnpm build

FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1

RUN apt-get update \
 && apt-get install -y --no-install-recommends curl ca-certificates \
      libgtk-3-0t64 libdbus-glib-1-2 libxt6t64 libasound2t64 libx11-xcb1 \
      libxcomposite1 libxdamage1 libxrandr2 libatk1.0-0t64 libatk-bridge2.0-0t64 \
      libcups2t64 libdrm2 libgbm1 libnspr4 libnss3 libpango-1.0-0 libxfixes3 \
      libxkbcommon0 libxshmfence1 \
 && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY . /app
COPY --from=dashboard-build /app/dashboard/dist /app/dashboard/dist

RUN pip install --no-cache-dir -r /app/requirements.txt

RUN python3 - <<'PY'
import io
import urllib.request
import zipfile

url = (
    "https://github.com/XTLS/Xray-core/releases/download/"
    "v25.2.21/Xray-linux-64.zip"
)
data = urllib.request.urlopen(url, timeout=180).read()
zipfile.ZipFile(io.BytesIO(data)).extract("xray", "/usr/local/bin")
PY
RUN chmod +x /usr/local/bin/xray

RUN pip install --no-cache-dir camoufox \
 && python3 -m camoufox fetch

CMD ["sh", "-c", "alembic upgrade head && python3 main.py"]
