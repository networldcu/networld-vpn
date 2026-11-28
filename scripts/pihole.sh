#!/usr/bin/env bash
set -Eeuo pipefail
umask 077
[[ $EUID == 0 ]] || { echo 'Run as root'; exit 1; }
cd /opt/networld-vpn
exec 8>/run/lock/networld-vpn-maintenance.lock
flock -n 8 || { echo 'Maintenance already running'; exit 1; }
[[ -f compose.pihole.yml && -f .env ]] || exit 1
# Avoid ambient overrides of Compose paths/settings; use deployment .env only.
unset COMPOSE_FILE NWV_PIHOLE_IMAGE NWV_PIHOLE_SUBNET NWV_PIHOLE_TARGET NWV_PIHOLE_PASSWORD NWV_PIHOLE_ADMIN_PORT NWV_PIHOLE_UPSTREAMS
is_enabled() { grep -q '^COMPOSE_FILE=.*:compose\.pihole\.yml$' .env; }
case ${1:-status} in
  status)
    if ! is_enabled; then echo 'Pi-hole not installed'; exit 0; fi
    docker compose ps pihole
    docker compose exec -T panel python -c 'import app; print(app.call("pihole_status"))'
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
    read -rp 'Private addon subnet (e.g. 172.31.254.0/29): ' subnet
    read -rp 'Local admin TCP port [18081]: ' port; port=${port:-18081}
    vpn=$(sed -n 's/^VPN_NETWORK=//p' .env)
    result=$(python3 scripts/pihole-network.py "$subnet" "$vpn" "$port")
    mapfile -t net <<< "$result"; [[ ${#net[@]} == 2 ]] || exit 1
    read -rp 'Upstream IPv4 DNS (comma-separated) [1.1.1.1,1.0.0.1]: ' upstream
    upstream=$(python3 - "${upstream:-1.1.1.1,1.0.0.1}" "$vpn" "${net[0]}" <<'PY'
import ipaddress,sys
ips=[ipaddress.IPv4Address(x.strip()) for x in sys.argv[1].split(',')]; assert 1<=len(ips)<=4
assert all(not(i.is_unspecified or i.is_loopback or i.is_multicast or i.is_link_local or i in ipaddress.IPv4Network(sys.argv[2]) or i in ipaddress.IPv4Network(sys.argv[3])) for i in ips)
print(';'.join(map(str,ips)))
PY
)
    echo 'Both architecture scans must pass. No new exceptions.'
    bash scripts/pihole-audit.sh "/root/networld-pihole-audit-$(date -u +%Y%m%dT%H%M%SZ)"
    image=$(python3 scripts/pihole-ref.py)
    docker pull "$image"
    read -rp 'Brief maintenance window. Type ENABLE: ' ans; [[ $ans == ENABLE ]] || exit 1
    base=$(sed -n 's/^COMPOSE_FILE=//p' .env); base=${base:-docker-compose.yml}
    [[ $base == docker-compose.yml || $base == docker-compose.yml:compose.local.yml || $base == docker-compose.yml:compose.custom.yml || $base == docker-compose.yml:compose.external.yml ]] || exit 1
    saved=$(mktemp /root/nwv-pihole-env-XXXXXXXX); cp -p .env "$saved"
    password=$(python3 -c 'import secrets; print(secrets.token_urlsafe(32))')
    tmp=$(mktemp .env-pihole-XXXXXXXX)
    sed '/^COMPOSE_FILE=/d; /^NWV_PIHOLE_/d' .env > "$tmp"
    printf 'COMPOSE_FILE=%s:compose.pihole.yml\nNWV_PIHOLE_SUBNET=%s\nNWV_PIHOLE_TARGET=%s\nNWV_PIHOLE_ADMIN_PORT=%s\nNWV_PIHOLE_UPSTREAMS=%s\nNWV_PIHOLE_PASSWORD=%s\nNWV_PIHOLE_IMAGE=%s\n' "$base" "${net[0]}" "${net[1]}" "$port" "$upstream" "$password" "$image" >> "$tmp"
    mv "$tmp" .env
    recover() { trap - ERR; echo "Addon activation failed. Restoring core environment ($saved)." >&2; docker compose rm -sf pihole || true; cp -p "$saved" .env; docker compose up -d --no-build --wait || echo 'Core restart failed; inspect console' >&2; docker network rm networld-vpn_dns-addon >/dev/null 2>&1 || true; exit 1; }
    trap recover ERR
    docker compose config --quiet
    docker compose up -d --no-build --wait --wait-timeout 120
    for i in {1..12}; do
      if docker compose exec -T panel python -c 'import app; s=app.call("pihole_status"); assert s["udp"] and s["tcp"]' >/dev/null 2>&1; then break; fi
      [[ $i != 12 ]] || false
      sleep 3
    done
    trap - ERR
    printf 'Pi-hole enabled. Admin: http://127.0.0.1:%s/admin/ via SSH forwarding.\nPassword: %s\nPrevious environment: %s\n' "$port" "$password" "$saved"
    ;;
  disable)
    is_enabled || { echo 'Not enabled'; exit 0; }
    # Never silently invalidate an exported DNS preference. Reimport clients first.
    docker compose exec -T panel python -c 'import model as m; c=m.db(); assert c.execute("SELECT COUNT(*) FROM peers WHERE dns_mode=\x27pihole\x27").fetchone()[0]==0, "Migrate peers first"'
    read -rp 'Confirm all affected clients were reconfigured and backup exists. Type DISABLE: ' ans; [[ $ans == DISABLE ]] || exit 1
    saved=$(mktemp /root/nwv-pihole-env-XXXXXXXX); cp -p .env "$saved"
    docker compose rm -sf pihole
    tmp=$(mktemp .env-pihole-XXXXXXXX); sed '/^NWV_PIHOLE_/d; s/:compose\.pihole\.yml$//' .env > "$tmp"; mv "$tmp" .env
    if ! docker compose up -d --no-build --wait; then cp -p "$saved" .env; docker compose up -d --no-build --wait || true; exit 1; fi
    docker network rm networld-vpn_dns-addon >/dev/null 2>&1 || true
    echo "Disabled; Pi-hole data volume retained. Old environment saved at $saved (confidential)."
    ;;
  *) echo 'Usage: pihole.sh enable|status|disable'; exit 1;;
esac
