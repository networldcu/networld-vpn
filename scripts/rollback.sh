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
OLD=$(cat "$B/code/VERSION")
[[ -f $B/source-version && -f $B/target-version && -f $B/upgrade-compatibility.json ]] || { echo 'Backup predates cumulative upgrades; use its matching rollback script'; exit 1; }
[[ $OLD == "$(cat "$B/source-version")" ]] || exit 1
python3 "$(dirname "${BASH_SOURCE[0]}")/upgrade-path.py" "$B/upgrade-compatibility.json" "$OLD" "$(cat "$B/target-version")"
python3 "$(dirname "${BASH_SOURCE[0]}")/validate-backup.py" "$B/panel-data.tar.gz" "$B/agent-data.tar.gz"
S=$(cat "$B/stamp"); [[ $S =~ ^[0-9]{8}T[0-9]{6}Z$ ]] || exit 1
for svc in agent panel; do docker image inspect "networld-vpn-$svc:rollback-$S" >/dev/null; done
for vol in panel-data agent-data; do tar -tzf "$B/$vol.tar.gz" >/dev/null; done
read -rp 'Restore pre-upgrade state? All newer changes will be lost. Type ROLLBACK: ' answer
[[ $answer == ROLLBACK ]] || exit 1
if systemctl is-active --quiet networld-vpn-backup.timer; then echo "Disable NETWORLD backup timer before rollback (scripts/backup-schedule.sh disable)"; exit 1; fi
[[ -f $D/VERSION && $(cat "$D/VERSION") == "$(cat "$B/target-version")" ]] || { echo "Current deployment does not match backup target; use snapshot/manual recovery"; exit 1; }
cd "$D"
if grep -q '^COMPOSE_FILE=.*:compose\.pihole\.yml$' .env; then echo "Disable Pi-hole safely before rollback (docs/PIHOLE.md)."; exit 1; fi
docker compose stop
# Retain current state for manual recovery, including traffic history.
R=/root/networld-vpn-before-rollback-$(date -u +%Y%m%dT%H%M%SZ)
install -d -m 0700 "$R"
for vol in panel-data agent-data; do
  docker run --rm --network none -v "networld-vpn_${vol}:/source:ro" -v "$R:/out" alpine:3.22 tar -czf "/out/$vol.tar.gz" -C /source .
done
python3 "$(dirname "${BASH_SOURCE[0]}")/validate-backup.py" "$R/panel-data.tar.gz" "$R/agent-data.tar.gz"
for vol in panel-data agent-data; do
  docker run --rm --network none -v "networld-vpn_${vol}:/target" -v "$B:/in:ro" alpine:3.22 sh -ec 'find /target -mindepth 1 -maxdepth 1 -exec rm -rf -- {} \; ; tar -xzf "/in/$1.tar.gz" -C /target' sh "$vol"
done
for svc in agent panel; do docker image tag "networld-vpn-$svc:rollback-$S" "networld-vpn-$svc:latest"; done
cd /opt
mv "$D" "$R/code"
cp -a "$B/code" "$D"
cd "$D"
if docker image inspect "networld-vpn-caddy:rollback-$S" >/dev/null 2>&1; then
  docker image tag "networld-vpn-caddy:rollback-$S" networld-vpn-caddy:latest
fi
docker compose up -d --no-build --pull never --force-recreate --wait
bash scripts/verify.sh
# Host report may refer to newer code/data; discard only sanitized exported reports.
rm -f /var/lib/networld-vpn/exports/maintenance.json /var/lib/networld-vpn/exports/upgrade-history.json
if [[ -f scripts/maintenance.sh ]]; then bash scripts/maintenance.sh history || true; fi
printf 'Rollback complete. Newer state saved: %s\n' "$R"
