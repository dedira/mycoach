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
    MYCOACH_DATA_DIR=/data
RUN useradd --create-home --uid 1000 coach && mkdir -p /data && chown coach /data
COPY --from=build /app/.venv /app/.venv
USER coach
ENTRYPOINT ["/app/.venv/bin/mycoach-fetch"]
