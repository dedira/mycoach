FROM node:26.13.1-slim AS web

RUN npm install --global --ignore-scripts pnpm@12.23.0
WORKDIR /web
COPY web/package.json web/pnpm-lock.yaml web/pnpm-workspace.yaml ./
RUN pnpm install --frozen-lockfile
COPY web ./
RUN pnpm run build

FROM python:3.14.10-slim AS build

ENV PDM_CHECK_UPDATE=false
RUN pip install --no-cache-dir pdm==2.29.7
WORKDIR /app
COPY pyproject.toml pdm.lock README.md ./
COPY src ./src
RUN pdm install --prod --frozen-lockfile --no-editable

FROM python:3.14.10-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PATH=/app/.venv/bin:$PATH \
    MYCOACH_API_HOST=0.0.0.0 \
    MYCOACH_DATA_DIR=/data \
    MYCOACH_RULES_DIR=/app/knowledge/rules \
    MYCOACH_IDENTIFIERS=/private/identifiers.json \
    MYCOACH_HEART_RATE=/private/heart_rate.json \
    MYCOACH_CONSTRAINTS=/private/constraints.json \
    MYCOACH_RACES=/private/races.json \
    MYCOACH_TRAINING_REFERENCES=/private/training-references.json \
    MYCOACH_KNOWLEDGE_DIR=/app/knowledge \
    MYCOACH_WEB_DIR=/app/web
RUN useradd --create-home --uid 1000 coach && mkdir -p /data && chown coach /data
COPY --from=build /app/.venv /app/.venv
COPY knowledge /app/knowledge
COPY --from=web /web/dist /app/web
USER coach
ENTRYPOINT ["mycoach-api"]
