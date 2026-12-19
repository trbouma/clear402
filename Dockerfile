# syntax=docker/dockerfile:1
FROM python:3.12-slim-bookworm AS builder
RUN apt-get update && apt-get install -y --no-install-recommends \
    git build-essential autoconf automake libtool pkg-config libffi-dev ca-certificates \
    && rm -rf /var/lib/apt/lists/*
WORKDIR /build
RUN python -m pip install --no-cache-dir poetry==1.8.2 && python -m venv /opt/venv
ENV VIRTUAL_ENV=/opt/venv PATH="/opt/venv/bin:$PATH" POETRY_NO_INTERACTION=1
COPY pyproject.toml poetry.lock ./
RUN poetry check --lock && poetry install --only main --no-root --no-ansi
COPY clear402 ./clear402
RUN poetry build --format wheel && python -m pip install --no-deps dist/*.whl && python -m pip check

FROM python:3.12-slim-bookworm
ENV PATH="/opt/venv/bin:$PATH" PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 \
    CLEAR402_HOST=0.0.0.0 CLEAR402_DB=/app/data/receipts.sqlite3 HOME=/app/data
RUN apt-get update && apt-get install -y --no-install-recommends ca-certificates \
    && rm -rf /var/lib/apt/lists/* \
    && groupadd -g 10001 clear402 && useradd -u 10001 -g clear402 -s /usr/sbin/nologin clear402 \
    && install -d -m 0700 -o clear402 -g clear402 /app/data
COPY --from=builder /opt/venv /opt/venv
WORKDIR /app
USER clear402
EXPOSE 3341
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
    CMD ["python","-c","import urllib.request; urllib.request.urlopen('http://127.0.0.1:3341/health', timeout=3).read()"]
CMD ["clear402"]
