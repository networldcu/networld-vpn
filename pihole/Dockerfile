FROM ghcr.io/pi-hole/pihole@sha256:66c798d79a95c2691f280329c3611dba1746117c61c9f331907ca35a06a52778
# Keep upstream entrypoint, configuration and Alpine branch; require the security fix.
RUN set -eux; \
    test "$(cut -d. -f1,2 /etc/alpine-release)" = 3.24; \
    awk '!/^[[:space:]]*(#|$)/ && $0 !~ /\/v3\.24\// {bad=1} END {exit bad}' /etc/apk/repositories; \
    apk add --no-cache 'libxml2>=2.13.9-r5'; \
    installed=$(apk info -v libxml2 | sed -n 's/^libxml2-//p'); \
    test -n "$installed"; \
    case "$(apk version -t "$installed" 2.13.9-r5)" in "="|">") ;; *) exit 1;; esac
