FROM python:3.12.12-slim-bookworm@sha256:593bd06efe90efa80dc4eee3948be7c0fde4134606dd40d8dd8dbcade98e669c

ENV PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /app

COPY pyproject.toml ./
COPY src ./src
COPY config ./config
RUN pip install .

RUN useradd --system --no-create-home --uid 10001 bot \
    && mkdir -p /data \
    && chown bot:bot /data

COPY docker-entrypoint.sh /usr/local/bin/docker-entrypoint.sh
RUN chmod 0755 /usr/local/bin/docker-entrypoint.sh

# El volumen de Railway llega montado en /data con dueño root. El entrypoint
# arranca como root solo para dar permisos a /data y baja al usuario `bot`.
ENTRYPOINT ["docker-entrypoint.sh"]
CMD ["python", "-m", "family_culture_bot"]
