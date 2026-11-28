#!/usr/bin/env bash
# Consistent cold backup. Stops the stack briefly; traffic is interrupted.
set -Eeuo pipefail
umask 077
cd /opt/networld-vpn
exec 8>/run/lock/networld-vpn-maintenance.lock
flock -n 8 || { echo "Maintenance already running"; exit 1; }
OUT=${1:-/root/networld-vpn-backup-$(date -u +%Y%m%dT%H%M%SZ).tar.gz}
[[ $OUT = /* && ! -e $OUT ]] || { echo 'Choose a new absolute path'; exit 1; }
docker pull alpine:3.22
TMP=$(mktemp -d)
finish() { rc=$?; rm -rf -- "$TMP"; if ! docker compose up -d --wait; then echo 'Restart failed; inspect containers' >&2; rc=1; fi; exit "$rc"; }; trap finish EXIT
docker compose stop
cp .env VERSION "$TMP/"
volumes=(panel-data agent-data)
if grep -q '^COMPOSE_FILE=.*:compose\.pihole\.yml$' .env; then volumes+=(pihole-data); fi
for vol in "${volumes[@]}"; do
  docker run --rm --network none -v "networld-vpn_${vol}:/source:ro" -v "$TMP:/out" alpine:3.22 tar -czf "/out/$vol.tar.gz" -C /source .
done
if [[ -f $TMP/pihole-data.tar.gz ]]; then python3 scripts/validate-backup.py --pihole "$TMP/pihole-data.tar.gz"; fi
tar -czf "$OUT" -C "$TMP" .
chmod 600 "$OUT"
echo "$OUT"
