#!/usr/bin/env bash
# Opt-in host setup. Never alter global certbot configuration or other services.
set -Eeuo pipefail
umask 077
[[ $EUID == 0 ]] || exit 1
cd /opt/networld-vpn
[[ $# == 1 ]] || { echo 'Usage: certificates.sh enable | issue | disable'; exit 1; }
case $1 in
  enable)
    exec 8>/run/lock/networld-vpn-maintenance.lock
    flock -n 8 || { echo "Maintenance running"; exit 1; }
    [[ -z ${DOCKER_HOST:-} && $(docker context show) == default ]] || { echo "Local default Docker context required"; exit 1; }
    grep -qE '^NWV_TLS_MODE=(local|manual)$' .env || { echo 'Supported: private CA or managed DNS-01'; exit 1; }
    /usr/bin/python3 -I scripts/normalize-host-code.py /opt/networld-vpn
    install -d -m 0700 -o root -g root /var/lib/networld-vpn/acme
    install -d -m 0750 -o root -g 10001 /var/lib/networld-vpn/exports
    if [[ ! -s /var/lib/networld-vpn/acme/email ]]; then
      echo 'Let’s Encrypt subscriber agreement: https://letsencrypt.org/repository/'
      read -rp 'Correo de contacto ACME / ACME contact email: ' email
      [[ $email =~ ^[^[:space:]@]+@[^[:space:]@]+\.[^[:space:]@]+$ && ${#email} -le 254 ]] || exit 1
      read -rp 'Aceptar condiciones e instalar dependencias / Accept terms and install dependencies (ACME): ' answer
      [[ $answer == ACME ]] || exit 1
      if ! [[ -x /usr/bin/certbot && -x /usr/bin/dig ]]; then
        apt-get update 8>&-
        DEBIAN_FRONTEND=noninteractive apt-get install --no-remove -y certbot dnsutils 8>&-
      fi
      printf '%s\n' "$email" > /var/lib/networld-vpn/acme/email
      chmod 600 /var/lib/networld-vpn/acme/email
    fi
    [[ -x /usr/bin/certbot && -x /usr/bin/dig ]] || { echo "APT certbot and dig required"; exit 1; }
    /usr/bin/python3 -I scripts/certificate-control.py preflight
    for unit in networld-vpn-certificate-control.socket networld-vpn-certificate-control@.service networld-vpn-certificate.service; do
      install -m 0644 "scripts/$unit" "/etc/systemd/system/$unit"
    done
    systemctl daemon-reload
    systemctl enable --now networld-vpn-certificate-control.socket 8>&-
    ;;
  disable)
    systemctl disable --now networld-vpn-certificate-control.socket
    systemctl stop networld-vpn-certificate.service
    ;;
  issue) exec /usr/bin/python3 -I scripts/certificate-control.py issue;;
  *) exit 1;;
esac
