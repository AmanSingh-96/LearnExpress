# LearnExpress in one container: the pages, the API and the models that run on this machine.
FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PORT=3000 \
    DATA_DIR=/app/data

WORKDIR /app

# Dependencies first, so code changes don't reinstall them.
COPY requirements.txt requirements-edge.txt ./
RUN pip install -r requirements-edge.txt

# The voice check (40 MB) is always included. Speech to text without the internet is optional
# (1 GB to download, about 1.2 GB of memory for each language in use):
#   OFFLINE=1 docker compose up --build
# If only the voice check cannot be downloaded, the app is built without it.
ARG OFFLINE=""
COPY tools/get_models.py tools/
RUN python tools/get_models.py ${OFFLINE:+--speech} || [ -z "$OFFLINE" ]

COPY . .

# Run as a normal user; the data folder is the only place the app writes to.
RUN useradd --create-home --uid 10001 learnexpress \
    && mkdir -p /app/data \
    && chown -R learnexpress:learnexpress /app/data
USER learnexpress

EXPOSE 3000

HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD python -c "import os, urllib.request; urllib.request.urlopen('http://127.0.0.1:%s/api/health' % os.environ.get('PORT', '3000'), timeout=4)"

# One worker, because first voiceprints live in memory only; its threads handle many students at once.
CMD exec gunicorn --bind 0.0.0.0:${PORT:-3000} --workers 1 --threads 8 --timeout 180 \
    --no-control-socket --access-logfile - app:app
