FROM ghcr.io/pi-hole/pihole@sha256:66c798d79a95c2691f280329c3611dba1746117c61c9f331907ca35a06a52778
# Keep upstream entrypoint, configuration and Alpine branch. Require all known fixes.
COPY verify-packages.sh /usr/local/bin/nwv-check-pihole-packages
RUN set -eux; \
    test "$(cut -d. -f1,2 /etc/alpine-release)" = 3.24; \
    awk '!/^[[:space:]]*(#|$)/ && $0 !~ /\/v3\.24\// {bad=1} END {exit bad}' /etc/apk/repositories; \
    apk add --no-cache \
      'libxml2>=2.13.9-r5' \
      'busybox>=1.37.0-r32' 'busybox-binsh>=1.37.0-r32' 'ssl_client>=1.37.0-r32' \
      'libcrypto3>=3.5.10-r0' 'libssl3>=3.5.10-r0'; \
    sh /usr/local/bin/nwv-check-pihole-packages
