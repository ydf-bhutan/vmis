# syntax=docker/dockerfile:1
FROM ghcr.io/astral-sh/uv:0.11.28 AS uv
FROM python:3.12-slim-bookworm AS dependencies
COPY --from=uv /uv /usr/local/bin/uv
ENV UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never
WORKDIR /opt/vmis
COPY pyproject.toml uv.lock ./
RUN --mount=type=cache,target=/root/.cache/uv uv sync --locked --no-dev --no-install-project

FROM python:3.12-slim-bookworm
ENV PATH=/opt/vmis/.venv/bin:$PATH \
    PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PLAYWRIGHT_BROWSERS_PATH=/opt/ms-playwright
WORKDIR /opt/vmis
COPY --from=dependencies /opt/vmis/.venv ./.venv
RUN apt-get update \
    && apt-get install -y --no-install-recommends fonts-liberation tesseract-ocr tesseract-ocr-eng tesseract-ocr-osd \
    && python -m playwright install --with-deps chromium \
    && rm -rf /var/lib/apt/lists/* \
    && groupadd --system vmis \
    && useradd --system --gid vmis --create-home vmis \
    && chmod -R a+rX /opt/ms-playwright
COPY app ./app
COPY alembic.ini ./
COPY alembic ./alembic
USER vmis
EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--timeout-graceful-shutdown", "20"]
