#!/bin/sh
# Validate the actual installed packages, without fetching repository indexes.
set -eu
test "$(cut -d. -f1,2 /etc/alpine-release)" = 3.24
command -v pihole-FTL >/dev/null
for spec in libxml2:2.13.9-r5 busybox:1.37.0-r32 busybox-binsh:1.37.0-r32 ssl_client:1.37.0-r32 libcrypto3:3.5.10-r0 libssl3:3.5.10-r0; do
    pkg=${spec%%:*}; minimum=${spec#*:}
    inventory=$(apk --no-network --repositories-file /dev/null list --installed "$pkg")
    installed=$(printf '%s\n' "$inventory" | awk -v p="$pkg" 'index($1,p "-")==1 && substr($1,length(p)+2,1) ~ /[0-9]/ {print substr($1,length(p)+2)}')
    case "$installed" in ''|*[!0-9A-Za-z._+-]*) echo "Cannot identify installed $pkg" >&2; exit 1;; esac
    case "$(apk --no-network version -t "$installed" "$minimum")" in
        '='|'>') printf '%s %s (minimum %s)\n' "$pkg" "$installed" "$minimum";;
        *) echo "$pkg $installed below required $minimum" >&2; exit 1;;
    esac
done
