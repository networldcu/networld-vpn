#!/usr/bin/env bash
set -Eeuo pipefail
[[ $EUID == 0 ]] || exit 1
case ${1:-} in
 enable)
   cat >/etc/systemd/system/networld-vpn-pihole-cert.service <<'UNIT'
[Unit]
Description=NETWORLD VPN private Pi-hole certificate verification
After=docker.service
[Service]
Type=oneshot
ExecStart=/usr/bin/flock -n /run/lock/networld-vpn-maintenance.lock /usr/bin/python3 /opt/networld-vpn/scripts/pihole-cert-check.py
UNIT
   cat >/etc/systemd/system/networld-vpn-pihole-cert.timer <<'UNIT'
[Unit]
Description=Daily private Pi-hole certificate verification
[Timer]
OnCalendar=daily
Persistent=true
RandomizedDelaySec=300
[Install]
WantedBy=timers.target
UNIT
   systemctl daemon-reload
   systemctl enable --now networld-vpn-pihole-cert.timer;;
 disable) systemctl disable --now networld-vpn-pihole-cert.timer;;
 status) systemctl list-timers --all networld-vpn-pihole-cert.timer;;
 *) echo 'Usage: pihole-cert-schedule.sh enable|disable|status'; exit 1;;
esac
