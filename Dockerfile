# AIMA dashboard and daily watchlist in one image.
# Secrets are never copied in: pass them at run time (docker compose reads .env).

FROM ghcr.io/astral-sh/uv:python3.12-bookworm-slim

WORKDIR /app
ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    PYTHONUNBUFFERED=1 \
    PYTHONIOENCODING=utf-8

# Dependencies first, so code changes don't reinstall them
COPY pyproject.toml uv.lock ./
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --locked --no-dev --no-install-project

COPY .streamlit ./.streamlit
COPY src ./src
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --locked --no-dev

# The database and the SEC filings index live in /app/data, which is mounted as a
# volume so they survive rebuilds. Watchlist logs go to /app/logs.
ENV PATH="/app/.venv/bin:$PATH" \
    AIMA_DB_PATH=/app/data/trading.db \
    AIMA_FILINGS_PATH=/app/data/filings_db

# Run as a regular user, not root. It owns only what the app writes to: the data
# and log folders, and /app itself for trade_report.md. (A recursive chown would
# copy the whole virtual environment into a new layer.)
RUN useradd --create-home aima \
    && mkdir -p /app/data /app/logs \
    && chown aima:aima /app /app/data /app/logs
USER aima

EXPOSE 8501
HEALTHCHECK --interval=30s --timeout=5s --start-period=60s \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8501/_stcore/health')"

CMD ["streamlit", "run", "src/first_ai_agents/app.py", \
     "--server.port=8501", "--server.address=0.0.0.0", "--server.headless=true"]
