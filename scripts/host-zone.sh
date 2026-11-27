#!/usr/bin/env bash
# Print host's IANA zone; never source arbitrary files.
z=$(timedatectl show -p Timezone --value 2>/dev/null || true)
if [[ -z $z ]]; then z=$(readlink -f /etc/localtime 2>/dev/null || true); z=${z#*/zoneinfo/}; fi
if [[ ! $z =~ ^[A-Za-z0-9_+/-]+$ || $z == /* || ! -f /usr/share/zoneinfo/$z ]]; then z=UTC; fi
printf '%s\n' "$z"
