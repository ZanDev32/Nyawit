FROM node:20-slim AS dashboard-build

WORKDIR /app/dashboard

RUN corepack enable && corepack prepare pnpm@9.15.9 --activate

COPY dashboard/package.json dashboard/pnpm-lock.yaml ./
RUN pnpm install --frozen-lockfile

COPY dashboard/ ./
RUN VITE_LATEST_APP_VERSION=self-hosted pnpm build

FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1

WORKDIR /app

COPY . /app
COPY --from=dashboard-build /app/dashboard/dist /app/dashboard/dist

RUN pip install --no-cache-dir -r /app/requirements.txt

CMD ["sh", "-c", "alembic upgrade head && python3 main.py"]
