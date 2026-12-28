# Two small computers from one file. "web" has the browser and knows nothing; "brain" has Claude and the jobs and never opens a page.
# What is downloaded comes first and the program last, so that a new version of ClaudeDive downloads nothing again.
FROM python:3.14-slim-trixie AS base
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 CLAUDEDIVE_SCRIPTS=/app/scripts PYTHONPATH=/app/scripts
RUN useradd --create-home --uid 10001 dive
WORKDIR /app

FROM base AS web
RUN apt-get update && apt-get install -y --no-install-recommends chromium fonts-noto-core fonts-noto-color-emoji tini && rm -rf /var/lib/apt/lists/*
COPY app/scripts/chrome.py app/scripts/rules.py /app/scripts/
COPY server/browser.py /app/
# Docker takes away what Chromium builds its own cage with. The cage is this container: no sign-in, no token, no files, a read-only disk.
ENV CLAUDEDIVE_NO_SANDBOX=1
USER dive
ENTRYPOINT ["tini", "--", "python", "/app/browser.py"]

FROM base AS brain
RUN apt-get update && apt-get install -y --no-install-recommends ffmpeg nodejs npm ripgrep ca-certificates tini tzdata \
 && npm install -g --no-audit --no-fund @anthropic-ai/claude-code@2.1.358 && npm cache clean --force && rm -rf /var/lib/apt/lists/*
RUN printf '#!/bin/sh\nexec python /app/server.py key\n' > /usr/local/bin/key && chmod +x /usr/local/bin/key && mkdir -p /data/home /data/claude && chown -R dive:dive /data
COPY app/scripts/chrome.py app/scripts/rules.py app/scripts/surf.py app/scripts/due.py /app/scripts/
COPY server/server.py /app/
ENV CLAUDE_CONFIG_DIR=/data/claude DISABLE_AUTOUPDATER=1 HOME=/data/home
USER dive
VOLUME /data
HEALTHCHECK --interval=60s --timeout=5s CMD python -c "import socket;socket.create_connection(('127.0.0.1',8787),3)"
ENTRYPOINT ["tini", "--"]
CMD ["python", "/app/server.py"]
