#!/usr/bin/env bash
set -Eeuo pipefail
umask 077
[[ $EUID == 0 ]] || { echo 'Run as root'; exit 1; }
cd /opt/networld-vpn
exec 8>/run/lock/networld-vpn-maintenance.lock
flock -n 8 || { echo 'Maintenance already running'; exit 1; }
docker() { command docker "$@" 8>&-; }
[[ -f compose.pihole.yml && -f .env ]] || exit 1
# Avoid ambient overrides of Compose paths/settings; use deployment .env only.
unset COMPOSE_FILE NWV_PIHOLE_IMAGE NWV_PIHOLE_SUBNET NWV_PIHOLE_TARGET NWV_PIHOLE_AGENT_IP NWV_PIHOLE_PASSWORD NWV_PIHOLE_ADMIN_PORT NWV_PIHOLE_UPSTREAMS NWV_PIHOLE_HTTPS_DOMAIN NWV_PIHOLE_WEB_PORTS NWV_PIHOLE_TLS_CERT NWV_PIHOLE_TLS_VALIDITY
is_enabled() { grep -q '^COMPOSE_FILE=.*:compose\.pihole\.yml$' .env; }
case ${1:-status} in
  status)
    if ! is_enabled; then echo 'Pi-hole not installed'; exit 0; fi
    docker compose ps pihole
    timeout --kill-after=5s 15s docker compose exec -T --interactive=false panel python -c 'import app; s=app.call("pihole_status"); print(s); assert s["udp"] and s["tcp"]' </dev/null 8>&-
    ;;
  enable)
    ! is_enabled || { echo 'Already enabled'; exit 1; }
    [[ $(docker compose ps --status running -q agent | wc -l) == 1 && $(docker compose ps --status running -q panel | wc -l) == 1 ]] || { echo 'Core must be running'; exit 1; }
    python3 - "$(docker compose version --short)" <<'PY'
import re,sys
m=re.match(r'v?(\d+)\.(\d+)\.(\d+)',sys.argv[1]); assert m and tuple(map(int,m.groups()))>=(2,33,1), 'Compose >= 2.33.1 required for gw_priority; do not replace engine automatically'
PY
    # Docker versions before 28 have a known localhost-publish L2 exposure caveat.
    python3 - "$(docker version --format '{{.Server.Version}}')" <<'PYVER'
import re,sys
m=re.match(r'v?(\d+)\.(\d+)\.(\d+)',sys.argv[1]); assert m and int(m.group(1))>=28, 'Docker Engine >= 28 required for localhost port isolation; no automatic upgrade'
PYVER
    bash scripts/ensure-addon-deps.sh 8>&-
    vpn=$(sed -n 's/^VPN_NETWORK=//p' .env)
    subnet=172.31.254.0/29
    port=$(python3 scripts/install-wizard.py suggest tcp 18081) || exit 1
    while :; do
      read -rp "Subred privada / Private addon subnet [$subnet]: " selected || exit 1
      subnet=${selected:-$subnet}
      read -rp "Puerto TCP admin local / Local admin TCP port [$port]: " selected || exit 1
      port=${selected:-$port}
      if result=$(python3 scripts/pihole-network.py "$subnet" "$vpn" "$port"); then break; fi
      echo 'Corrige subred o puerto / Correct subnet or port.'
    done
    mapfile -t net <<< "$result"; [[ ${#net[@]} == 2 ]] || exit 1
    while :; do
      read -rp 'DNS ascendentes IPv4 (comas) / Upstream IPv4 DNS [1.1.1.1,1.0.0.1]: ' upstream || exit 1
      if upstream=$(python3 - "${upstream:-1.1.1.1,1.0.0.1}" "$vpn" "${net[0]}" <<'PYUP'
import ipaddress,sys
ips=[ipaddress.IPv4Address(x.strip()) for x in sys.argv[1].split(',')]; assert 1<=len(ips)<=4
assert all(not(i.is_unspecified or i.is_loopback or i.is_multicast or i.is_link_local or i in ipaddress.IPv4Network(sys.argv[2]) or i in ipaddress.IPv4Network(sys.argv[3])) for i in ips)
print(';'.join(map(str,ips)))
PYUP
); then break; fi
      echo 'DNS ascendentes inválidos / Invalid upstream DNS.'
    done
    echo 'Both architecture scans must pass. No new exceptions.'
    audit_dir=$(mktemp -d /root/networld-pihole-audit-XXXXXXXX)
    bash scripts/pihole-audit.sh "$audit_dir/reports" 8>&-
    image=$(cat "$audit_dir/reports/image.txt")
    [[ $(python3 scripts/pihole-ref.py) == "$image" ]] || { echo 'Manifest changed; no deployment'; exit 1; }
    docker pull "$image"
    docker run --rm -i --network none --entrypoint /bin/sh "$image" -s < pihole/verify-packages.sh 8>&-
    printf '\n=== Activación de Pi-hole / Pi-hole activation ===\n'
    printf 'Subred privada / Private subnet: %s\nPuerto local / Loopback admin port: %s\nDNS ascendentes / Upstream DNS: %s\n' "$subnet" "$port" "$upstream"
    echo 'La imagen ya ha superado la auditoría. Se actualizará la configuración de la VPN. Los servicios podrían reiniciarse brevemente; se conservarán usuarios, claves y datos existentes.'
    echo 'The image has passed the audit. VPN settings will be updated. Services may briefly restart; existing users, keys and data are retained.'
    read -rp 'Activar Pi-hole / Enable Pi-hole: type ENABLE: ' ans; [[ $ans == ENABLE ]] || exit 1
    base=$(sed -n 's/^COMPOSE_FILE=//p' .env); base=${base:-docker-compose.yml}
    [[ $base == docker-compose.yml || $base == docker-compose.yml:compose.local.yml || $base == docker-compose.yml:compose.manual.yml || $base == docker-compose.yml:compose.custom.yml || $base == docker-compose.yml:compose.external.yml ]] || exit 1
    saved=$(mktemp /root/nwv-pihole-env-XXXXXXXX); cp -p .env "$saved"
    password=$(python3 -c 'import secrets; print(secrets.token_urlsafe(32))')
    tmp=$(mktemp .env-pihole-XXXXXXXX)
    sed '/^COMPOSE_FILE=/d; /^NWV_PIHOLE_/d' .env > "$tmp"
    printf 'COMPOSE_FILE=%s:compose.pihole.yml\nNWV_PIHOLE_SUBNET=%s\nNWV_PIHOLE_TARGET=%s\nNWV_PIHOLE_ADMIN_PORT=%s\nNWV_PIHOLE_UPSTREAMS=%s\nNWV_PIHOLE_PASSWORD=%s\nNWV_PIHOLE_IMAGE=%s\n' "$base" "${net[0]}" "${net[1]}" "$port" "$upstream" "$password" "$image" >> "$tmp"
    agent_ip=$(python3 scripts/pihole-addresses.py "${net[0]}" "${net[1]}")
    printf 'NWV_PIHOLE_AGENT_IP=%s\n' "$agent_ip" >> "$tmp"
    mv "$tmp" .env
    recover() { trap - ERR; echo "Addon activation failed. Restoring core environment ($saved)." >&2; docker compose rm -sf pihole || true; cp -p "$saved" .env; docker compose up -d --no-build --wait || echo 'Core restart failed; inspect console' >&2; docker network rm networld-vpn_dns-addon >/dev/null 2>&1 || true; exit 1; }
    trap recover ERR
    docker compose config --quiet
    bash scripts/start-stack.sh --no-build --pull never --wait --wait-timeout 120 8>&-
    for i in {1..12}; do
      if timeout --kill-after=3s 15s docker compose exec -T --interactive=false panel python -c 'import app; s=app.call("pihole_status"); assert s["udp"] and s["tcp"]' </dev/null >/dev/null 2>&1 8>&-; then break; fi
      [[ $i != 12 ]] || false
      sleep 3
    done
    trap - ERR
    printf 'Pi-hole enabled. Admin: http://127.0.0.1:%s/admin/ via SSH forwarding.\nPassword: %s\nPrevious environment: %s\n' "$port" "$password" "$saved"
    ;;
  https-enable) bash scripts/pihole-https.sh enable ;;
  setup)
    # Explicit, idempotent completion of private HTTPS on existing deployments.
    is_enabled || { echo 'Pi-hole no instalado / not installed'; exit 1; }
    domain=$(sed -n 's/^NWV_PIHOLE_HTTPS_DOMAIN=//p' .env)
    [[ -n $domain ]] || { echo 'Activa HTTPS primero / Enable HTTPS first'; exit 1; }
    server=$(python3 - "$(sed -n 's/^VPN_NETWORK=//p' .env)" <<'PY2'
import ipaddress,sys
print(next(ipaddress.IPv4Network(sys.argv[1]).hosts()))
PY2
)
    python3 scripts/pihole-local-dns.py "$domain" "$server"
    bash scripts/pihole-ca-export.sh
    printf 'DNS: %s -> %s\nHTTPS: https://%s/admin/\n' "$domain" "$server" "$domain"
    echo 'CA pública en Administración → Pi-hole / Public CA under Administration → Pi-hole.'
    ;;
  first-admin)
    is_enabled && grep -q '^NWV_PIHOLE_HTTPS_DOMAIN=.' .env || exit 1
    [[ -f /var/lib/networld-vpn/exports/pihole-ca.crt ]] || { echo 'Run setup first / Ejecuta setup primero'; exit 1; }
    echo 'Opcional: crear un peer autorizado para administrar Pi-hole. Si se omite, podrá crearlo y autorizarlo más tarde desde el panel. No modifica peers existentes.'
    echo 'Optional: create an authorized Pi-hole administration peer. If skipped, create and authorize it later in the panel. Existing peers are unchanged.'
    read -rp 'Crear primer peer administrativo (solo si no existen peers) / Create first admin peer (only empty peer list)? [y/N]: ' ans
    [[ $ans == [yYsS] ]] || exit 0
    docker compose exec -T panel python app.py first-pihole-admin
    ;;
  https-disable) bash scripts/pihole-https.sh disable ;;
  ca) bash scripts/pihole-https.sh ca "${2:?absolute output path required}" ;;
  control-enable)
    is_enabled || { echo 'Pi-hole not enabled'; exit 1; }
    echo 'Se habilitará un socket local de systemd para cambiar únicamente la contraseña de Pi-hole desde el panel NETWORLD VPN. No se montará el socket Docker ni se abrirán puertos públicos.'
    echo 'A local systemd socket will allow only Pi-hole password changes from the NETWORLD VPN panel. No Docker socket mount or public port.'
    read -rp 'Habilitar control / Enable password-only control: type CONTROL: ' ans; [[ $ans == CONTROL ]] || exit 1
    # The container GID is numeric, but systemd resolves it via host NSS.
    if ! getent group 10001 >/dev/null; then
      if getent group networld-vpn-panel >/dev/null; then
        echo 'Group name already exists with another GID; inspect host groups.' >&2; exit 1
      fi
      groupadd --gid 10001 networld-vpn-panel || exit 1
    fi
    getent group 10001 >/dev/null || exit 1
    install -d -m 0750 -o root -g 10001 /var/lib/networld-vpn/pihole-control || exit 1
    install -m 0644 scripts/pihole-control.socket /etc/systemd/system/networld-vpn-pihole-control.socket || exit 1
    install -m 0644 scripts/pihole-control@.service /etc/systemd/system/networld-vpn-pihole-control@.service || exit 1
    systemctl daemon-reload || exit 1
    unit=networld-vpn-pihole-control.socket
    if systemctl is-failed --quiet "$unit" 8>&-; then
      systemctl reset-failed "$unit" 8>&- || exit 1
    fi
    if ! systemctl enable --now "$unit" 8>&- || ! systemctl is-active --quiet "$unit"; then
      echo 'Password control not active; inspect journalctl -u networld-vpn-pihole-control.socket' >&2; exit 1
    fi
    sock=/var/lib/networld-vpn/pihole-control/control.sock
    if [[ ! -S $sock || -L $sock || $(stat -c '%u:%g:%a' "$sock") != 0:10001:660 ]]; then
      echo 'Socket ownership or permissions not confirmed.' >&2; exit 1
    fi
    if ! timeout --kill-after=3s 15s docker compose exec -T --interactive=false panel python -c 'import os,stat; p="/run/nwv-pihole-control/control.sock"; assert os.getuid()==10001 and os.getgid()==10001 and stat.S_ISSOCK(os.stat(p).st_mode) and os.access(p,os.W_OK)' </dev/null 8>&-; then
      echo 'Socket active on host, but panel access not confirmed.' >&2; exit 1
    fi
    echo 'Password-only control enabled; no Docker socket mounted in the panel.'
    ;;
  control-disable)
    systemctl disable --now networld-vpn-pihole-control.socket
    echo 'Password-only control disabled.'
    ;;
  password)
    is_enabled || { echo 'Pi-hole not enabled'; exit 1; }
    read -rsp 'New Pi-hole admin password (12–128; letters, digits, _ @ # ! % + = . , : ? -): ' password; echo
    password_pattern='^[-A-Za-z0-9_@#!%+=.,:?]{12,128}$'
    [[ $password =~ $password_pattern ]] || { echo 'Invalid password'; exit 1; }
    read -rsp 'Repeat password: ' repeat; echo
    [[ $password == "$repeat" ]] || { echo 'Passwords do not match'; exit 1; }
    unset repeat
    echo 'Se cambiará la contraseña de administración de Pi-hole; el DNS podría interrumpirse brevemente. No se cambiarán las claves VPN ni los peers.'
    echo 'Change the Pi-hole admin password; DNS may briefly be interrupted. VPN keys and peers are unchanged.'
    read -rp 'Confirmar cambio / Confirm change: type PASSWORD: ' ans; [[ $ans == PASSWORD ]] || exit 1
    saved=$(mktemp /root/nwv-pihole-env-XXXXXXXX); cp -p .env "$saved"
    tmp=$(mktemp .env-pihole-XXXXXXXX)
    sed '/^NWV_PIHOLE_PASSWORD=/d' .env > "$tmp"
    printf "NWV_PIHOLE_PASSWORD='%s'\n" "$password" >> "$tmp"
    unset password
    mv "$tmp" .env
    recover_password() { trap - ERR; cp -p "$saved" .env; docker compose up -d --no-deps --no-build --force-recreate --wait pihole || echo 'Restore failed; inspect Pi-hole' >&2; echo "Password change failed; original environment restored from $saved" >&2; exit 1; }
    trap recover_password ERR
    docker compose config --quiet
    docker compose up -d --no-deps --no-build --force-recreate --wait --wait-timeout 120 pihole
    for i in {1..12}; do
      if timeout --kill-after=3s 15s docker compose exec -T --interactive=false panel python -c 'import app; s=app.call("pihole_status"); assert s["udp"] and s["tcp"]' </dev/null >/dev/null 2>&1 8>&-; then break; fi
      [[ $i != 12 ]] || false
      sleep 3
    done
    trap - ERR
    rm -f "$saved"
    echo 'Pi-hole password updated; confirm login through SSH forwarding.'
    ;;
  disable)
    is_enabled || { echo 'Not enabled'; exit 0; }
    # Never silently invalidate an exported DNS preference. Reimport clients first.
    docker compose exec -T panel python -c 'import model as m; c=m.db(); assert c.execute("SELECT COUNT(*) FROM peers WHERE dns_mode=\x27pihole\x27").fetchone()[0]==0, "Migrate peers first"'
    echo 'Se desactivará Pi-hole; los clientes que lo usan como DNS deben reconfigurarse antes. El volumen de datos de Pi-hole se conserva. Compruebe el respaldo.'
    echo 'Pi-hole will be disabled; reconfigure clients using it as DNS first. The Pi-hole data volume is retained. Verify the backup.'
    read -rp 'Confirmar desactivación / Confirm disable: type DISABLE: ' ans; [[ $ans == DISABLE ]] || exit 1
    saved=$(mktemp /root/nwv-pihole-env-XXXXXXXX); cp -p .env "$saved"
    if systemctl is-active --quiet networld-vpn-pihole-control.socket; then systemctl disable --now networld-vpn-pihole-control.socket; fi
    docker compose rm -sf pihole
    tmp=$(mktemp .env-pihole-XXXXXXXX); sed '/^NWV_PIHOLE_/d; s/:compose\.pihole-https\.yml:compose\.pihole\.yml$//; s/:compose\.pihole\.yml$//' .env > "$tmp"; mv "$tmp" .env
    if ! docker compose up -d --no-build --wait; then cp -p "$saved" .env; docker compose up -d --no-build --wait || true; exit 1; fi
    rm -f /var/lib/networld-vpn/exports/pihole-ca.crt
    docker network rm networld-vpn_dns-addon >/dev/null 2>&1 || true
    echo "Disabled; Pi-hole data volume retained. Old environment saved at $saved (confidential)."
    ;;
  *) echo 'Usage: pihole.sh enable|status|password|disable|https-enable|https-disable|setup|first-admin|ca|control-enable|control-disable'; exit 1;;
esac
