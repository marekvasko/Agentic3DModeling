# Model registry image. Build context = repository root (see compose.yaml).
FROM python:3.12-slim

# The registry builds models from git snapshots itself (docs/registry.md):
#   git                 fetches the commits CI announces
#   uv                  creates the Python environment each snapshot's uv.lock pins
#   libgl1 ... libxi6   shared libraries OCCT (build123d) needs to load
RUN apt-get update \
    && apt-get install -y --no-install-recommends git libgl1 libglu1-mesa libxrender1 libxi6 \
    && rm -rf /var/lib/apt/lists/*
COPY --from=ghcr.io/astral-sh/uv:0.12.7 /uv /usr/local/bin/uv

# three-cad-viewer (MIT): the web viewer bundle, vendored at build time so the
# registry pages need no CDN at runtime (only the /api/docs Swagger page loads one).
ARG THREE_CAD_VIEWER=5.2.1
ADD https://cdn.jsdelivr.net/npm/three-cad-viewer@${THREE_CAD_VIEWER}/dist/three-cad-viewer.esm.min.js \
    https://cdn.jsdelivr.net/npm/three-cad-viewer@${THREE_CAD_VIEWER}/dist/three-cad-viewer.css \
    /app/registry_server/static/vendor/

WORKDIR /app
COPY registry_server/requirements.txt registry_server/requirements.txt
RUN pip install --no-cache-dir -r registry_server/requirements.txt
COPY registry_server/ registry_server/
RUN useradd --system --uid 10001 registry && mkdir /data && chown registry /data \
    && chmod -R a+rX /app
USER registry
ENV REGISTRY_DATA=/data
VOLUME /data
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=3s CMD python -c "import urllib.request as u; u.urlopen('http://127.0.0.1:8000/healthz')"
CMD ["uvicorn", "registry_server.app:create_app", "--factory", "--host", "0.0.0.0", "--port", "8000", "--proxy-headers", "--forwarded-allow-ips", "*"]
