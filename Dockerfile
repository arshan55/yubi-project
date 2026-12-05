FROM python:3.11.9-slim-bookworm
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
COPY pyproject.toml README.md ./
COPY src ./src
COPY configs ./configs
COPY scripts ./scripts
RUN useradd --create-home --uid 10001 appuser \
    && mkdir -p /app/benchmarks \
    && chown appuser:appuser /app/benchmarks
USER appuser
CMD ["python", "scripts/run.py", "run"]
