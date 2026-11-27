#!/usr/bin/env bash
# Restore only a trusted backup from the same version and installation.
set -Eeuo pipefail
umask 077
[[ $EUID == 0 ]] || exit 1
exec 8>/run/lock/networld-vpn-maintenance.lock
flock -n 8 || { echo "Maintenance already running"; exit 1; }
cd /opt/networld-vpn
BACKUP=$(realpath -- "${1:?backup required}")
[[ -f $BACKUP ]] || exit 1
read -rp 'This overwrites VPN data. Type RESTORE to continue: ' answer
[[ $answer == RESTORE ]] || exit 1
TMP=$(mktemp -d); trap 'rm -rf -- "$TMP"' EXIT
tar -xzf "$BACKUP" -C "$TMP"
[[ -f $TMP/.env && -f $TMP/panel-data.tar.gz && -f $TMP/agent-data.tar.gz ]] || exit 1
[[ ! -f $TMP/VERSION ]] || cmp -s VERSION "$TMP/VERSION" || { echo "Version mismatch"; exit 1; }
# Prevent restoring settings incompatible with the current deployment.
cmp -s .env "$TMP/.env" || { echo 'Configuration mismatch; restore matching deployment first'; exit 1; }
docker compose stop
for vol in panel-data agent-data; do
  docker run --rm --network none -v "networld-vpn_${vol}:/target" -v "$TMP:/in:ro" alpine:3.22 sh -ec 'find /target -mindepth 1 -maxdepth 1 -exec rm -rf -- {} \; ; tar -xzf "/in/$1.tar.gz" -C /target' sh "$vol"
done
docker compose up -d --wait
