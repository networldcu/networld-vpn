#!/usr/bin/env bash
set -Eeuo pipefail
umask 077
NWV_VERSION=0.7.0-beta.4
DEST=/opt/networld-vpn
SRC=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
[[ $EUID == 0 ]] || { echo 'Ejecutar como root / Run as root'; exit 1; }
. /etc/os-release
[[ ${ID:-} == ubuntu && ( ${VERSION_ID:-} == 24.04 || ${VERSION_ID:-} == 26.04 ) ]] || { echo 'Ubuntu 24.04 / 26.04 LTS requerido / required'; exit 1; }
[[ ! -e $DEST ]] || { echo "$DEST ya existe; no se sobrescribe / already exists; not overwritten"; exit 1; }
[[ -f $SRC/docker-compose.yml ]] || { echo 'Usa el kit completo / Use the complete kit'; exit 1; }
missing=()
for pair in python3:python3 curl:curl ss:iproute2 ip:iproute2 openssl:openssl gpg:gnupg modprobe:kmod flock:util-linux; do
  command -v "${pair%%:*}" >/dev/null || missing+=("${pair#*:}")
done
if ((${#missing[@]})); then
  read -rp 'Install required packages / Instalar dependencias? [y/N]: ' ans; [[ $ans == [yYsS] ]] || exit 1
  apt-get update; apt-get install --no-remove -y "${missing[@]}"
fi
read -rp 'Dominio del panel / Panel FQDN (vpn.example.org): ' PANEL_DOMAIN
read -rp "Endpoint WireGuard [$PANEL_DOMAIN]: " VPN_ENDPOINT; VPN_ENDPOINT=${VPN_ENDPOINT:-$PANEL_DOMAIN}
read -rp 'Puerto UDP / UDP port [51820]: ' VPN_PORT; VPN_PORT=${VPN_PORT:-51820}
read -rp 'Red IPv4 VPN / VPN IPv4 network [10.66.66.0/24]: ' VPN_NETWORK; VPN_NETWORK=${VPN_NETWORK:-10.66.66.0/24}
read -rp 'DNS IPv4 [1.1.1.1]: ' VPN_DNS; VPN_DNS=${VPN_DNS:-1.1.1.1}
read -rp 'Idioma / Language [es/en] (es): ' DEFAULT_LANG; DEFAULT_LANG=${DEFAULT_LANG:-es}
echo 'HTTPS modes: caddy (public ACME 80/443), local (private CA), custom (own PEM), external (existing proxy).'
DEFAULT_PROXY=caddy
if ss -H -ltn 'sport = :80' | grep -q . || ss -H -ltn 'sport = :443' | grep -q .; then
  DEFAULT_PROXY=local; echo 'TCP 80/443 occupied: alternate HTTPS recommended.'
fi
read -rp "Proxy [caddy/local/custom/external] ($DEFAULT_PROXY): " PROXY; PROXY=${PROXY:-$DEFAULT_PROXY}
PANEL_LOCAL_PORT=18080; PANEL_HTTPS_PORT=443; PANEL_ALLOWED_CIDRS='0.0.0.0/0 ::/0'; CERT_FILE=; KEY_FILE=; CA_FILE=
case "$PROXY" in
  external) read -rp 'Puerto HTTP local / Local HTTP port [18080]: ' PANEL_LOCAL_PORT; PANEL_LOCAL_PORT=${PANEL_LOCAL_PORT:-18080}
    read -rp 'Puerto HTTPS público / Public HTTPS port [443]: ' PANEL_HTTPS_PORT; PANEL_HTTPS_PORT=${PANEL_HTTPS_PORT:-443} ;;
  local|custom) read -rp 'HTTPS port [8443]: ' PANEL_HTTPS_PORT; PANEL_HTTPS_PORT=${PANEL_HTTPS_PORT:-8443} ;;
  caddy) ;;
  *) echo 'Invalid mode'; exit 1 ;;
esac
if [[ $PROXY != external ]]; then
  read -rp 'IP/CIDR administrativas (espacios; vacío = todas) / Allowed admin IP/CIDR: ' allow
  PANEL_ALLOWED_CIDRS=${allow:-$PANEL_ALLOWED_CIDRS}
fi
if [[ $PROXY == local || $PROXY == custom ]]; then
  command -v openssl >/dev/null || { echo "Install openssl first"; exit 1; }
fi
if [[ $PROXY == custom ]]; then
  read -rp 'Ruta cadena PEM / Full certificate chain PEM path: ' CERT_FILE
  read -rp 'Ruta clave PEM sin cifrar / Unencrypted private key PEM path: ' KEY_FILE
  read -rp 'CA privada opcional (vacío = sistema) / Optional private CA root PEM: ' CA_FILE
  command -v openssl >/dev/null || exit 1
  [[ -f $CERT_FILE && -f $KEY_FILE ]] || exit 1
  openssl x509 -in "$CERT_FILE" -noout -checkhost "$PANEL_DOMAIN" | grep -Fq 'does match certificate'
  openssl x509 -in "$CERT_FILE" -noout -checkend 0
  [[ $(openssl x509 -in "$CERT_FILE" -pubkey -noout) == "$(openssl pkey -in "$KEY_FILE" -passin pass: -pubout)" ]] || { echo 'Key mismatch'; exit 1; }
  if [[ -n $CA_FILE ]]; then openssl x509 -in "$CA_FILE" -noout; fi
fi
export PANEL_DOMAIN VPN_ENDPOINT VPN_PORT VPN_NETWORK VPN_DNS DEFAULT_LANG PROXY PANEL_LOCAL_PORT PANEL_HTTPS_PORT PANEL_ALLOWED_CIDRS
python3 - <<'PY'
import ipaddress,os,re,subprocess,json,sys
v=os.environ
fqdn=r'(?=.{1,253}$)(?:[a-zA-Z0-9](?:[a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?\.)+[a-zA-Z](?:[a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?'
if not re.fullmatch(fqdn,v['PANEL_DOMAIN']): sys.exit('Invalid panel FQDN')
try: ipaddress.IPv4Address(v['VPN_ENDPOINT'])
except ValueError:
    if not re.fullmatch(fqdn,v['VPN_ENDPOINT']): sys.exit('Invalid VPN endpoint')
for k in ('VPN_PORT','PANEL_LOCAL_PORT','PANEL_HTTPS_PORT'):
    if not re.fullmatch(r"[1-9][0-9]{0,4}",v[k]) or not (443 if k=='PANEL_HTTPS_PORT' else 1024)<=int(v[k])<=65535: sys.exit('Invalid port (1024–65535)')
n=ipaddress.IPv4Network(v['VPN_NETWORK'])
if not 20<=n.prefixlen<=29 or not any(n.subnet_of(ipaddress.IPv4Network(x)) for x in ('10.0.0.0/8','172.16.0.0/12','192.168.0.0/16')): sys.exit('Use RFC1918 IPv4 /20–/29')
for p in v['VPN_DNS'].split(','): ipaddress.IPv4Address(p.strip())
if v['DEFAULT_LANG'] not in ('es','en') or v['PROXY'] not in ('caddy','local','custom','external'): sys.exit('Invalid language or proxy')
for x in v['PANEL_ALLOWED_CIDRS'].split(): ipaddress.ip_network(x,strict=False)
if v['PROXY'] in ('local','custom') and int(v['PANEL_HTTPS_PORT'])<1024: sys.exit('Alternate HTTPS port must be >=1024')
# Check non-default routes of the host for common collisions; remote networks still require review.
try:
    for r in json.loads(subprocess.check_output(['ip','-j','-4','route','show'],text=True)):
        dest=r.get('dst','default')
        if dest!='default' and n.overlaps(ipaddress.IPv4Network(dest,strict=False)): sys.exit('VPN network overlaps host route: '+dest)
except (OSError,ValueError): sys.exit('Cannot inspect host IPv4 routes')
PY
if command -v docker >/dev/null; then
  bash "$SRC/scripts/ensure-compose.sh"
else
  echo 'Docker Engine + Compose no encontrados / not found.'
  echo 'https://docs.docker.com/engine/install/ubuntu/'
  read -rp 'Instalar desde repositorio oficial Docker? / Install from official Docker repo? [y/N]: ' ans
  [[ $ans == [yYsS] ]] || exit 1
  apt-get update; apt-get install -y ca-certificates curl
  install -m 0755 -d /etc/apt/keyrings
  curl --fail --silent --show-error --location https://download.docker.com/linux/ubuntu/gpg -o /etc/apt/keyrings/docker.asc
  chmod a+r /etc/apt/keyrings/docker.asc
  printf 'Types: deb\nURIs: https://download.docker.com/linux/ubuntu\nSuites: %s\nComponents: stable\nArchitectures: %s\nSigned-By: /etc/apt/keyrings/docker.asc\n' "$VERSION_CODENAME" "$(dpkg --print-architecture)" > /etc/apt/sources.list.d/docker.sources
  apt-get update; apt-get install --no-remove -y docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin
fi
docker info >/dev/null
if [[ $PROXY == local || $PROXY == custom ]]; then
  docker compose version --short | python3 -c 'import re,sys; m=re.search(r"(\d+)\.(\d+)\.(\d+)",sys.stdin.read()); sys.exit(0 if m and tuple(map(int,m.groups()))>=(2,24,4) else 1)' || { echo 'Compose >= 2.24.4 required for alternate TLS'; exit 1; }
fi
if [[ -n $(docker ps -a --filter label=com.docker.compose.project=networld-vpn -q) || -n $(docker volume ls --filter label=com.docker.compose.project=networld-vpn -q) || -n $(docker network ls --filter label=com.docker.compose.project=networld-vpn -q) ]]; then echo 'Existing NETWORLD VPN resources; stop and review'; exit 1; fi
python3 "$SRC/scripts/preflight.py"
printf 'Mode: %s | HTTPS: %s | WireGuard UDP: %s | VPN network: %s\n' "$PROXY" "$PANEL_HTTPS_PORT" "$VPN_PORT" "$VPN_NETWORK"
echo 'No changes to other Docker projects are planned. Review remote routes and provider firewall yourself.'
read -rp 'Escribe / Type INSTALL: ' answer
[[ $answer == INSTALL ]] || exit 1
modprobe wireguard || { echo 'Kernel WireGuard unavailable'; exit 1; }
install -d -m 0700 "$DEST"
trap 'echo "Instalación incompleta / incomplete. Inspect $DEST and docs; no data removed." >&2' ERR
cp -a "$SRC"/. "$DEST"/
cd "$DEST"
cat > .env <<ENV
PANEL_DOMAIN=$PANEL_DOMAIN
VPN_ENDPOINT=$VPN_ENDPOINT
VPN_PORT=$VPN_PORT
VPN_NETWORK=$VPN_NETWORK
VPN_DNS=$VPN_DNS
DEFAULT_LANG=$DEFAULT_LANG
PANEL_LOCAL_PORT=$PANEL_LOCAL_PORT
PANEL_HTTPS_PORT=$PANEL_HTTPS_PORT
NWV_TLS_MODE=$PROXY
PANEL_ALLOWED_CIDRS=$PANEL_ALLOWED_CIDRS
ENV
if [[ $PROXY == external ]]; then
  echo COMPOSE_FILE=docker-compose.yml:compose.external.yml >> .env
else
  echo COMPOSE_PROFILES=caddy >> .env
  if [[ $PROXY != caddy ]]; then
    printf 'COMPOSE_FILE=docker-compose.yml:compose.%s.yml\n' "$PROXY" >> .env
    install -d -m 0755 tls-trust
  fi
fi
if [[ $PROXY == custom ]]; then
  install -d -m 0700 tls-private
  install -m 0600 "$CERT_FILE" tls-private/fullchain.pem
  install -m 0600 "$KEY_FILE" tls-private/key.pem
  if [[ -n $CA_FILE ]]; then install -m 0644 "$CA_FILE" tls-trust/root.crt; fi
fi
printf 'NWV_HOST_ZONE=%s\n' "$(bash scripts/host-zone.sh)" >> .env
chmod 600 .env
install -d -m 0750 -o root -g 10001 /var/lib/networld-vpn/exports
docker compose config --quiet
bash scripts/prepare-images.sh
docker compose up -d --wait agent
docker compose run --rm --no-deps panel python app.py create-admin
docker compose up -d --wait
if [[ $PROXY == local ]]; then bash scripts/export-ca.sh; fi
docker compose ps
URL="https://$PANEL_DOMAIN"; [[ $PANEL_HTTPS_PORT == 443 ]] || URL+=":$PANEL_HTTPS_PORT"
printf '\nNETWORLD VPN %s\n%s\n' "$NWV_VERSION" "$URL"
if [[ $PROXY == external ]]; then printf 'Configure external HTTPS proxy -> 127.0.0.1:%s (preserve Host)\n' "$PANEL_LOCAL_PORT"; fi
echo 'Containers deployed; HTTPS and client connectivity are not yet confirmed.'
command -v curl >/dev/null && bash scripts/verify.sh || true
if [[ -t 0 ]]; then
  read -rp '¿Instalar Pi-hole opcional? / Install optional Pi-hole addon now? [y/N]: ' addon
  if [[ $addon == [yYsS] ]]; then
    if bash scripts/pihole.sh enable; then
      read -rp '¿HTTPS privado para Pi-hole? / Enable private HTTPS for Pi-hole? [y/N]: ' private
      if [[ $private == [yYsS] ]]; then
        if bash scripts/pihole.sh https-enable; then
          bash scripts/pihole.sh first-admin || echo 'Peer no confirmado; revisar Peers / Admin peer not confirmed; inspect Peers.' >&2
        else echo 'HTTPS/DNS/CA no confirmado; SSH disponible / Private setup not confirmed; SSH access retained.' >&2; fi
      fi
      read -rp '¿Cambiar contraseña Pi-hole desde el panel? / Enable password-only panel control? [y/N]: ' control
      if [[ $control == [yYsS] ]]; then bash scripts/pihole.sh control-enable || echo 'Password control not confirmed; console available.' >&2; fi
    else echo 'Pi-hole not confirmed. Core installation retained; see docs/PIHOLE.md.' >&2; fi
  fi
fi

# Summary contains only URLs, never portal credentials or private keys.
printf '\nNETWORLD VPN %s · %s\nPanel: %s\n' "$NWV_VERSION" "$(cat REVISION)" "$URL"
if grep -q '^COMPOSE_FILE=.*:compose\.pihole\.yml$' .env; then
  domain=$(sed -n 's/^NWV_PIHOLE_HTTPS_DOMAIN=//p' .env)
  if [[ -n $domain ]]; then
    printf 'Pi-hole (VPN): https://%s/admin/\n' "$domain"
    if [[ -f /var/lib/networld-vpn/exports/pihole-ca.crt ]]; then
      openssl x509 -in /var/lib/networld-vpn/exports/pihole-ca.crt -noout -fingerprint -sha256
      printf 'CA: %s/services/pihole\n' "$URL"
    else echo 'CA no confirmada / CA not confirmed'; fi
    echo 'Descarga el peer y verifica/importa la CA en tu dispositivo / Download the peer and verify/import the CA on your device.'
  else echo 'Pi-hole: acceso SSH local / local SSH access'; fi
fi
