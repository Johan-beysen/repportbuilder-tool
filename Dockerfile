FROM python:3.12-slim

WORKDIR /workspace

# Systeemdeps voor WeasyPrint (PDF) + curl voor binaire downloads
RUN apt-get update && apt-get install -y --no-install-recommends \
        curl \
        libpango-1.0-0 \
        libpangocairo-1.0-0 \
        libharfbuzz0b \
        libfontconfig1 \
        fonts-liberation \
    && rm -rf /var/lib/apt/lists/*

# Quarto — versie updaten: https://github.com/quarto-dev/quarto-cli/releases
ARG QUARTO_VERSION=1.9.37
ARG TARGETARCH
RUN case "${TARGETARCH:-amd64}" in \
        amd64) QUARTO_ARCH="amd64" ;; \
        arm64) QUARTO_ARCH="arm64" ;; \
        *) echo "Unsupported arch: ${TARGETARCH}" >&2 && exit 1 ;; \
    esac \
    && curl -fsSL \
       "https://github.com/quarto-dev/quarto-cli/releases/download/v${QUARTO_VERSION}/quarto-${QUARTO_VERSION}-linux-${QUARTO_ARCH}.tar.gz" \
       | tar -xz -C /opt \
    && ln -s /opt/quarto-${QUARTO_VERSION}/bin/quarto /usr/local/bin/quarto

# monolith — versie updaten: https://github.com/Y2Z/monolith/releases
ARG MONOLITH_VERSION=2.10.1
RUN case "${TARGETARCH:-amd64}" in \
        amd64) MONO_ARCH="x86_64"  ;; \
        arm64) MONO_ARCH="aarch64" ;; \
    esac \
    && curl -fsSL \
       "https://github.com/Y2Z/monolith/releases/download/v${MONOLITH_VERSION}/monolith-gnu-linux-${MONO_ARCH}" \
       -o /usr/local/bin/monolith \
    && chmod +x /usr/local/bin/monolith

# Python packages
COPY requirements.lock .
RUN pip install --no-cache-dir -r requirements.lock

ENV WEIT_CONTAINER=1 TZ=Europe/Brussels HOME=/tmp PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1

EXPOSE 8000

CMD ["bash", "scripts/start.sh"]
