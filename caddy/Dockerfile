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
COPY --from=builder /tmp/caddy /usr/bin/caddy
COPY --from=builder /tmp/caddy-buildinfo.txt /usr/share/caddy-buildinfo.txt
LABEL org.opencontainers.image.source="https://github.com/caddyserver/caddy" org.opencontainers.image.revision="31f9f0cb99491fdd1a27f82793b78d216c5b2a76"
