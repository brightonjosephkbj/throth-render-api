FROM python:3.11-slim

WORKDIR /app

RUN apt-get update \
    && apt-get install -y --no-install-recommends \
       chromium \
       curl \
       ca-certificates \
       tar \
    && ln -sf /usr/bin/chromium /usr/bin/chromium-browser \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app.py .
COPY throth_api.py .

ARG THROTH_BUILD=20261126-chromium-search

RUN echo "Downloading Throth release: $THROTH_BUILD" \
    && mkdir -p /app/bin /root/throth/chrome-profile \
    && curl -fL \
       "https://github.com/brightonjosephkbj/throth/releases/download/v1.0/throth-v1.0-linux-x86_64.tar.gz" \
       -o /tmp/throth.tar.gz \
    && tar -xzf /tmp/throth.tar.gz -C /app/bin \
    && chmod 755 /app/bin/throth \
    && rm /tmp/throth.tar.gz

ENV HOME=/root

EXPOSE 10000

CMD ["sh", "-c", "exec gunicorn --bind 0.0.0.0:${PORT:-10000} --workers 1 --threads 4 --timeout 240 app:app"]
