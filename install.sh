#!/usr/bin/env bash
set -Eeuo pipefail
umask 077
NWV_VERSION=0.5.0-beta.1
DEST=/opt/networld-vpn
SRC=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
[[ $EUID == 0 ]] || { echo 'Ejecutar como root / Run as root'; exit 1; }
. /etc/os-release
[[ ${ID:-} == ubuntu && ( ${VERSION_ID:-} == 24.04 || ${VERSION_ID:-} == 26.04 ) ]] || { echo 'Ubuntu 24.04 / 26.04 LTS requerido / required'; exit 1; }
[[ ! -e $DEST ]] || { echo "$DEST ya existe; no se sobrescribe / already exists; not overwritten"; exit 1; }
[[ -f $SRC/docker-compose.yml ]] || { echo 'Usa el kit completo / Use the complete kit'; exit 1; }
command -v python3 >/dev/null || { echo 'Instala python3 / Install python3'; exit 1; }
read -rp 'Panel FQDN (vpn.example.org): ' PANEL_DOMAIN
read -rp "WireGuard endpoint [$PANEL_DOMAIN]: " VPN_ENDPOINT; VPN_ENDPOINT=${VPN_ENDPOINT:-$PANEL_DOMAIN}
read -rp 'UDP port [51820]: ' VPN_PORT; VPN_PORT=${VPN_PORT:-51820}
read -rp 'VPN IPv4 network [10.66.66.0/24]: ' VPN_NETWORK; VPN_NETWORK=${VPN_NETWORK:-10.66.66.0/24}
read -rp 'DNS IPv4 [1.1.1.1]: ' VPN_DNS; VPN_DNS=${VPN_DNS:-1.1.1.1}
read -rp 'Idioma / Language [es/en] (es): ' DEFAULT_LANG; DEFAULT_LANG=${DEFAULT_LANG:-es}
read -rp 'Proxy [caddy/external] (caddy): ' PROXY; PROXY=${PROXY:-caddy}
PANEL_LOCAL_PORT=18080
if [[ $PROXY == external ]]; then read -rp 'Local HTTP port [18080]: ' PANEL_LOCAL_PORT; PANEL_LOCAL_PORT=${PANEL_LOCAL_PORT:-18080}; fi
export PANEL_DOMAIN VPN_ENDPOINT VPN_PORT VPN_NETWORK VPN_DNS DEFAULT_LANG PROXY PANEL_LOCAL_PORT
python3 - <<'PY'
import ipaddress,os,re,subprocess,json,sys
v=os.environ
fqdn=r'(?=.{1,253}$)(?:[a-zA-Z0-9](?:[a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?\.)+[a-zA-Z](?:[a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?'
if not re.fullmatch(fqdn,v['PANEL_DOMAIN']): sys.exit('Invalid panel FQDN')
try: ipaddress.IPv4Address(v['VPN_ENDPOINT'])
except ValueError:
    if not re.fullmatch(fqdn,v['VPN_ENDPOINT']): sys.exit('Invalid VPN endpoint')
for k in ('VPN_PORT','PANEL_LOCAL_PORT'):
    if not v[k].isdigit() or not 1024<=int(v[k])<=65535: sys.exit('Invalid port (1024–65535)')
n=ipaddress.IPv4Network(v['VPN_NETWORK'])
if not 20<=n.prefixlen<=29 or not any(n.subnet_of(ipaddress.IPv4Network(x)) for x in ('10.0.0.0/8','172.16.0.0/12','192.168.0.0/16')): sys.exit('Use RFC1918 IPv4 /20–/29')
for p in v['VPN_DNS'].split(','): ipaddress.IPv4Address(p.strip())
if v['DEFAULT_LANG'] not in ('es','en') or v['PROXY'] not in ('caddy','external'): sys.exit('Invalid language or proxy')
# Check non-default routes of the host for common collisions; remote networks still require review.
try:
    for r in json.loads(subprocess.check_output(['ip','-j','-4','route','show'],text=True)):
        dest=r.get('dst','default')
        if dest!='default' and n.overlaps(ipaddress.IPv4Network(dest,strict=False)): sys.exit('VPN network overlaps host route: '+dest)
except (OSError,ValueError): sys.exit('Cannot inspect host IPv4 routes')
PY
if ! command -v docker >/dev/null || ! docker compose version >/dev/null 2>&1; then
  echo 'Docker Engine + Compose no encontrados / not found.'
  echo 'https://docs.docker.com/engine/install/ubuntu/'
  read -rp 'Instalar desde repositorio oficial Docker? / Install from official Docker repo? [y/N]: ' ans
  [[ $ans == y || $ans == Y ]] || exit 1
  apt-get update; apt-get install -y ca-certificates curl
  install -m 0755 -d /etc/apt/keyrings
  curl --fail --silent --show-error --location https://download.docker.com/linux/ubuntu/gpg -o /etc/apt/keyrings/docker.asc
  chmod a+r /etc/apt/keyrings/docker.asc
  printf 'Types: deb\nURIs: https://download.docker.com/linux/ubuntu\nSuites: %s\nComponents: stable\nArchitectures: %s\nSigned-By: /etc/apt/keyrings/docker.asc\n' "$VERSION_CODENAME" "$(dpkg --print-architecture)" > /etc/apt/sources.list.d/docker.sources
  apt-get update; apt-get install -y docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin
fi
docker info >/dev/null
modprobe wireguard || { echo 'Kernel WireGuard no disponible / unavailable'; exit 1; }
if docker ps -a --filter label=com.docker.compose.project=networld-vpn --format '{{.ID}}' | grep -q . || docker volume ls --filter label=com.docker.compose.project=networld-vpn -q | grep -q .; then echo 'Existing NETWORLD VPN resources; stop and review'; exit 1; fi
if ss -H -lun "sport = :$VPN_PORT" | grep -q .; then echo 'UDP port already in use'; exit 1; fi
if [[ $PROXY == caddy ]]; then
  for p in 80 443; do if ss -H -ltn "sport = :$p" | grep -q .; then echo "TCP $p already in use; use external proxy"; exit 1; fi; done
else
  if ss -H -ltn "sport = :$PANEL_LOCAL_PORT" | grep -q .; then echo 'Local TCP port already in use'; exit 1; fi
fi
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
ENV
if [[ $PROXY == caddy ]]; then echo COMPOSE_PROFILES=caddy >> .env; else echo COMPOSE_FILE=docker-compose.yml:compose.external.yml >> .env; fi
printf 'NWV_HOST_ZONE=%s\n' "$(bash scripts/host-zone.sh)" >> .env
chmod 600 .env
install -d -m 0750 -o root -g 10001 /var/lib/networld-vpn/exports
docker compose config --quiet
bash scripts/prepare-images.sh
docker compose up -d --wait agent
docker compose run --rm --no-deps panel python app.py create-admin
docker compose up -d --wait
docker compose ps
printf '\nNETWORLD VPN %s\nhttps://%s\n' "$NWV_VERSION" "$PANEL_DOMAIN"
if [[ $PROXY == external ]]; then printf 'Configure external HTTPS proxy -> 127.0.0.1:%s (preserve Host)\n' "$PANEL_LOCAL_PORT"; fi
echo 'Containers deployed; HTTPS and client connectivity are not yet confirmed.'
command -v curl >/dev/null && bash scripts/verify.sh || true
