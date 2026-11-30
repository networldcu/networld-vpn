#!/usr/bin/env bash
set -Eeuo pipefail
[[ $EUID == 0 ]] || exit 1
cd /opt/networld-vpn
exec 8>/run/lock/networld-vpn-maintenance.lock
flock -n 8 || { echo 'Maintenance already running'; exit 1; }
docker() { command docker "$@" 8>&-; }
z=$(bash scripts/host-zone.sh)
sed -i '/^NWV_HOST_ZONE=/d' .env
printf 'NWV_HOST_ZONE=%s\n' "$z" >> .env
chmod 600 .env
docker compose up -d --no-deps --force-recreate --wait panel
printf 'Host zone: %s\n' "$z"
