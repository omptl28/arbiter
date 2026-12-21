# Arbiter dashboard in a container. Read-only: it serves the result store and never calls a model.
#   docker compose up            then open http://127.0.0.1:8000
# The image holds the code only. Data, results and reports are mounted from this folder, and no API
# keys go into the image (the dashboard needs none).
FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1
WORKDIR /app
COPY pyproject.toml README.md ./
COPY arbiter ./arbiter
RUN pip install ".[web]" && useradd --create-home arbiter
COPY configs ./configs
USER arbiter

EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=60s CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/healthz')"
# 0.0.0.0 inside the container; docker-compose.yml publishes it on the host's 127.0.0.1 only.
CMD ["arbiter", "dashboard", "--host", "0.0.0.0", "--port", "8000"]
