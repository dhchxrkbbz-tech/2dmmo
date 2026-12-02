FROM python:3.12-slim
ENV PYTHONUNBUFFERED=1 HAELION_DB_PATH=/data/haelion.db HAELION_DATA_DIR=/app/shared/data
WORKDIR /app
COPY server/pyproject.toml ./
COPY server/src ./src
COPY shared ./shared
RUN pip install --no-cache-dir . \
    && useradd --system --uid 10001 haelion \
    && mkdir /data && chown haelion /data
USER haelion
VOLUME /data
EXPOSE 7777
CMD ["python", "-m", "haelion_server"]
