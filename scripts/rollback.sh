#!/usr/bin/env bash
# Restore the pre-upgrade code, volumes, and exact images. New changes are lost.
set -Eeuo pipefail
umask 077
[[ $EUID == 0 ]] || exit 1
exec 8>/run/lock/networld-vpn-maintenance.lock
flock -n 8 || { echo "Maintenance already running"; exit 1; }
docker() { command docker "$@" 8>&-; }
[[ $EUID == 0 ]] || exit 1
B=$(realpath -- "${1:?backup directory required}")
D=/opt/networld-vpn
[[ -f $B/complete && -f $B/code/.env && -f $B/code/VERSION && -f $B/stamp && -f $B/panel-data.tar.gz && -f $B/agent-data.tar.gz ]] || { echo 'Incomplete upgrade backup'; exit 1; }
OLD=$(cat "$B/code/VERSION")
[[ -f $B/source-version && -f $B/target-version && -f $B/upgrade-compatibility.json ]] || { echo 'Backup predates cumulative upgrades; use its matching rollback script'; exit 1; }
[[ $OLD == "$(cat "$B/source-version")" ]] || exit 1
if [[ -f $B/target-revision ]]; then
  targetrev=$(cat "$B/target-revision"); [[ -f $D/REVISION && $(cat "$D/REVISION") == "$targetrev" ]] || exit 1
  args=(); if [[ -f $B/source-revision ]]; then
    source_rev=initial; [[ ! -f $B/code/REVISION ]] || source_rev=$(cat "$B/code/REVISION")
    [[ $(cat "$B/source-revision") == "$source_rev" ]] || exit 1
    args+=("$source_rev")
  fi
  python3 "$(dirname "${BASH_SOURCE[0]}")/upgrade-path.py" "$B/upgrade-compatibility.json" "$OLD" "$(cat "$B/target-version")" "$targetrev" "${args[@]}"
else
  python3 "$(dirname "${BASH_SOURCE[0]}")/upgrade-path.py" "$B/upgrade-compatibility.json" "$OLD" "$(cat "$B/target-version")"
fi
python3 "$(dirname "${BASH_SOURCE[0]}")/validate-backup.py" "$B/panel-data.tar.gz" "$B/agent-data.tar.gz"
S=$(cat "$B/stamp"); [[ $S =~ ^[0-9]{8}T[0-9]{6}Z$ ]] || exit 1
for svc in agent panel; do docker image inspect "networld-vpn-$svc:rollback-$S" >/dev/null; done
for vol in panel-data agent-data; do tar -tzf "$B/$vol.tar.gz" >/dev/null; done
echo 'Se restaurarán código, imágenes y datos del respaldo anterior. Los cambios posteriores dejarán de estar activos; se guardará el estado actual por separado. Puede haber un corte de VPN/DNS.'
echo 'Restore pre-upgrade code, images and data. Later changes will no longer be active; current state is saved separately. VPN/DNS may be interrupted.'
read -rp 'Revertir / Rollback: type ROLLBACK: ' answer
[[ $answer == ROLLBACK ]] || exit 1
for timer in pihole-cert pihole-summary; do
  if systemctl is-active --quiet "networld-vpn-$timer.timer"; then echo "Disable timer before rollback: bash scripts/$timer-schedule.sh disable" >&2; exit 1; fi
done
if systemctl is-active --quiet networld-vpn-backup.timer; then echo "Disable NETWORLD backup timer before rollback (scripts/backup-schedule.sh disable)"; exit 1; fi
[[ -f $D/VERSION && $(cat "$D/VERSION") == "$(cat "$B/target-version")" ]] || { echo "Current deployment does not match backup target; use snapshot/manual recovery"; exit 1; }
cd "$D"
if systemctl is-active --quiet networld-vpn-pihole-control.socket; then echo 'Disable Pi-hole host control before rollback: bash scripts/pihole.sh control-disable'; exit 1; fi
volumes=(panel-data agent-data)
if grep -q '^COMPOSE_FILE=.*:compose\.pihole\.yml$' .env; then
  grep -q '^COMPOSE_FILE=.*:compose\.pihole\.yml$' "$B/code/.env" || { echo 'Addon state changed; manual recovery required'; exit 1; }
  python3 scripts/validate-backup.py --pihole "$B/pihole-data.tar.gz"
  ref=$(sed -n 's/^NWV_PIHOLE_IMAGE=//p' "$B/code/.env")
  current_ref=$(sed -n 's/^NWV_PIHOLE_IMAGE=//p' .env)
  [[ $ref == "$current_ref" ]] || { echo 'Rollback would restore a different Pi-hole image. Refusing to reactivate a potentially vulnerable image; recover in an isolated VM.' >&2; exit 1; }
  docker image inspect "$ref" >/dev/null
  volumes+=(pihole-data)
elif grep -q '^COMPOSE_FILE=.*:compose\.pihole\.yml$' "$B/code/.env"; then echo 'Addon state changed; manual recovery required'; exit 1; fi
source scripts/archive-helper.sh
nwv_archive_prepare
trap 'echo "Recovery snapshot failed; restarting original stack" >&2; docker compose up -d --wait || true' ERR
docker compose stop
rm -f /var/lib/networld-vpn/exports/pihole-ca.crt
# Retain current state for manual recovery, including traffic history.
R=/root/networld-vpn-before-rollback-$(date -u +%Y%m%dT%H%M%SZ)
install -d -m 0700 "$R"
for vol in "${volumes[@]}"; do
  nwv_archive -v "networld-vpn_${vol}:/source:ro" -v "$R:/out" --entrypoint /bin/tar "$NWV_ARCHIVE_IMAGE" --numeric-owner -czf "/out/$vol.tar.gz" -C /source .
done
python3 "$(dirname "${BASH_SOURCE[0]}")/validate-backup.py" "$R/panel-data.tar.gz" "$R/agent-data.tar.gz"
if [[ -f $R/pihole-data.tar.gz ]]; then python3 scripts/validate-backup.py --pihole "$R/pihole-data.tar.gz"; fi
trap 'echo "Rollback interrupted; recovery directory: $R" >&2' ERR
for vol in "${volumes[@]}"; do
  nwv_archive -v "networld-vpn_${vol}:/target" -v "$B:/in:ro" --entrypoint /bin/sh "$NWV_ARCHIVE_IMAGE" -ec 'find /target -mindepth 1 -maxdepth 1 -exec rm -rf -- {} \; ; tar --numeric-owner -xzf "/in/$1.tar.gz" -C /target' sh "$vol"
done
for svc in agent panel; do docker image tag "networld-vpn-$svc:rollback-$S" "networld-vpn-$svc:latest"; done
cp scripts/start-stack.sh "$R/start-stack.sh"
cd /opt
mv "$D" "$R/code"
cp -a "$B/code" "$D"
cd "$D"
if docker image inspect "networld-vpn-caddy:rollback-$S" >/dev/null 2>&1; then
  docker image tag "networld-vpn-caddy:rollback-$S" networld-vpn-caddy:latest
fi
docker run --rm --network none -v networld-vpn_panel-data:/data --entrypoint python "networld-vpn-panel:rollback-$S" -c 'import sqlite3; c=sqlite3.connect("/data/vpn.sqlite3"); c.execute("DELETE FROM delivery_links") if c.execute("SELECT 1 FROM sqlite_master WHERE name=?",("delivery_links",)).fetchone() else None; c.commit()'
bash "$R/start-stack.sh" --no-build --pull never --force-recreate --wait --wait-timeout 120 8>&-
bash scripts/verify.sh 8>&-
if [[ -f scripts/pihole-ca-export.sh ]] && grep -q '^NWV_PIHOLE_HTTPS_DOMAIN=.' .env; then bash scripts/pihole-ca-export.sh || echo 'CA export not confirmed' >&2; fi
# Host report may refer to newer code/data; discard only sanitized exported reports.
rm -f /var/lib/networld-vpn/exports/maintenance.json /var/lib/networld-vpn/exports/upgrade-history.json
if [[ -f scripts/maintenance.sh ]]; then bash scripts/maintenance.sh history || true; fi
printf 'Rollback complete. Newer state saved: %s\n' "$R"
