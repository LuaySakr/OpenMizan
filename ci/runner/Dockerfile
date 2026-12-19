FROM ubuntu:24.04

ENV DEBIAN_FRONTEND=noninteractive \
    RUNNER_VERSION=2.339.1 \
    RUNNER_TOOL_CACHE=/opt/hostedtoolcache \
    PLAYWRIGHT_BROWSERS_PATH=/ms-playwright \
    RUNNER_ALLOW_RUNASROOT=0

# Core utilities, build tooling, Python 3.12 runtime, and Node.js 22.
RUN apt-get update && apt-get install -y --no-install-recommends \
    bash \
    ca-certificates \
    curl \
    git \
    jq \
    gnupg \
    unzip \
    tar \
    xz-utils \
    make \
    pkg-config \
    build-essential \
    libssl-dev \
    zlib1g-dev \
    libbz2-dev \
    libreadline-dev \
    libsqlite3-dev \
    libffi-dev \
    liblzma-dev \
    libicu74 \
    libkrb5-3 \
    python3 \
    python3-venv \
    python3-pip \
    python3-dev \
    python-is-python3 \
 && curl -fsSL https://deb.nodesource.com/setup_22.x | bash - \
 && apt-get install -y --no-install-recommends nodejs \
 && npx --yes playwright@1.66.1 install --with-deps chromium \
 && rm -rf /var/lib/apt/lists/* /root/.npm

# Create unprivileged runner user and directories.
RUN useradd -m -s /bin/bash runner \
 && mkdir -p /home/runner/actions-runner /home/runner/_work /opt/hostedtoolcache

# Download and extract GitHub Actions Runner matching container architecture.
RUN set -eux; \
    ARCH="$(dpkg --print-architecture)"; \
    case "${ARCH}" in \
      arm64) RUNNER_ARCH="arm64" ;; \
      amd64) RUNNER_ARCH="x64" ;; \
      *) echo "Unsupported architecture: ${ARCH}" >&2; exit 1 ;; \
    esac; \
    cd /home/runner/actions-runner; \
    curl -fsSL -o actions-runner.tar.gz \
      "https://github.com/actions/runner/releases/download/v${RUNNER_VERSION}/actions-runner-linux-${RUNNER_ARCH}-${RUNNER_VERSION}.tar.gz"; \
    tar -xzf actions-runner.tar.gz; \
    rm -f actions-runner.tar.gz; \
    ./config.sh --version; \
    chown -R runner:runner /home/runner /opt/hostedtoolcache /ms-playwright

COPY docker-entrypoint.sh /usr/local/bin/docker-entrypoint.sh
RUN chmod 0755 /usr/local/bin/docker-entrypoint.sh

USER runner
WORKDIR /home/runner/actions-runner
ENTRYPOINT ["/usr/local/bin/docker-entrypoint.sh"]
