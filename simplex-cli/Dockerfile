FROM ubuntu:24.04

ARG SIMPLEX_VERSION=v6.3.3
ARG TARGETARCH

RUN apt-get update && apt-get install -y --no-install-recommends \
    curl \
    ca-certificates \
    iproute2 \
    && rm -rf /var/lib/apt/lists/*

# Create non-root user
RUN useradd -m -s /bin/bash simplex

# Download SimpleX Chat CLI binary
RUN ARCH=$(case "${TARGETARCH}" in \
      "amd64") echo "x86_64" ;; \
      "arm64") echo "aarch64" ;; \
      *) echo "x86_64" ;; \
    esac) && \
    curl -fsSL "https://github.com/simplex-chat/simplex-chat/releases/download/${SIMPLEX_VERSION}/simplex-chat-ubuntu-24.04-${ARCH}" \
      -o /usr/local/bin/simplex-chat && \
    chmod +x /usr/local/bin/simplex-chat

# Create directories
RUN mkdir -p /home/simplex/.simplex /home/simplex/files && \
    chown -R simplex:simplex /home/simplex

COPY entrypoint.sh /entrypoint.sh
RUN chmod +x /entrypoint.sh

USER simplex
WORKDIR /home/simplex

ENTRYPOINT ["/entrypoint.sh"]
