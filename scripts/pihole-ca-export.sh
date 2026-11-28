#!/usr/bin/env bash
# Called from maintenance scripts while lock is held; exports ONLY the public CA.
set -Eeuo pipefail
umask 077
[[ $EUID == 0 && $PWD == /opt/networld-vpn ]] || exit 1
exportdir=/var/lib/networld-vpn/exports
install -d -m 0750 -o root -g 10001 "$exportdir"
rm -f "$exportdir/pihole-ca.crt"
domain=$(sed -n 's/^NWV_PIHOLE_HTTPS_DOMAIN=//p' .env)
[[ -n $domain ]] || exit 0
target=$(sed -n 's/^NWV_PIHOLE_TARGET=//p' .env)
python3 - "$domain" "$target" <<'PY2'
import ipaddress,re,sys
assert re.fullmatch(r'(?=.{1,253}$)(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?',sys.argv[1])
ipaddress.IPv4Address(sys.argv[2])
PY2
tmp=$(mktemp "$exportdir/.pihole-ca-XXXXXXXX"); trap 'rm -f "$tmp"' EXIT
docker compose exec -T -u 0 pihole cat /etc/pihole/nwv-admin-ca.crt > "$tmp"
[[ $(grep -c '^-----BEGIN CERTIFICATE-----$' "$tmp") == 1 && $(grep -c '^-----END CERTIFICATE-----$' "$tmp") == 1 ]]
! grep -q 'PRIVATE KEY' "$tmp"
openssl x509 -in "$tmp" -noout -checkend 0
openssl x509 -in "$tmp" -noout -ext basicConstraints | grep -q 'CA:TRUE'
curl --noproxy '*' --proto '=https' --connect-timeout 5 --max-time 15 --fail --silent --show-error --cacert "$tmp" --resolve "$domain:443:$target" "https://$domain/admin/" >/dev/null
chown root:10001 "$tmp"; chmod 0640 "$tmp"; mv -f "$tmp" "$exportdir/pihole-ca.crt"
openssl x509 -in "$exportdir/pihole-ca.crt" -noout -fingerprint -sha256
