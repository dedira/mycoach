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
    MYCOACH_DATA_DIR=/data \
    MYCOACH_RULES_DIR=/app/knowledge/rules \
    MYCOACH_IDENTIFIERS=/private/identifiers.json \
    MYCOACH_HEART_RATE=/private/heart_rate.json \
    MYCOACH_CONSTRAINTS=/private/constraints.json \
    MYCOACH_RACES=/private/races.json \
    MYCOACH_TRAINING_REFERENCES=/private/training-references.json \
    MYCOACH_KNOWLEDGE_DIR=/app/knowledge
RUN useradd --create-home --uid 1000 coach && mkdir -p /data && chown coach /data
COPY --from=build /app/.venv /app/.venv
COPY knowledge /app/knowledge
USER coach
ENTRYPOINT ["mycoach-fetch"]
