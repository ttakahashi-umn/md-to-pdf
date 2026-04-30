# syntax=docker/dockerfile:1
FROM python:3.13-slim-bookworm

COPY --from=ghcr.io/astral-sh/uv:latest /uv /usr/local/bin/uv

ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=never \
    PYTHONUNBUFFERED=1

WORKDIR /app

COPY pyproject.toml uv.lock ./
COPY main.py ./
COPY md_to_pdf ./md_to_pdf

RUN uv sync --frozen --no-dev
RUN uv run playwright install chromium --with-deps

EXPOSE 5000

CMD ["uv", "run", "python", "main.py"]
