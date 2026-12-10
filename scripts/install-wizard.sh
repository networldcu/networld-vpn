#!/usr/bin/env bash
# Sourced by install.sh after Docker is ready. No deployment until INSTALL.
wizard_check() { python3 "$SRC/scripts/install-wizard.py" "$@"; }
ask_field() {
  local var=$1 prompt=$2 kind=$3 default=${4:-} value result
  while :; do
    read -rp "$prompt${default:+ [$default]}: " value || return 1
    value=${value:-$default}
    if result=$(wizard_check field "$kind" "$value"); then printf -v "$var" '%s' "$result"; return; fi
  done
}
ask_port() {
  local var=$1 prompt=$2 proto=$3 start=$4 suggestion value result
  if ! suggestion=$(wizard_check suggest "$proto" "$start"); then suggestion=$start; fi
  while :; do
    read -rp "$prompt [$suggestion]: " value || return 1
    if result=$(wizard_check check-port "$proto" "${value:-$suggestion}"); then printf -v "$var" '%s' "$result"; return; fi
  done
}
ask_yes() {
  local var=$1 prompt=$2 default=$3 value
  while :; do
    read -rp "$prompt [$([[ $default == yes ]] && echo Y/n || echo y/N)]: " value || return 1
    case "${value,,}" in y|yes|s|si|sí) printf -v "$var" yes; return;; n|no) printf -v "$var" no; return;; '') printf -v "$var" '%s' "$default"; return;; *) echo 'Responde sí/no / Answer yes/no';; esac
  done
}
ask_network() {
  local prev=${VPN_NETWORK:-10.66.66.0/24}
  ask_field VPN_NETWORK 'Red IPv4 VPN / VPN IPv4 network' network "$prev"
  ask_port VPN_PORT 'Puerto UDP / UDP port' udp "${VPN_PORT:-51820}"
}
ask_identity() {
  local old_domain=${PANEL_DOMAIN:-}
  ask_field PANEL_DOMAIN 'Dominio del panel / Panel FQDN (vpn.example.org)' domain "${PANEL_DOMAIN:-}"
  if [[ ${VPN_ENDPOINT:-} == "$old_domain" ]]; then VPN_ENDPOINT=$PANEL_DOMAIN; fi
  ask_field VPN_ENDPOINT 'Endpoint WireGuard' endpoint "${VPN_ENDPOINT:-$PANEL_DOMAIN}"
  while :; do
    read -rp "Idioma / Language [es/en] (${DEFAULT_LANG:-es}): " lang || return 1
    lang=${lang:-${DEFAULT_LANG:-es}}; [[ $lang == es || $lang == en ]] && { DEFAULT_LANG=$lang; break; }
  done
}
ask_dns() {
  ask_yes INSTALL_PIHOLE '¿Instalar Pi-hole como DNS de la VPN? / Install Pi-hole as VPN DNS?' "${INSTALL_PIHOLE:-no}" || return 2
  if [[ $INSTALL_PIHOLE == yes ]]; then
    local cv dv
    cv=$(docker compose version --short) || return 2
    dv=$(docker version --format '{{.Server.Version}}') || return 2
    if ! python3 - "$cv" "$dv" <<'PYCHECK'
import re,sys
c=re.match(r'v?(\d+)\.(\d+)\.(\d+)',sys.argv[1]); d=re.match(r'v?(\d+)\.(\d+)\.(\d+)',sys.argv[2])
sys.exit(0 if c and d and tuple(map(int,c.groups())) >= (2,33,1) and int(d.group(1)) >= 28 else 1)
PYCHECK
    then echo 'Pi-hole requiere Docker >=28 y Compose >=2.33.1 / requires Docker >=28 and Compose >=2.33.1.'; return 1; fi
    if ! python3 "$SRC/scripts/pihole-ref.py" >/dev/null; then echo 'No se dispone de un manifest Pi-hole válido / No valid Pi-hole manifest. Read docs/INSTALACION.md.'; return 1; fi
    # External default remains for peers explicitly selecting default, and if addon fails.
    VPN_DNS=1.1.1.1
    echo 'Pi-hole será la opción inicial de los nuevos peers si se activa correctamente. DNS externo de respaldo del modo predeterminado: 1.1.1.1 / New peers select Pi-hole after activation; explicit default mode uses 1.1.1.1.'
    ask_yes PIHOLE_PRIVATE '¿Configurar HTTPS privado de Pi-hole? / Configure private Pi-hole HTTPS?' "${PIHOLE_PRIVATE:-yes}" || return 2
    ask_yes PIHOLE_CONTROL '¿Permitir cambiar contraseña Pi-hole desde NETWORLD VPN? / Enable password-only control?' "${PIHOLE_CONTROL:-yes}" || return 2
  else
    ask_field VPN_DNS 'DNS IPv4 externo / External IPv4 DNS' dns "${VPN_DNS:-1.1.1.1}" || return 2
    PIHOLE_PRIVATE=no; PIHOLE_CONTROL=no
  fi
}
choose_dns() {
  local rc
  while :; do
    if ask_dns; then return 0; else rc=$?; fi
    [[ $rc == 1 ]] || return "$rc"
    echo 'Selecciona DNS externo o cancela / Choose external DNS or cancel (Ctrl+C).'
    INSTALL_PIHOLE=no
  done
}
ask_https() {
  local occupied default mode version
  PANEL_LOCAL_PORT=18080; PANEL_HTTPS_PORT=443; CERT_FILE=; KEY_FILE=; CA_FILE=; MANUAL_ACME=no
  # Default panel access policy remains authenticated HTTPS; optional CIDRs are documented separately.
  PANEL_ALLOWED_CIDRS='0.0.0.0/0 ::/0'
  while :; do
    PANEL_LOCAL_PORT=18080; PANEL_HTTPS_PORT=443; CERT_FILE=; KEY_FILE=; CA_FILE=; MANUAL_ACME=no
    occupied=$(wizard_check acme) || return 1
    default=caddy
    echo 'HTTPS / TLS:'
    if [[ -n $occupied ]]; then
      default=local
      echo "TCP $occupied ocupado(s) / occupied. No se detendrán servicios / Existing services untouched."
      echo '1. Let’s Encrypt: validación TXT manual / manual DNS-01 [manual]'
      echo '2. Certificado local (CA privada) / private CA [local]'
    else
      echo '1. Caddy público / public ACME (80/443) [caddy]'
      echo '2. Certificado local (CA privada) / private CA [local]'
      echo '3. Caddy con certificado propio / own PEM [custom]'
      echo '4. Proxy HTTPS existente / existing HTTPS proxy [external]'
      echo '5. Let’s Encrypt: validación TXT manual / manual DNS-01 [manual]'
    fi
    read -rp "Método / Mode [$default]: " mode || return 1
    if [[ $mode == 1 && -n $occupied ]]; then mode=manual; fi
    case "${mode:-$default}" in 1|caddy) PROXY=caddy;; 2|local) PROXY=local;; 5|manual) PROXY=local; MANUAL_ACME=yes;; 3|custom) PROXY=custom;; 4|external) PROXY=external;; *) echo 'Invalid mode'; continue;; esac
    if [[ -n $occupied && ( $mode == 3 || $mode == 4 ) ]]; then echo 'Invalid option'; continue; fi
    if [[ $PROXY == caddy && -n $occupied ]]; then echo 'Caddy ACME requiere 80/443 libres / requires free ports; choose another mode.'; continue; fi
    if [[ $PROXY == local || $PROXY == custom ]]; then
      version=$(docker compose version --short) || return 1
      if ! python3 -c 'import re,sys; m=re.search(r"(\d+)\.(\d+)\.(\d+)",sys.argv[1]); sys.exit(0 if m and tuple(map(int,m.groups()))>=(2,24,4) else 1)' "$version"; then echo 'Compose >= 2.24.4 required for alternate TLS. Select external or update Compose separately.'; continue; fi
      ask_port PANEL_HTTPS_PORT 'Puerto HTTPS alternativo / Alternate HTTPS port' tcp 8443
    elif [[ $PROXY == external ]]; then
      ask_port PANEL_LOCAL_PORT 'Puerto HTTP local / Local HTTP port' tcp 18080
      ask_field PANEL_HTTPS_PORT 'Puerto HTTPS público / Public HTTPS port' public-port 443
      if [[ $PANEL_LOCAL_PORT == "$PANEL_HTTPS_PORT" ]]; then echo 'Local HTTP and external HTTPS ports must differ.'; continue; fi
    fi
    if [[ $PROXY == custom ]]; then
      while :; do
        read -rp 'Ruta cadena PEM / Full certificate chain PEM path: ' CERT_FILE || return 1
        read -rp 'Ruta clave PEM sin cifrar / Unencrypted private key PEM path: ' KEY_FILE || return 1
        read -rp 'CA privada opcional (vacío = sistema) / Optional private CA root PEM: ' CA_FILE || return 1
        if [[ -f $CERT_FILE && -f $KEY_FILE ]] && openssl x509 -in "$CERT_FILE" -noout -checkhost "$PANEL_DOMAIN" | grep -Fq 'does match certificate' && openssl x509 -in "$CERT_FILE" -noout -checkend 0 && [[ $(openssl x509 -in "$CERT_FILE" -pubkey -noout) == "$(openssl pkey -in "$KEY_FILE" -passin pass: -pubout)" ]] && [[ -z $CA_FILE || -f $CA_FILE ]] && { [[ -z $CA_FILE ]] || openssl x509 -in "$CA_FILE" -noout; }; then break; fi
        echo 'Certificado/clave inválidos / Invalid certificate or key. Retry or Ctrl+C.'
      done
    fi
    break
  done
}
collect_install_settings() {
  local answer panel_url display_mode
  ask_identity; ask_network; choose_dns; ask_https
  while :; do
    export PANEL_DOMAIN VPN_ENDPOINT VPN_PORT VPN_NETWORK VPN_DNS DEFAULT_LANG PROXY PANEL_LOCAL_PORT PANEL_HTTPS_PORT PANEL_ALLOWED_CIDRS
    panel_url="https://$PANEL_DOMAIN"; [[ $PANEL_HTTPS_PORT == 443 ]] || panel_url+=":$PANEL_HTTPS_PORT"
    display_mode=$PROXY; [[ ${MANUAL_ACME:-no} != yes ]] || display_mode=manual
    echo '=== RESUMEN / SUMMARY ==='
    printf 'Panel: %s (%s)\nWireGuard: %s:%s UDP\nVPN: %s\nDNS: %s | Pi-hole: %s | private HTTPS: %s | password control: %s\nLanguage: %s\n' "$panel_url" "$display_mode" "$VPN_ENDPOINT" "$VPN_PORT" "$VPN_NETWORK" "$VPN_DNS" "$INSTALL_PIHOLE" "$PIHOLE_PRIVATE" "$PIHOLE_CONTROL" "$DEFAULT_LANG"
    if [[ $PROXY == external ]]; then printf 'Proxy backend: 127.0.0.1:%s (Host intact)\n' "$PANEL_LOCAL_PORT"; fi
    if [[ ${MANUAL_ACME:-no} == yes ]]; then echo "Let’s Encrypt DNS-01 manual: requiere crear TXT y renovar manualmente / TXT and manual renewal required."; fi
    if [[ $PROXY == local ]]; then echo 'CA privada / Private CA: import verified public root on admin devices.'; fi
    echo 'Panel: HTTPS + autenticación / authentication; configure optional CIDR restrictions separately.'
    echo 'No se modificarán otros proyectos Docker. Revise las rutas y el firewall del proveedor. / No changes to other Docker projects. Review remote routes and provider firewall.'
    echo 'INSTALL confirma la configuración; se pedirá la contraseña antes del despliegue. CANCEL sale sin crear el despliegue. / INSTALL accepts these settings; the password is requested before deployment. CANCEL exits without creating the deployment.'
    if python3 "$SRC/scripts/preflight.py"; then
      read -rp 'INSTALL = instalar / install; 1 identidad / identity; 2 red / network; 3 DNS; 4 HTTPS; CANCEL: ' answer || return 1
    else
      echo 'Conflicto detectado / conflict detected. Correct settings before deployment.'
      read -rp '1 identidad / identity; 2 red / network; 3 DNS; 4 HTTPS; CANCEL: ' answer || return 1
      [[ $answer != INSTALL ]] || continue
    fi
    case "$answer" in INSTALL) if python3 "$SRC/scripts/preflight.py"; then return; else echo "Preflight changed; correct configuration."; fi;; 1) ask_identity; ask_https;; 2) ask_network;; 3) choose_dns;; 4) ask_https;; CANCEL|cancel) return 1;; *) echo 'Invalid option';; esac
  done
}
