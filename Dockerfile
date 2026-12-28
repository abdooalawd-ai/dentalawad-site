# Public website (Nginx) + clinic admin backend (Flask/Gunicorn) for Coolify / any Docker host
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    DATA_DIR=/app/data

RUN apt-get update \
    && apt-get install -y --no-install-recommends nginx supervisor ca-certificates wget \
    && rm -rf /var/lib/apt/lists/* \
    && rm -f /etc/nginx/sites-enabled/default

WORKDIR /app

COPY backend/requirements.txt backend/requirements.txt
RUN pip install --no-cache-dir -r backend/requirements.txt

COPY backend backend
COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY backend/supervisord.conf /etc/supervisor/conf.d/clinic.conf

# Only public static files are copied into the Nginx web root (never the backend/source/data).
COPY index.html /usr/share/nginx/html/index.html
COPY en /usr/share/nginx/html/en
COPY cv /usr/share/nginx/html/cv
COPY assets /usr/share/nginx/html/assets
COPY css /usr/share/nginx/html/css
COPY js /usr/share/nginx/html/js
COPY robots.txt sitemap.xml site.webmanifest /usr/share/nginx/html/

RUN mkdir -p /app/data /var/log/nginx /var/lib/nginx /var/run \
    && chown -R www-data:www-data /app/data

EXPOSE 80

HEALTHCHECK --interval=30s --timeout=4s --start-period=20s --retries=3 \
  CMD wget -q -O /dev/null http://127.0.0.1/healthz || exit 1

# Ensure the persistent /app/data volume (which may be mounted by the host/PaaS) is writable by Gunicorn.
CMD ["sh", "-c", "mkdir -p /app/data && chown -R www-data:www-data /app/data && exec supervisord -n -c /etc/supervisor/supervisord.conf"]
