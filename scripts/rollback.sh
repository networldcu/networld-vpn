#!/usr/bin/env bash
# Restore the pre-upgrade code, volumes, and exact images. New changes are lost.
set -Eeuo pipefail
umask 077
[[ $EUID == 0 ]] || exit 1
exec 8>/run/lock/networld-vpn-maintenance.lock
flock -n 8 || { echo "Maintenance already running"; exit 1; }
[[ $EUID == 0 ]] || exit 1
B=$(realpath -- "${1:?backup directory required}")
D=/opt/networld-vpn
[[ -f $B/complete && -f $B/code/.env && -f $B/code/VERSION && -f $B/stamp && -f $B/panel-data.tar.gz && -f $B/agent-data.tar.gz ]] || { echo 'Incomplete upgrade backup'; exit 1; }
[[ $(cat "$B/code/VERSION") == 0.4.0-beta.1 ]] || exit 1
S=$(cat "$B/stamp"); [[ $S =~ ^[0-9]{8}T[0-9]{6}Z$ ]] || exit 1
for svc in agent panel; do docker image inspect "networld-vpn-$svc:rollback-$S" >/dev/null; done
for vol in panel-data agent-data; do tar -tzf "$B/$vol.tar.gz" >/dev/null; done
read -rp 'Restore pre-upgrade state? All newer changes will be lost. Type ROLLBACK: ' answer
[[ $answer == ROLLBACK ]] || exit 1
if systemctl is-active --quiet networld-vpn-backup.timer; then echo "Disable NETWORLD backup timer before rollback (scripts/backup-schedule.sh disable)"; exit 1; fi
cd "$D"; docker compose stop
# Retain current state for manual recovery, including traffic history.
R=/root/networld-vpn-before-rollback-$(date -u +%Y%m%dT%H%M%SZ)
install -d -m 0700 "$R"
for vol in panel-data agent-data; do
  docker run --rm --network none -v "networld-vpn_${vol}:/source:ro" -v "$R:/out" alpine:3.22 tar -czf "/out/$vol.tar.gz" -C /source .
done
for vol in panel-data agent-data; do
  docker run --rm --network none -v "networld-vpn_${vol}:/target" -v "$B:/in:ro" alpine:3.22 sh -ec 'find /target -mindepth 1 -maxdepth 1 -exec rm -rf -- {} \; ; tar -xzf "/in/$1.tar.gz" -C /target' sh "$vol"
done
for svc in agent panel; do docker image tag "networld-vpn-$svc:rollback-$S" "networld-vpn-$svc:latest"; done
cd /opt
mv "$D" "$R/code"
cp -a "$B/code" "$D"
cd "$D"
docker compose up -d --no-build --force-recreate --wait
bash scripts/verify.sh
printf 'Rollback complete. Newer state saved: %s\n' "$R"
