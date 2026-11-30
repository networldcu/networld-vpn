#!/usr/bin/env bash
# Mark a failed attempt recovered only after strict checks; never restore or mutate VPN data.
set -Eeuo pipefail
umask 077
[[ $EUID == 0 && $# == 1 ]] || { echo 'Usage: recover-upgrade.sh /root/networld-vpn-upgrade-STAMP'; exit 2; }
exec 8>/run/lock/networld-vpn-maintenance.lock
flock -n 8 || { echo 'Maintenance already running'; exit 1; }
B=$(realpath -- "$1"); cd /opt/networld-vpn
[[ -f $B/complete && -f $B/stamp && -f $B/source-version && -f $B/target-version ]] || { echo 'Incomplete backup'; exit 1; }
stamp=$(cat "$B/stamp"); old=$(cat "$B/source-version"); new=$(cat "$B/target-version")
[[ $stamp =~ ^[0-9]{8}T[0-9]{6}Z$ && $B == /root/networld-vpn-upgrade-"$stamp" && $new == "$(cat VERSION)" ]] || exit 1
[[ $old =~ ^[0-9]+\.[0-9]+\.[0-9]+(-(beta|rc)\.[0-9]+)?$ ]] || exit 1
journal=/var/lib/networld-vpn/upgrade-attempts.tsv
prefix=$(printf '%s\t%s\t%s' "$stamp" "$old" "$new")
last=$(awk -F '\t' -v stamp="$stamp" -v old="$old" -v new="$new" '$1==stamp && $2==old && $3==new {s=$4} END{print s}' "$journal")
[[ $last == failed ]] || { echo 'No unresolved matching failure'; exit 1; }
if [[ -f $B/target-revision ]]; then [[ $(cat "$B/target-revision") == "$(cat REVISION)" ]] || exit 1; fi
bash scripts/verify.sh --strict 8>&-
if grep -q '^NWV_PIHOLE_HTTPS_DOMAIN=.' .env; then bash scripts/pihole-ca-export.sh 8>&-; fi
printf '%s\trecovered\trecovery\n' "$prefix" >> "$journal"
bash scripts/maintenance.sh history 8>&-
echo 'Recovery verified against current installed code; original failure retained in journal.'
