# syntax=docker/dockerfile:1.7

# ---------------------------------------------------------------------------
# Runtime image: Python 3.12 + ONNX Runtime (CPU) + the Django application.
# ---------------------------------------------------------------------------
FROM python:3.12-slim-bookworm AS app

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PROJECT_ENVIRONMENT=/opt/venv \
    UV_HTTP_TIMEOUT=300 \
    PATH="/opt/venv/bin:$PATH" \
    HF_HOME=/data/hf-cache \
    ORT_DISABLE_TELEMETRY=1 \
    MEDIA_ROOT=/data/media

COPY --from=ghcr.io/astral-sh/uv:0.9.24 /uv /usr/local/bin/uv

RUN groupadd --system --gid 1000 app \
    && useradd --system --uid 1000 --gid app --home-dir /app --shell /usr/sbin/nologin app

WORKDIR /app

# Dependencies first, so code changes do not invalidate the (large) dependency layer.
COPY pyproject.toml uv.lock ./
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --frozen --no-dev --no-install-project

COPY . .
RUN DJANGO_DEBUG=0 DJANGO_SECRET_KEY=collectstatic-only python manage.py collectstatic --noinput \
    && mkdir -p /data/media /data/hf-cache \
    && chown -R app:app /data \
    && chmod +x scripts/entrypoint.sh

USER app
EXPOSE 8000
VOLUME ["/data/media", "/data/hf-cache"]
ENTRYPOINT ["/app/scripts/entrypoint.sh"]
CMD ["web"]

# ---------------------------------------------------------------------------
# Test image: runtime image + pytest/ruff (docker compose --profile test ...)
# ---------------------------------------------------------------------------
FROM app AS test
USER root
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --frozen --no-install-project
USER app
CMD ["test"]
