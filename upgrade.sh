#!/usr/bin/env bash
# Cumulative upgrade from explicitly supported schemas; preserve named volumes and .env.
set -Eeuo pipefail
umask 077
[[ $EUID == 0 ]] || exit 1
# Same lock order as uninstall and install -> Pi-hole. Never race a resume.
exec 9>/run/lock/networld-vpn-install.lock
flock -n 9 || { echo 'Installation already running'; exit 1; }
exec 8>/run/lock/networld-vpn-maintenance.lock
flock -n 8 || { echo "Maintenance already running"; exit 1; }
# Keep lock in the supervising shell, not Docker clients.
docker() { command docker "$@" 8>&- 9>&-; }
SRC=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
DEST=/opt/networld-vpn
[[ $EUID == 0 && $SRC != "$DEST" && -f $DEST/.env && -f $SRC/VERSION ]] || { echo 'Run as root from extracted kit, with existing installation'; exit 1; }
OLD=$(cat "$DEST/VERSION"); NEW=$(cat "$SRC/VERSION")
source "$SRC/scripts/require-release.sh"
nwv_require_release "$SRC" "$NEW"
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
[[ ! -e $SRC/.env && ! -e $SRC/.install-pending ]] || { echo 'Kit must not contain .env'; exit 1; }
cd "$DEST"
unset NWV_PROTECTED_DESTINATIONS
# A host ACME worker must not execute across a code switch.
if systemctl is-active --quiet networld-vpn-certificate-control.socket || systemctl is-active --quiet networld-vpn-certificate.service; then
  echo 'Finish ACME requests and disable certificate control before upgrade: bash scripts/certificates.sh disable' >&2; exit 1
fi
# Preserve only a known, core-complete, Pi-hole-not-yet-installed recovery state.
pending=0
if [[ -e .install-pending || -L .install-pending ]]; then
  [[ $revision == 1 && -f .install-pending && ! -L .install-pending && $(stat -c '%u:%a' .install-pending) == 0:600 ]] || { echo 'Unsupported pending installation; inspect state before upgrading'; exit 1; }
  mapfile -t pending_state < .install-pending
  [[ ${#pending_state[@]} == 4 && ${pending_state[0]} == addon && ${pending_state[1]} == yes ]] || { echo 'Only pending Pi-hole activation can be upgraded'; exit 1; }
  for flag in "${pending_state[2]}" "${pending_state[3]}"; do [[ $flag == yes || $flag == no ]] || exit 1; done
  if grep -qE '^NWV_PIHOLE_|^COMPOSE_FILE=.*compose\.pihole' .env; then echo 'Partial Pi-hole settings exist; inspect before upgrading'; exit 1; fi
  partial=$(docker ps -aq --filter label=com.docker.compose.project=networld-vpn --filter label=com.docker.compose.service=pihole)
  partial_volume=$(docker volume ls -q --filter label=com.docker.compose.project=networld-vpn --filter label=com.docker.compose.volume=pihole-data)
  [[ -z $partial && -z $partial_volume ]] || { echo 'Partial Pi-hole deployment exists; inspect before upgrading'; exit 1; }
  python3 "$SRC/scripts/pihole-ref.py" >/dev/null
  pending=1
  echo 'Pending Pi-hole phase will be preserved; resume after successful upgrade.'
fi
volumes=(panel-data agent-data)
addon=0
if grep -q '^COMPOSE_FILE=.*:compose\.pihole\.yml$' .env; then
  addon=1; volumes+=(pihole-data)
  [[ $(docker compose ps --status running -q pihole | wc -l) == 1 ]] || { echo 'Pi-hole must be running'; exit 1; }
  # Preserve old image for recovery; select the pinned replacement before stopping services.
  ref=$(sed -n 's/^NWV_PIHOLE_IMAGE=//p' .env)
  [[ $ref =~ ^ghcr\.io/networldcu/networld-vpn-pihole@sha256:[0-9a-f]{64}$ ]] || exit 1
  docker image inspect "$ref" >/dev/null
  newref=$(python3 "$SRC/scripts/pihole-ref.py")
fi
[[ $(docker compose ps --status running -q agent | wc -l) == 1 && $(docker compose ps --status running -q panel | wc -l) == 1 ]] || { echo 'Agent and panel must be running'; exit 1; }
echo 'Se guardarán el código, imágenes y datos necesarios para rollback. Se actualizarán los servicios conservando volúmenes, configuración y claves; la VPN se interrumpirá brevemente.'
echo 'Code, images and data needed for rollback will be saved. Services will be upgraded retaining volumes, settings and keys; VPN will briefly be interrupted.'
read -rp 'Actualizar / Upgrade: type UPGRADE: ' answer
[[ $answer == UPGRADE ]] || exit 1
STAMP=$(date -u +%Y%m%dT%H%M%SZ)
JOURNAL=/var/lib/networld-vpn/upgrade-attempts.tsv
install -d -m 0700 /var/lib/networld-vpn
phase=prepare
restore_local_tags() {
  local svc
  for svc in agent panel caddy; do
    if docker image inspect "networld-vpn-$svc:rollback-$STAMP" >/dev/null 2>&1; then
      docker image tag "networld-vpn-$svc:rollback-$STAMP" "networld-vpn-$svc:latest" || return 1
    fi
  done
}
record_attempt() {
  printf '%s\t%s\t%s\t%s\t%s\n' "$STAMP" "$OLD" "$NEW" "$1" "$phase" >> "$JOURNAL"
}
finish_attempt() {
  rc=$?; trap - EXIT
  if ((rc)); then
    if [[ $phase == prepare ]]; then restore_local_tags || echo "Old local tags not restored; inspect backup" >&2; fi
    record_attempt failed || true
    echo "Upgrade failed during $phase. Recovery: ${BACKUP:-not created}. Do not rerun blindly." >&2
  else record_attempt completed || true; fi
  if [[ -f $DEST/scripts/maintenance.sh ]]; then (cd "$DEST"; bash "$SRC/scripts/maintenance.sh" history) >/dev/null 2>&1 || true; fi
  exit "$rc"
}
trap finish_attempt EXIT
# Check free space conservatively, before stopping anything (images may require more).
need=$(du -sk "$DEST" | awk '{print $1}')
for path in /opt /root; do
  free=$(df -Pk "$path" | awk 'NR==2 {print $4}')
  [[ $free =~ ^[0-9]+$ ]] && (( free >= need + 1048576 )) || { echo "Insufficient free space on $path" >&2; exit 1; }
done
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
source "$SRC/scripts/archive-helper.sh"
nwv_archive_prepare
cp -a "$SRC"/. "$STAGE"/
python3 "$SRC/scripts/normalize-host-code.py" "$STAGE"
cp -p .env "$STAGE/.env"
if ((pending)); then cp -p .install-pending "$STAGE/.install-pending"; fi
if ((addon)); then
  # Official CI audits both platforms; verify the pinned digest and package floors locally.
  (cd "$STAGE"; bash scripts/pihole-prepare.sh "$newref" 8>&- 9>&-)
  sed -i '/^NWV_PIHOLE_IMAGE=/d' "$STAGE/.env"
  printf 'NWV_PIHOLE_IMAGE=%s\n' "$newref" >> "$STAGE/.env"
fi
if [[ -f upgrade-history.tsv ]]; then cp -p upgrade-history.tsv "$STAGE/"; fi
for dir in tls-private tls-trust; do if [[ -d $DEST/$dir ]]; then cp -a "$DEST/$dir" "$STAGE/"; fi; done
sed -i '/^NWV_HOST_ZONE=/d' "$STAGE/.env"
printf 'NWV_HOST_ZONE=%s\n' "$(bash "$STAGE/scripts/host-zone.sh")" >> "$STAGE/.env"
install -d -m 0750 -o root -g 10001 /var/lib/networld-vpn/exports
if ((addon)); then python3 "$STAGE/scripts/pihole-addresses.py" --migrate "$STAGE/.env" 8>&- 9>&-; fi
(cd "$STAGE"; python3 scripts/host-network-guard.py .env 8>&- 9>&-; docker compose config --quiet; bash scripts/prepare-images.sh 8>&- 9>&-)
# If an error follows, the snapshot and image tags remain. No automatic deletion.
snapshot_error() {
  trap - ERR
  echo "Snapshot failed; restarting original stack. Backup: $BACKUP" >&2
  (cd "$DEST"; restore_local_tags && bash "$SRC/scripts/start-stack.sh" --no-build --pull never --wait --wait-timeout 120 8>&- 9>&-) || echo 'Original stack restart failed; inspect console' >&2
  exit 1
}
phase=snapshot
trap snapshot_error ERR
# Freeze admin mutations, sample only public IDs and transfer counters from old agent.
docker compose stop panel
docker compose stop
for vol in "${volumes[@]}"; do
  nwv_archive -v "networld-vpn_${vol}:/source:ro" -v "$BACKUP:/out" --entrypoint /bin/tar "$NWV_ARCHIVE_IMAGE" --numeric-owner -czf "/out/$vol.tar.gz" -C /source .
  tar -tzf "$BACKUP/$vol.tar.gz" >/dev/null
done
# Preserve Caddy volumes, socket volume and all previous environment settings.
python3 "$SRC/scripts/validate-backup.py" "$BACKUP/panel-data.tar.gz" "$BACKUP/agent-data.tar.gz"
if ((addon)); then python3 "$SRC/scripts/validate-backup.py" --pihole "$BACKUP/pihole-data.tar.gz"; fi
touch "$BACKUP/complete"
trap 'echo "Upgrade interrupted. Backup: $BACKUP. See docs/ACTUALIZACION.md. Do not rerun blindly." >&2' ERR
phase=switch
# Use same Compose project name, not a new stack. Keep previous code in backup.
mv "$DEST" "$BACKUP/previous"
mv "$STAGE" "$DEST"
cd "$DEST"
phase=verify
bash scripts/start-stack.sh --no-build --pull never --wait --wait-timeout 120 8>&- 9>&-
bash scripts/verify.sh --strict 8>&- 9>&-
if ((addon)) && grep -q '^NWV_PIHOLE_HTTPS_DOMAIN=.' .env; then bash scripts/pihole-ca-export.sh 8>&- 9>&-; fi
printf '%s\t%s\t%s\t%s\n' "$STAMP" "$OLD" "$NEW" "$BACKUP" >> upgrade-history.tsv
rm -f /var/lib/networld-vpn/exports/maintenance.json
bash scripts/maintenance.sh history || echo 'Maintenance history export failed; retry manually' >&2
phase=complete
if ((pending)); then echo 'Pi-hole activation remains pending: bash /opt/networld-vpn/install.sh --resume'; fi
printf '\nNETWORLD VPN %s · %s\nBackup: %s\nRollback: bash %s/scripts/rollback.sh %s\n' "$(cat VERSION)" "$(cat REVISION)" "$BACKUP" "$DEST" "$BACKUP"
