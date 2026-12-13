#!/usr/bin/env bash
set -Eeuo pipefail
[[ $EUID == 0 ]] || exit 1
case ${1:-} in
 enable)
  [[ ! -e /var/lib/networld-vpn/backup.recipient && ! -L /var/lib/networld-vpn/backup.recipient ]] || { echo "Public-key mode: verify offline"; exit 1; }
  [[ -f /var/lib/networld-vpn/backup.passphrase ]] || { echo 'Configure encrypted backup first'; exit 1; }
  cat >/etc/systemd/system/networld-vpn-backup-verify.service <<'UNIT'
[Unit]
Description=NETWORLD VPN verify latest encrypted backup
[Service]
Type=oneshot
ExecStart=/bin/bash /opt/networld-vpn/scripts/backup-verify.sh
UNIT
  cat >/etc/systemd/system/networld-vpn-backup-verify.timer <<'UNIT'
[Unit]
Description=Verify NETWORLD VPN backup weekly
[Timer]
OnCalendar=Sun *-*-* 05:00:00
Persistent=false
[Install]
WantedBy=timers.target
UNIT
  systemctl daemon-reload; systemctl enable --now networld-vpn-backup-verify.timer;;
 disable) systemctl disable --now networld-vpn-backup-verify.timer;;
 status) systemctl list-timers networld-vpn-backup-verify.timer --all;;
 *) echo 'Usage: backup-verify-schedule.sh enable | disable | status'; exit 1;;
esac
