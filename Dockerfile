# syntax=docker/dockerfile:1
# StreamVault NAS: headless Linux image for fnOS / Docker Compose.
FROM python:3.13-slim-bookworm

ARG STREAMVAULT_VERSION=1.1.5
LABEL org.opencontainers.image.title="StreamVault NAS" \
      org.opencontainers.image.description="Self-hosted live recording, processing and OpenList archive workbench" \
      org.opencontainers.image.version="${STREAMVAULT_VERSION}" \
      org.opencontainers.image.licenses="MIT"

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PYTHONUTF8=1 \
    STREAMVAULT_HOME=/data \
    STREAMVAULT_RECORDINGS_DIR=/recordings \
    STREAMVAULT_HOST=0.0.0.0 \
    STREAMVAULT_PORT=8765 \
    STREAMVAULT_AUTH=required \
    STREAMVAULT_COOKIE_SECURE=0 \
    TZ=Asia/Shanghai

# Debian packages: media engine, CJK font for FFmpeg/ASS, JavaScript runtime for
# streamget extractors, timezone data, and a small privilege-dropping entrypoint.
RUN apt-get update \
 && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends \
      ca-certificates ffmpeg fontconfig fonts-noto-cjk gosu nodejs tini tzdata \
 && rm -rf /var/lib/apt/lists/*

RUN groupadd --gid 1000 streamvault \
 && useradd --uid 1000 --gid 1000 --home-dir /data --no-create-home \
      --shell /usr/sbin/nologin streamvault \
 && mkdir -p /app /data /recordings \
 && chown 1000:1000 /data /recordings

WORKDIR /app
COPY requirements-nas.txt run.py LICENSE THIRD_PARTY_NOTICES.md ./
COPY streamvault ./streamvault
COPY web ./web

RUN python -m pip install --no-cache-dir -r requirements-nas.txt \
 && python -c "import streamvault.app, streamget, yt_dlp, cryptography; print('NAS runtime imports OK')" \
 && chmod -R a+rX /app

COPY deploy/nas/entrypoint.sh /usr/local/bin/streamvault-entrypoint
RUN chmod 0755 /usr/local/bin/streamvault-entrypoint

EXPOSE 8765
VOLUME ["/data", "/recordings"]
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
  CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8765/api/health', timeout=3).read()"]

ENTRYPOINT ["/usr/bin/tini", "--", "/usr/local/bin/streamvault-entrypoint"]
CMD ["python", "-u", "run.py", "--headless", "--host", "0.0.0.0", "--port", "8765"]
