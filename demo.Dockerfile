# Read-only demo for Cloud Run: the AIMA image plus a snapshot of the database.
# It needs no API keys: running the agents, Sync, and Run checks are turned off.
#
# Build it from a folder that holds only a copy of trading.db, so nothing else is sent:
#   docker build -f demo.Dockerfile --build-arg BASE=<aima image> -t <demo image> <snapshot folder>

ARG BASE=aima:latest
FROM ${BASE}

COPY --chown=aima:aima trading.db /app/data/trading.db
ENV AIMA_READ_ONLY=1
