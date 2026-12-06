#!/usr/bin/env bash
# Called by pihole.sh while the shared maintenance lock is held.
set -Eeuo pipefail
docker() { command docker "$@" 8>&-; }
umask 077
[[ $EUID == 0 && $PWD == /opt/networld-vpn ]] || exit 1
grep -q '^COMPOSE_FILE=.*:compose\.pihole\.yml$' .env || { echo 'Pi-hole not enabled'; exit 1; }
case ${1:-} in
  enable)
    ! grep -q '^NWV_PIHOLE_HTTPS_DOMAIN=.' .env || { echo 'Already enabled; disable before changing the domain'; exit 1; }
    command -v openssl >/dev/null && command -v curl >/dev/null || { echo 'openssl and curl required'; exit 1; }
    read -rp 'Dominio privado / Private administrative FQDN (dns.example.com): ' domain
    domain=$(python3 - "$domain" <<'PY'
import re,sys
v=sys.argv[1].strip().lower()
if not re.fullmatch(r'(?=.{1,253}$)(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?',v): sys.exit('Invalid FQDN')
print(v)
PY
)
    [[ $domain != "$(sed -n 's/^PANEL_DOMAIN=//p' .env)" ]] || { echo 'Use a separate domain'; exit 1; }
    server=$(python3 - "$(sed -n 's/^VPN_NETWORK=//p' .env)" <<'PY'
import ipaddress,sys
print(next(ipaddress.IPv4Network(sys.argv[1]).hosts()))
PY
)
    target=$(sed -n 's/^NWV_PIHOLE_TARGET=//p' .env)
    python3 - "$target" <<'PY'
import ipaddress,sys
ipaddress.IPv4Address(sys.argv[1])
PY
    printf '\n=== HTTPS privado de Pi-hole / Pi-hole private HTTPS ===\nDominio / Domain: %s\nIP VPN / VPN gateway: %s\n' "$domain" "$server"
    echo 'Se generará una CA privada y un certificado, y se configurará el DNS local. Solo los peers autorizados podrán acceder por la VPN. No se abrirán puertos públicos.'
    echo 'Se conservarán usuarios, claves y datos existentes. Puede haber un breve corte VPN/DNS. Verifique e importe la CA en los dispositivos autorizados.'
    echo 'A private CA and certificate will be generated and local DNS configured. Only authorized VPN peers can access it. No public port is opened.'
    echo 'Existing users, keys and data are retained. VPN/DNS may briefly be interrupted. Verify and import the CA on authorized devices.'
    read -rp 'Activar HTTPS privado / Enable private HTTPS: type HTTPS: ' ans; [[ $ans == HTTPS ]] || exit 1
    tmp=$(mktemp -d); trap 'rm -rf -- "$tmp"' EXIT
    # Generate a dedicated CA and a domain-only leaf; discard CA private key.
    openssl req -new -x509 -newkey rsa:3072 -nodes -sha256 -days 365 -subj '/CN=NETWORLD VPN Pi-hole private CA' -addext 'basicConstraints=critical,CA:TRUE,pathlen:0' -addext 'keyUsage=critical,keyCertSign,cRLSign' -keyout "$tmp/ca.key" -out "$tmp/ca.crt" >/dev/null 2>&1
    openssl req -new -newkey rsa:2048 -nodes -sha256 -subj "/CN=$domain" -keyout "$tmp/leaf.key" -out "$tmp/leaf.csr" >/dev/null 2>&1
    printf 'subjectAltName=DNS:%s\nbasicConstraints=critical,CA:FALSE\nkeyUsage=critical,digitalSignature,keyEncipherment\nextendedKeyUsage=serverAuth\n' "$domain" > "$tmp/ext"
    openssl x509 -req -in "$tmp/leaf.csr" -CA "$tmp/ca.crt" -CAkey "$tmp/ca.key" -CAcreateserial -days 365 -sha256 -extfile "$tmp/ext" -out "$tmp/leaf.crt" >/dev/null 2>&1
    openssl verify -CAfile "$tmp/ca.crt" -verify_hostname "$domain" "$tmp/leaf.crt"
    rm -f "$tmp/ca.key"
    cat "$tmp/leaf.crt" "$tmp/leaf.key" | docker compose exec -T -u 0 pihole sh -ec 'umask 077; f=$(mktemp /etc/pihole/.nwv-admin-XXXXXX); cat > "$f"; chown pihole:pihole "$f"; chmod 600 "$f"; mv -f "$f" /etc/pihole/nwv-admin.pem'
    docker compose exec -T -u 0 pihole sh -ec 'umask 077; f=$(mktemp /etc/pihole/.nwv-ca-XXXXXX); cat > "$f"; chmod 644 "$f"; mv -f "$f" /etc/pihole/nwv-admin-ca.crt' < "$tmp/ca.crt"
    saved=$(mktemp /root/nwv-pihole-env-XXXXXXXX); cp -p .env "$saved"
    envtmp=$(mktemp .env-pihole-XXXXXXXX)
    sed '/^NWV_PIHOLE_HTTPS_DOMAIN=/d; /^NWV_PIHOLE_WEB_PORTS=/d; /^NWV_PIHOLE_TLS_CERT=/d; /^NWV_PIHOLE_TLS_VALIDITY=/d; s/:compose\.pihole\.yml$/:compose.pihole-https.yml:compose.pihole.yml/' .env > "$envtmp"
    printf 'NWV_PIHOLE_HTTPS_DOMAIN=%s\nNWV_PIHOLE_WEB_PORTS=80,443s\n' "$domain" >> "$envtmp"
    mv "$envtmp" .env
    recover() { trap - ERR; cp -p "$saved" .env; docker compose up -d --no-build --wait --wait-timeout 120 || echo 'Recovery failed; inspect console' >&2; echo 'Private HTTPS activation failed; previous environment restored.' >&2; exit 1; }
    trap recover ERR
    docker compose config --quiet
    docker compose up -d --no-build --wait --wait-timeout 120
    # Host bridge check validates the exact certificate and FTL HTTP response; no insecure TLS bypass.
    curl --noproxy '*' --proto '=https' --connect-timeout 5 --max-time 15 --fail --silent --show-error --cacert "$tmp/ca.crt" --resolve "$domain:443:$target" "https://$domain/admin/" >/dev/null
    docker compose exec -T panel python -c 'import app; s=app.call("pihole_status"); assert s["udp"] and s["tcp"]'
    trap - ERR
    rm -f "$saved"
    if ! python3 scripts/pihole-local-dns.py "$domain" "$server" || ! bash scripts/pihole-ca-export.sh; then
      echo 'HTTPS activo; DNS/CA no confirmado. Ejecuta pihole.sh setup / HTTPS enabled; DNS/CA incomplete. Run pihole.sh setup.' >&2
      exit 1
    fi
    printf 'Private HTTPS: https://%s/admin/\nAuthorize administrative peers in the VPN panel. Local DNS: %s -> %s.\nExport CA: bash scripts/pihole.sh ca /root/pihole-ca.crt\n' "$domain" "$domain" "$server"
    ;;
  disable)
    grep -q '^NWV_PIHOLE_HTTPS_DOMAIN=.' .env || { echo 'Not enabled'; exit 0; }
    echo 'Se desactivará HTTPS privado de Pi-hole; se conserva la administración local por SSH y los datos. VPN/DNS podrían interrumpirse brevemente.'
    echo 'Private Pi-hole HTTPS will be disabled; local SSH administration and data are retained. VPN/DNS may briefly be interrupted.'
    read -rp 'Desactivar HTTPS privado / Disable private HTTPS: type DISABLE: ' ans; [[ $ans == DISABLE ]] || exit 1
    saved=$(mktemp /root/nwv-pihole-env-XXXXXXXX); cp -p .env "$saved"
    tmp=$(mktemp .env-pihole-XXXXXXXX); sed '/^NWV_PIHOLE_HTTPS_DOMAIN=/d; /^NWV_PIHOLE_WEB_PORTS=/d; /^NWV_PIHOLE_TLS_CERT=/d; /^NWV_PIHOLE_TLS_VALIDITY=/d; s/:compose\.pihole-https\.yml:compose\.pihole\.yml$/:compose.pihole.yml/' .env > "$tmp"; mv "$tmp" .env
    if ! docker compose up -d --no-build --wait --wait-timeout 120; then cp -p "$saved" .env; docker compose up -d --no-build --wait || true; exit 1; fi
    rm -f /var/lib/networld-vpn/exports/pihole-ca.crt
    rm -f "$saved"; echo 'Private HTTPS disabled; SSH administration retained.'
    ;;
  ca)
    grep -q '^NWV_PIHOLE_HTTPS_DOMAIN=.' .env || exit 1
    out=${2:?absolute new output path required}; [[ $out == /* && ! -e $out ]] || exit 1
    tmp=$(mktemp); trap 'rm -f -- "$tmp"' EXIT
    docker compose exec -T -u 0 pihole cat /etc/pihole/nwv-admin-ca.crt > "$tmp"
    openssl x509 -in "$tmp" -noout -fingerprint -sha256 -dates
    (set -o noclobber; cat "$tmp" > "$out")
    printf 'Public CA exported: %s\n' "$out"
    ;;
  *) exit 1;;
esac
