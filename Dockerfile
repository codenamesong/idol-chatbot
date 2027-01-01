FROM ghcr.io/astral-sh/uv:0.13.14-python3.12-bookworm-slim

WORKDIR /app
LABEL org.opencontainers.image.source="https://github.com/codenamesong/idol-chatbot"
ENV UV_PROJECT_ENVIRONMENT=/opt/venv UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy PYTHONPATH=/app DATABASE_PATH=/data/idol.db PHOTO_DIRECTORY=/photos

COPY pyproject.toml uv.lock .python-version README.md ./
RUN uv sync --locked --no-dev --no-install-project

COPY app ./app
COPY data ./data
RUN useradd --create-home --uid 10001 appuser && mkdir -p /data /photos && chown -R appuser:appuser /app /data /photos /opt/venv

USER 10001:10001
EXPOSE 8000
CMD ["/opt/venv/bin/uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
