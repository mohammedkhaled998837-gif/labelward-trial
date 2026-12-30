# Labelward in a container: pinned runtime libraries, non-root, healthcheck.
FROM python:3.12-slim

WORKDIR /app
COPY pyproject.toml LICENSE README.md ./
COPY labelward ./labelward
RUN pip install --no-cache-dir . \
    && useradd --system --home /data labelward \
    && mkdir -p /data && chown labelward /data

USER labelward
ENV LABELWARD_HOST=0.0.0.0 \
    LABELWARD_PORT=8763 \
    LABELWARD_DB=/data/labelward.sqlite3
EXPOSE 8763
VOLUME ["/data"]
HEALTHCHECK --interval=30s --timeout=5s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8763/health', timeout=4)"
CMD ["python", "-m", "labelward"]
