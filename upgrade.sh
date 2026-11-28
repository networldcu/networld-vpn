#!/usr/bin/env bash
# Cumulative upgrade from explicitly supported schemas; preserve named volumes and .env.
set -Eeuo pipefail
umask 077
[[ $EUID == 0 ]] || exit 1
exec 8>/run/lock/networld-vpn-maintenance.lock
flock -n 8 || { echo "Maintenance already running"; exit 1; }
SRC=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
DEST=/opt/networld-vpn
[[ $EUID == 0 && $SRC != "$DEST" && -f $DEST/.env && -f $SRC/VERSION ]] || { echo 'Run as root from extracted kit, with existing installation'; exit 1; }
OLD=$(cat "$DEST/VERSION"); NEW=$(cat "$SRC/VERSION")
revision=0
if [[ ${1:-} == --revision ]]; then
  [[ $# == 1 && $OLD == "$NEW" ]] || exit 1
  oldrev=initial; [[ ! -f $DEST/REVISION ]] || oldrev=$(cat "$DEST/REVISION")
  newrev=$(cat "$SRC/REVISION")
  python3 "$SRC/scripts/upgrade-path.py" "$SRC/upgrade-compatibility.json" "$OLD" "$NEW" "$newrev" "$oldrev"
  revision=1
else
  [[ $# == 0 ]] || exit 1
  python3 "$SRC/scripts/upgrade-path.py" "$SRC/upgrade-compatibility.json" "$OLD" "$NEW"
fi
printf 'Upgrade path: %s -> %s (additive SQLite migrations)\n' "$OLD" "$NEW"
[[ ! -e $SRC/.env ]] || { echo 'Kit must not contain .env'; exit 1; }
cd "$DEST"
volumes=(panel-data agent-data)
addon=0
if grep -q '^COMPOSE_FILE=.*:compose\.pihole\.yml$' .env; then
  addon=1; volumes+=(pihole-data)
  [[ $(docker compose ps --status running -q pihole | wc -l) == 1 ]] || { echo 'Pi-hole must be running'; exit 1; }
  # Retain exact installed image and settings; add-on updates are separate.
  ref=$(sed -n 's/^NWV_PIHOLE_IMAGE=//p' .env)
  [[ $ref =~ ^ghcr\.io/networldcu/networld-vpn-pihole@sha256:[0-9a-f]{64}$ ]] || exit 1
  docker image inspect "$ref" >/dev/null
fi
[[ $(docker compose ps --status running -q agent | wc -l) == 1 && $(docker compose ps --status running -q panel | wc -l) == 1 ]] || { echo 'Agent and panel must be running'; exit 1; }
read -rp 'Maintenance window: brief VPN outage. Type UPGRADE: ' answer
[[ $answer == UPGRADE ]] || exit 1
STAMP=$(date -u +%Y%m%dT%H%M%SZ)
BACKUP=/root/networld-vpn-upgrade-$STAMP
STAGE=/opt/.networld-vpn-stage-$STAMP
install -d -m 0700 "$BACKUP" "$STAGE"
# Save old code and the exact running images before building the new ones.
cp -a "$DEST" "$BACKUP/code"
for svc in agent panel; do
  id=$(docker inspect --format '{{.Image}}' "$(docker compose ps -q "$svc")")
  docker image tag "$id" "networld-vpn-$svc:rollback-$STAMP"
done
# Keep the old proxy image and its CA/config volumes intact for recovery.
if [[ -n $(docker compose ps -q caddy 2>/dev/null) ]]; then
  id=$(docker inspect --format '{{.Image}}' "$(docker compose ps -q caddy)")
  docker image tag "$id" "networld-vpn-caddy:rollback-$STAMP"
fi
printf '%s\n' "$STAMP" > "$BACKUP/stamp"
cp "$SRC/upgrade-compatibility.json" "$BACKUP/upgrade-compatibility.json"
printf '%s\n' "$OLD" > "$BACKUP/source-version"
printf '%s\n' "$NEW" > "$BACKUP/target-version"
if ((revision)); then printf '%s\n' "$newrev" > "$BACKUP/target-revision"; printf '%s\n' "$oldrev" > "$BACKUP/source-revision"; fi
docker pull alpine:3.22
cp -a "$SRC"/. "$STAGE"/
cp -p .env "$STAGE/.env"
if [[ -f upgrade-history.tsv ]]; then cp -p upgrade-history.tsv "$STAGE/"; fi
for dir in tls-private tls-trust; do if [[ -d $DEST/$dir ]]; then cp -a "$DEST/$dir" "$STAGE/"; fi; done
sed -i '/^NWV_HOST_ZONE=/d' "$STAGE/.env"
printf 'NWV_HOST_ZONE=%s\n' "$(bash "$STAGE/scripts/host-zone.sh")" >> "$STAGE/.env"
install -d -m 0750 -o root -g 10001 /var/lib/networld-vpn/exports
(cd "$STAGE"; docker compose config --quiet; bash scripts/prepare-images.sh)
# If an error follows, the snapshot and image tags remain. No automatic deletion.
snapshot_error() {
  trap - ERR
  echo "Snapshot failed; restarting original stack. Backup: $BACKUP" >&2
  (cd "$DEST"; docker compose up -d --no-build --wait) || echo 'Original stack restart failed; inspect console' >&2
  exit 1
}
trap snapshot_error ERR
# Freeze admin mutations, sample only public IDs and transfer counters from old agent.
docker compose stop panel
docker compose stop
for vol in "${volumes[@]}"; do
  docker run --rm --network none -v "networld-vpn_${vol}:/source:ro" -v "$BACKUP:/out" alpine:3.22 tar -czf "/out/$vol.tar.gz" -C /source .
  tar -tzf "$BACKUP/$vol.tar.gz" >/dev/null
done
# Preserve Caddy volumes, socket volume and all previous environment settings.
python3 "$SRC/scripts/validate-backup.py" "$BACKUP/panel-data.tar.gz" "$BACKUP/agent-data.tar.gz"
if ((addon)); then python3 "$SRC/scripts/validate-backup.py" --pihole "$BACKUP/pihole-data.tar.gz"; fi
touch "$BACKUP/complete"
trap 'echo "Upgrade interrupted. Backup: $BACKUP. See docs/ACTUALIZACION.md. Do not rerun blindly." >&2' ERR
# Use same Compose project name, not a new stack. Keep previous code in backup.
mv "$DEST" "$BACKUP/previous"
mv "$STAGE" "$DEST"
cd "$DEST"
rm -f /var/lib/networld-vpn/exports/pihole-ca.crt
docker compose up -d --no-build --wait --wait-timeout 120
bash scripts/verify.sh
if ((addon)); then docker compose exec -T panel python -c 'import app; s=app.call("pihole_status"); assert s["udp"] and s["tcp"]'; fi
if ((addon)) && grep -q '^NWV_PIHOLE_HTTPS_DOMAIN=.' .env; then bash scripts/pihole-ca-export.sh || echo 'CA export not confirmed; run pihole.sh setup' >&2; fi
printf '%s\t%s\t%s\t%s\n' "$STAMP" "$OLD" "$NEW" "$BACKUP" >> upgrade-history.tsv
rm -f /var/lib/networld-vpn/exports/maintenance.json
bash scripts/maintenance.sh history || echo 'Maintenance history export failed; retry manually' >&2
printf '\nNETWORLD VPN %s\nBackup: %s\nRollback: bash %s/scripts/rollback.sh %s\n' "$(cat VERSION)" "$BACKUP" "$DEST" "$BACKUP"
