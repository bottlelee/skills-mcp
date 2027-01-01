# Skills MCP server — container image (podman / OCI-docker compatible).
#
# Build with `podman build --format docker` (OCI silently drops HEALTHCHECK on
# podman 6.2.0). `make test` does exactly this and runs the suite inside it.
#
# syntax=podman/podman/v4   # only needed for BuildKit features; not required

ARG BASE_IMAGE=python:3.12-slim
FROM ${BASE_IMAGE}

# Lean, unbuffered Python; quiet pip.
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /app

# curl is used by the container HEALTHCHECK against /health.
RUN apt-get update \
    && apt-get install -y --no-install-recommends curl \
    && rm -rf /var/lib/apt/lists/*

# App sources (editable install so `python -m mcp_skills` resolves).
COPY pyproject.toml README.md ARCHITECTURE.md ./
COPY src/ ./src/
COPY templates/ ./templates/

# Test suite — shipped so `make test` runs the container-first gate
# (`pytest tests`) inside the image (Constitution Principle I / SC-008).
COPY tests/ ./tests/

# Optional offline vendor wheels (air-gapped builds). A `.gitkeep` sentinel
# keeps the directory present so COPY succeeds even when vendor is empty; the
# install step then falls back to PyPI. The image must build in both cases.
COPY vendor/ /opt/vendor/
RUN if ls /opt/vendor/*.whl >/dev/null 2>&1; then \
        pip install --no-index --find-links=/opt/vendor ".[test]"; \
    else \
        pip install -e ".[test]"; \
    fi

# Non-root user for the running server.
RUN groupadd --system app && useradd --system --gid app --home /app app

# Runtime data volume (default global scope). Mount a volume or set
# MCP_SKILLS_HOME to point elsewhere; give the app user ownership for local mode.
VOLUME ["/data"]
ENV MCP_SKILLS_HOME=/data \
    MCP_SKILLS_STORE=local \
    MCP_SKILLS_HTTP_PORT=9527
RUN mkdir -p /data && chown -R app:app /data

EXPOSE 9527

# Exec-form healthcheck against the unauthenticated /health endpoint.
HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD curl -fsS http://127.0.0.1:9527/health || exit 1

# Default: center HTTP mode (serves /sse + /mcp + /health).
ENTRYPOINT ["python", "-m", "mcp_skills", "http"]
