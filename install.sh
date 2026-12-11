#!/usr/bin/env bash
set -Eeuo pipefail
umask 077
set +x
DEST=/opt/networld-vpn
SRC=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
NWV_VERSION=$(cat "$SRC/VERSION")
NWV_REVISION=$(cat "$SRC/REVISION")
[[ $NWV_VERSION =~ ^[0-9]+\.[0-9]+\.[0-9]+(-((beta|rc)\.[0-9]+))?$ && $NWV_REVISION =~ ^(R[1-9][0-9]*|initial)$ ]] || { echo "Invalid release identity"; exit 1; }
[[ $EUID == 0 ]] || { echo 'Ejecutar como root / Run as root'; exit 1; }
. /etc/os-release
[[ ${ID:-} == ubuntu && ( ${VERSION_ID:-} == 24.04 || ${VERSION_ID:-} == 26.04 ) ]] || { echo 'Ubuntu 24.04 / 26.04 LTS requerido / required'; exit 1; }
RESUME=0
case ${1:-} in
  '') [[ $# == 0 ]] || exit 1;;
  --resume) [[ $# == 1 ]] || exit 1; RESUME=1;;
  *) echo 'Usage: bash install.sh [--resume]'; exit 1;;
esac
exec 9>/run/lock/networld-vpn-install.lock
flock -n 9 || { echo 'Installation already running'; exit 1; }
docker() { command docker "$@" 9>&-; }
STATE="$DEST/.install-pending"
if ((RESUME)); then
  [[ $SRC == "$DEST" && -f $STATE && ! -L $STATE && -f $DEST/.env && ! -L $DEST/.env && $(stat -c '%u:%a' "$STATE") == 0:600 && $(cat "$DEST/VERSION") == "$NWV_VERSION" && $(cat "$DEST/REVISION") == "$NWV_REVISION" ]] || { echo 'No resumable installation found. Existing installations are never overwritten.'; exit 1; }
else
  [[ ! -e $DEST && ! -L $DEST ]] || { echo "$DEST ya existe; no se sobrescribe / already exists; not overwritten. Partial installation / Instalación pendiente: bash $DEST/install.sh --resume"; exit 1; }
  [[ ! -e $SRC/.env && ! -e $SRC/.install-pending ]] || { echo 'Source kit contains deployment state; use clean kit'; exit 1; }
fi
source "$SRC/scripts/install-credentials.sh"
unset COMPOSE_FILE COMPOSE_PROFILES COMPOSE_PROJECT_NAME
write_state() {
  local tmp
  tmp=$(mktemp "$DEST/.install-state-XXXXXXXX")
  printf '%s\n' "$1" "$INSTALL_PIHOLE" "$PIHOLE_PRIVATE" "$PIHOLE_CONTROL" > "$tmp"
  mv -f "$tmp" "$STATE"
  PHASE=$1
}
load_setting() {
  local name=$1 value
  value=$(sed -n "s/^$name=//p" .env)
  [[ -n $value && $value != *$'\n'* ]] || return 1
  printf -v "$name" '%s' "$value"
}
finish_install() {
  local rc=$?
  unset ADMIN_PASSWORD
  if ((rc)) && [[ -f $STATE ]]; then echo "Instalación pendiente / Installation pending: bash $DEST/install.sh --resume" >&2; fi
}
trap finish_install EXIT
[[ -f $SRC/docker-compose.yml ]] || { echo 'Usa el kit completo / Use the complete kit'; exit 1; }
# Ask about Docker first; declining must not install any host packages.
need_docker=no
if ! type -P docker >/dev/null; then
  echo 'Docker Engine no encontrado / Docker Engine not found.'
  echo 'Se instalarán Docker Engine, Compose, Buildx y las dependencias necesarias desde APT. / Docker Engine, Compose, Buildx and required dependencies will be installed using APT.'
  read -rp '¿Instalar Docker y continuar? / Install Docker and continue? [s/N]: ' ans
  case ${ans,,} in s|si|sí|y|yes) need_docker=yes;; *) echo 'Instalación cancelada: Docker es necesario. / Installation cancelled: Docker is required.'; exit 1;; esac
fi
missing=()
for pair in python3:python3 curl:curl ss:iproute2 ip:iproute2 openssl:openssl gpg:gnupg modprobe:kmod flock:util-linux; do
  command -v "${pair%%:*}" >/dev/null || missing+=("${pair#*:}")
done
if ((${#missing[@]})); then
  printf 'Dependencias necesarias / Required packages: %s\n' "${missing[*]}"
  if [[ $need_docker == no ]]; then
    read -rp 'Install required packages / Instalar dependencias? [y/N]: ' ans
    case ${ans,,} in s|si|sí|y|yes) ;; *) exit 1;; esac
  fi
  apt-get update 9>&-
  DEBIAN_FRONTEND=noninteractive apt-get install --no-remove -y "${missing[@]}" 9>&-
fi
if [[ $need_docker == yes ]]; then
  bash "$SRC/scripts/install-docker.sh" 9>&-
  hash -r
fi
type -P docker >/dev/null || { echo 'Docker no disponible / Docker unavailable'; exit 1; }
# Never replace an existing Docker installation. Only offer its missing Compose plugin.
bash "$SRC/scripts/ensure-compose.sh" 9>&-
docker compose version >/dev/null || { echo 'Docker Compose no disponible / unavailable'; exit 1; }
docker info >/dev/null || { echo 'Docker no responde / Docker daemon unavailable. Check: systemctl status docker'; exit 1; }
if (( ! RESUME )); then
existing_containers=$(docker ps -a --filter label=com.docker.compose.project=networld-vpn -q)
existing_volumes=$(docker volume ls --filter label=com.docker.compose.project=networld-vpn -q)
existing_networks=$(docker network ls --filter label=com.docker.compose.project=networld-vpn -q)
if [[ -n $existing_containers || -n $existing_volumes || -n $existing_networks ]]; then echo 'Existing NETWORLD VPN resources; stop and review'; exit 1; fi
# No network/container changes before the reviewed configuration is accepted.
source "$SRC/scripts/install-wizard.sh"
collect_install_settings
collect_admin_password
# Use only this new deployment's Compose settings.
unset COMPOSE_FILE COMPOSE_PROFILES COMPOSE_PROJECT_NAME
modprobe wireguard || { echo 'Kernel WireGuard unavailable'; exit 1; }
install -d -m 0700 "$DEST"
cp -a "$SRC"/. "$DEST"/
python3 "$SRC/scripts/normalize-host-code.py" "$DEST"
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
if [[ ${MANUAL_ACME:-no} == yes ]]; then echo NWV_ACME_REQUESTED=yes >> .env; fi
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
write_state core
else
  cd "$DEST"
  mapfile -t state < "$STATE"
  [[ ${#state[@]} == 4 ]] || exit 1
  PHASE=${state[0]}; INSTALL_PIHOLE=${state[1]}; PIHOLE_PRIVATE=${state[2]}; PIHOLE_CONTROL=${state[3]}
  for flag in "$INSTALL_PIHOLE" "$PIHOLE_PRIVATE" "$PIHOLE_CONTROL"; do [[ $flag == yes || $flag == no ]] || exit 1; done
  case $PHASE in core|certificate|addon|private|first-admin|control|complete) ;; *) echo 'Invalid recovery state'; exit 1;; esac
  for name in PANEL_DOMAIN VPN_ENDPOINT VPN_PORT VPN_NETWORK PANEL_LOCAL_PORT PANEL_HTTPS_PORT NWV_TLS_MODE; do load_setting "$name"; done
  PROXY=$NWV_TLS_MODE
  echo "Reanudar fase / Resume phase: $PHASE. No existing data will be deleted."
  echo 'Se retomará la fase pendiente con la configuración guardada. No se borrarán usuarios ni claves. Si quedan servicios por desplegar, podrían reiniciarse.'
  echo 'Resume the pending phase with saved settings. Users and keys are retained. Pending service deployment may restart services.'
  read -rp 'Para continuar / To continue, type RESUME: ' answer
  [[ $answer == RESUME ]] || exit 1
  python3 "$DEST/scripts/normalize-host-code.py" "$DEST"
  if [[ $PHASE == core ]]; then
    ! grep -q '^COMPOSE_FILE=.*:compose\.pihole\.yml$' .env || { echo 'Unexpected addon state; inspect manually'; exit 1; }
    collect_admin_password
  fi
fi
if [[ $PHASE == core ]]; then
  echo '=== Núcleo / Core: images and administrator ==='
  docker compose config --quiet
  bash scripts/prepare-images.sh 9>&-
  docker compose up -d --wait agent
  printf '%s\n' "$ADMIN_PASSWORD" | docker compose run --rm --no-deps -T panel python app.py create-initial-admin-stdin
  unset ADMIN_PASSWORD
  docker compose up -d --wait
  if [[ $PROXY == local ]]; then bash scripts/export-ca.sh 9>&-; fi
  docker compose ps
  if grep -qx 'NWV_ACME_REQUESTED=yes' .env; then write_state certificate; else write_state addon; fi
fi
if [[ $PHASE == certificate ]]; then
  # A local CA keeps HTTPS usable during manual validation. Never stop another service.
  if grep -qx 'NWV_TLS_MODE=manual' .env; then
    echo 'Certificate already activated / Certificado ya activado.'
  elif ! { bash scripts/certificates.sh enable 9>&- && bash scripts/certificates.sh issue 9>&-; }; then
    echo 'DNS-01 no completado; se conserva la CA privada. / DNS-01 incomplete; private CA retained.'
    read -rp 'LOCAL = continuar con CA privada / continue with private CA; cualquier otra respuesta = pausar / otherwise pause: ' answer
    [[ $answer == LOCAL ]] || exit 1
  fi
  sed -i '/^NWV_ACME_REQUESTED=yes$/d' .env
  PROXY=$(sed -n 's/^NWV_TLS_MODE=//p' .env)
  write_state addon
fi
URL="https://$PANEL_DOMAIN"; [[ $PANEL_HTTPS_PORT == 443 ]] || URL+=":$PANEL_HTTPS_PORT"
if [[ $PROXY == external ]]; then printf 'Configure external HTTPS proxy -> 127.0.0.1:%s (preserve Host)\n' "$PANEL_LOCAL_PORT"; fi
# Core verification may require an external proxy to be configured first.
bash scripts/verify.sh 9>&- || echo 'Core verification requires review / Revisar verificación del núcleo.' >&2
if [[ $INSTALL_PIHOLE == yes ]]; then
  if [[ $PHASE == addon ]]; then
    echo '=== Pi-hole: image verification and activation / verificación de imagen y activación ==='
    if grep -q '^COMPOSE_FILE=.*:compose\.pihole\.yml$' .env; then
      bash scripts/pihole.sh status 9>&-
    else
      bash scripts/pihole.sh enable 9>&-
    fi
    write_state private
  fi
  if [[ $PHASE == private ]]; then
    if [[ $PIHOLE_PRIVATE == yes ]]; then
      if grep -q '^NWV_PIHOLE_HTTPS_DOMAIN=.' .env; then
        bash scripts/pihole.sh setup 9>&-
      else
        bash scripts/pihole.sh https-enable 9>&-
      fi
    fi
    write_state first-admin
  fi
  if [[ $PHASE == first-admin ]]; then
    if [[ $PIHOLE_PRIVATE == yes ]]; then
      # A resumed phase must not recreate a peer if an earlier attempt committed it.
      count=$(docker compose exec -T panel python -c 'import model as m; c=m.db(); print(c.execute("SELECT COUNT(*) FROM peers").fetchone()[0])')
      [[ $count =~ ^[0-9]+$ ]] || exit 1
      if [[ $count == 0 ]]; then bash scripts/pihole.sh first-admin 9>&-; else echo 'Peers already exist; authorize from panel / Autorizar desde el panel.'; fi
    fi
    write_state control
  fi
  if [[ $PHASE == control ]]; then
    if [[ $PIHOLE_CONTROL == yes ]]; then bash scripts/pihole.sh control-enable 9>&-; fi
    write_state complete
  fi
  bash scripts/pihole.sh status 9>&-
else
  write_state complete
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
printf 'WireGuard: %s:%s UDP\nVPN network: %s\nPortal: %s/portal\n' "$VPN_ENDPOINT" "$VPN_PORT" "$VPN_NETWORK" "$URL"
if [[ $PROXY == local ]]; then echo 'CA pública / Public CA: /opt/networld-vpn/tls-trust/root.crt (verify fingerprint before trusting)'; fi
rm -f -- "$STATE"
echo 'Despliegue finalizado; verificar HTTPS y clientes / Deployment finished; verify HTTPS and clients.'
