# Upstream Caddy security fix #8368; unreleased source, pinned to a full commit.
FROM --platform=$BUILDPLATFORM caddy:2.11.9-builder-alpine AS builder
ARG TARGETOS
ARG TARGETARCH
ENV GOTOOLCHAIN=go1.27.4
RUN CGO_ENABLED=0 GOOS=$TARGETOS GOARCH=$TARGETARCH xcaddy build 31f9f0cb99491fdd1a27f82793b78d216c5b2a76 --output /tmp/caddy \
 && go version -m /tmp/caddy > /tmp/caddy-buildinfo.txt \
 && grep -E 'golang.org/x/net[[:space:]]+v0\.62\.0([[:space:]]|$)' /tmp/caddy-buildinfo.txt \
 && ! grep -F 'github.com/go-jose/go-jose/v3' /tmp/caddy-buildinfo.txt
FROM caddy:2.11.9-alpine
# Runtime packages reported by the R3 Trivy scan (Alpine 3.24).
COPY verify-packages.sh /usr/local/bin/nwv-check-caddy-packages
RUN set -eux; \
    test "$(cut -d. -f1,2 /etc/alpine-release)" = 3.24; \
    awk '!/^[[:space:]]*(#|$)/ && $0 !~ /\/v3\.24\// {bad=1} END {exit bad}' /etc/apk/repositories; \
    apk add --no-cache \
      'busybox>=1.37.0-r32' 'busybox-binsh>=1.37.0-r32' 'ssl_client>=1.37.0-r32' \
      'libcrypto3>=3.5.10-r0' 'libssl3>=3.5.10-r0'; \
    sh /usr/local/bin/nwv-check-caddy-packages
COPY --from=builder /tmp/caddy /usr/bin/caddy
COPY --from=builder /tmp/caddy-buildinfo.txt /usr/share/caddy-buildinfo.txt
LABEL org.opencontainers.image.source="https://github.com/caddyserver/caddy" org.opencontainers.image.revision="31f9f0cb99491fdd1a27f82793b78d216c5b2a76"
