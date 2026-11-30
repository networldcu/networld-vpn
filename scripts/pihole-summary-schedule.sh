#!/usr/bin/env bash
set -Eeuo pipefail
[[ $EUID == 0 ]] || exit 1
case ${1:-} in
 enable)
   cat >/etc/systemd/system/networld-vpn-pihole-summary.service <<'UNIT'
[Unit]
Description=NETWORLD VPN private Pi-hole aggregate statistics
After=docker.service
[Service]
Type=oneshot
ExecStart=/usr/bin/flock -n /run/lock/networld-vpn-maintenance.lock /usr/bin/python3 /opt/networld-vpn/scripts/pihole-summary.py
UNIT
   cat >/etc/systemd/system/networld-vpn-pihole-summary.timer <<'UNIT'
[Unit]
Description=NETWORLD VPN 15-minute aggregate statistics
[Timer]
OnCalendar=*-*-* *:00/15:00
Persistent=true
RandomizedDelaySec=30
[Install]
WantedBy=timers.target
UNIT
   systemctl daemon-reload
   systemctl enable --now networld-vpn-pihole-summary.timer;;
 disable) systemctl disable --now networld-vpn-pihole-summary.timer;;
 status) systemctl list-timers --all networld-vpn-pihole-summary.timer;;
 *) echo 'Usage: pihole-summary-schedule.sh enable|disable|status'; exit 1;;
esac
