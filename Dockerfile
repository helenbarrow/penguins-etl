FROM python:3.13-slim

LABEL org.opencontainers.image.title="penguins-etl" \
      org.opencontainers.image.description="ETL pipeline: average Palmer Penguins body mass by species and island" \
      org.opencontainers.image.source="https://github.com/helenbarrow/penguins-etl" \
      org.opencontainers.image.licenses="MIT"

# uv, in a fixed version, from the official uv image
COPY --from=ghcr.io/astral-sh/uv:0.12.18 /uv /bin/uv

# The pipeline runs as an ordinary user, not as root
RUN useradd --create-home app

WORKDIR /app

# Dependencies first: this layer stays cached until pyproject.toml or uv.lock changes.
# The dev group (pytest) is included so the tests can run inside the container.
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-install-project --no-cache

# Code, tests, and the sample data
COPY src/ ./src/
COPY tests/ ./tests/
COPY data/ ./data/

# The default output directory; mount a host directory here with -v to keep the results
RUN mkdir -p /app/output && chown app:app /app/output

ENV PATH=/app/.venv/bin:${PATH} \
    PYTHONPATH=/app/src \
    PYTHONDONTWRITEBYTECODE=1

USER app

# Default: run the pipeline on data/penguins.csv and write to /app/output.
# Run the tests instead with: docker run --rm penguins-etl:1.0.0 pytest
CMD ["python", "-m", "penguins_etl.pipeline"]
