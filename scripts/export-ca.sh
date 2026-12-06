#!/usr/bin/env bash
# Export only the public CA certificate, never the signing key.
set -Eeuo pipefail
umask 077
cd /opt/networld-vpn
[[ $EUID == 0 ]] && grep -qx 'NWV_TLS_MODE=local' .env || exit 1
install -d -m 0755 tls-trust
tmp=$(mktemp tls-trust/.root.XXXXXX); trap 'rm -f -- "$tmp"' EXIT
for i in {1..20}; do
  if docker compose exec -T caddy cat /data/caddy/pki/authorities/local/root.crt > "$tmp" 2>/dev/null && openssl x509 -in "$tmp" -noout >/dev/null 2>&1; then
    chmod 0644 "$tmp"; mv "$tmp" tls-trust/root.crt
    openssl x509 -in tls-trust/root.crt -noout -subject -fingerprint -sha256
    echo 'Public CA: /opt/networld-vpn/tls-trust/root.crt (verify fingerprint out of band)'; exit 0
  fi
  sleep 1
done
echo 'CA not available; check Caddy logs and rerun export-ca.sh'; exit 1
