#!/usr/bin/env bash
# Opt-in root timer. A daily cold backup causes a brief VPN outage.
set -Eeuo pipefail
[[ $EUID == 0 ]] || exit 1
case ${1:-} in
  enable)
    [[ -f /var/lib/networld-vpn/backup.passphrase || -d /var/lib/networld-vpn/backup.recipient ]] || { echo 'Configure passphrase first'; exit 1; }
    read -rp 'Daily local time HH:MM [03:00]: ' hh; hh=${hh:-03:00}
    [[ $hh =~ ^([01][0-9]|2[0-3]):[0-5][0-9]$ ]] || exit 1
    read -rp 'Retention count [7]: ' keep; keep=${keep:-7}; [[ $keep =~ ^[1-9][0-9]{0,2}$ ]] || exit 1
    read -rp 'Maximum age in days (0 = disabled) [0]: ' days; days=${days:-0}; [[ $days =~ ^(0|[1-9][0-9]{0,3})$ ]] || exit 1
    cat >/etc/systemd/system/networld-vpn-backup.service <<UNIT
[Unit]
Description=NETWORLD VPN encrypted cold backup
After=docker.service
Requires=docker.service
[Service]
Type=oneshot
Environment=NWV_BACKUP_KEEP=$keep
Environment=NWV_BACKUP_MAX_DAYS=$days
ExecStart=/bin/bash /opt/networld-vpn/scripts/backup-encrypted.sh
UNIT
    cat >/etc/systemd/system/networld-vpn-backup.timer <<UNIT
[Unit]
Description=Daily NETWORLD VPN encrypted cold backup
[Timer]
OnCalendar=*-*-* $hh:00
Persistent=false
[Install]
WantedBy=timers.target
UNIT
    systemctl daemon-reload; systemctl enable --now networld-vpn-backup.timer;;
  disable) systemctl disable --now networld-vpn-backup.timer;;
  status) systemctl list-timers networld-vpn-backup.timer --all;;
  *) echo 'Usage: backup-schedule.sh enable | disable | status'; exit 1;;
esac
