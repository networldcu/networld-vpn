#!/usr/bin/env bash
# Consistent cold backup. Stops the stack briefly; traffic is interrupted.
set -Eeuo pipefail
umask 077
cd /opt/networld-vpn
exec 8>/run/lock/networld-vpn-maintenance.lock
flock -n 8 || { echo "Maintenance already running"; exit 1; }
docker() { command docker "$@" 8>&-; }
OUT=${1:-/root/networld-vpn-backup-$(date -u +%Y%m%dT%H%M%SZ).tar.gz}
[[ $OUT = /* && ! -e $OUT ]] || { echo 'Choose a new absolute path'; exit 1; }
source scripts/archive-helper.sh
nwv_archive_prepare
TMP=$(mktemp -d)
finish() { rc=$?; rm -rf -- "$TMP"; if ! bash scripts/start-stack.sh --no-build --pull never --wait --wait-timeout 120 8>&-; then echo 'Restart failed; inspect containers' >&2; rc=1; fi; exit "$rc"; }; trap finish EXIT
docker compose stop
cp .env VERSION "$TMP/"
volumes=(panel-data agent-data)
# Caddy-managed private keys and CA are confidential: this archive is root-only.
if [[ -n $(docker compose ps -a -q caddy) ]]; then
  for v in caddy-data caddy-config; do docker volume inspect "networld-vpn_$v" >/dev/null; volumes+=("$v"); done
fi
if grep -q '^COMPOSE_FILE=.*:compose\.pihole\.yml$' .env; then volumes+=(pihole-data); fi
for vol in "${volumes[@]}"; do
  nwv_archive -v "networld-vpn_${vol}:/source:ro" -v "$TMP:/out" --entrypoint /bin/tar "$NWV_ARCHIVE_IMAGE" --numeric-owner -czf "/out/$vol.tar.gz" -C /source .
done
if [[ -f $TMP/pihole-data.tar.gz ]]; then python3 scripts/validate-backup.py --pihole "$TMP/pihole-data.tar.gz"; fi
python3 scripts/validate-backup.py "$TMP/panel-data.tar.gz" "$TMP/agent-data.tar.gz"
for v in caddy-data caddy-config; do
  if [[ -f $TMP/$v.tar.gz ]]; then python3 scripts/validate-backup.py --storage "$TMP/$v.tar.gz"; fi
done
tar -czf "$OUT" -C "$TMP" .
chmod 600 "$OUT"
echo "$OUT"
