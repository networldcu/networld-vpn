#!/usr/bin/env bash
# Sourced only in the installer certificate phase. No changes to other services.
install_https_probe() {
  local path=$1 code
  local -a args=(--noproxy '*' --proto '=https' --connect-timeout 3 --max-time 5 -sS -o /dev/null -w '%{http_code}')
  if [[ $PROXY == local ]]; then
    [[ -s tls-trust/root.crt ]] || return 1
    args+=(--cacert tls-trust/root.crt)
  fi
  if [[ $path == loopback ]]; then args+=(--resolve "$PANEL_DOMAIN:$PANEL_HTTPS_PORT:127.0.0.1"); fi
  code=$(curl "${args[@]}" "https://$PANEL_DOMAIN:$PANEL_HTTPS_PORT/login") || return 1
  [[ $code == 200 || ( $code == 403 && ${NWV_VERIFY_ALLOW_403:-0} == 1 ) ]]
}
wait_install_https() {
  local i
  for i in {1..12}; do
    if install_https_probe loopback; then return 0; fi
    [[ $i == 12 ]] || sleep 5
  done
  return 1
}
install_local_https() (
  # Use only the actual .env values while changing the published port.
  unset PANEL_HTTPS_PORT NWV_TLS_MODE COMPOSE_FILE COMPOSE_PROFILES
  local saved tmp port ans
  # Certificate phase precedes Pi-hole; never remove an existing addon override.
  if grep -q '^COMPOSE_FILE=.*compose\.pihole' .env; then
    echo 'Unexpected addon state; HTTPS switch postponed / cambio HTTPS aplazado.' >&2; return 1
  fi
  port=$(python3 scripts/install-wizard.py suggest tcp 8443) || return 1
  while :; do
    read -rp "Puerto HTTPS alternativo / Alternate HTTPS port [$port]: " ans || return 1
    if port=$(python3 scripts/install-wizard.py check-port tcp "${ans:-$port}"); then break; fi
    port=$(python3 scripts/install-wizard.py suggest tcp 8443) || return 1
  done
  saved=$(mktemp .env-tls-backup.XXXXXXXX) || return 1
  cp -p .env "$saved" || return 1
  tmp=$(mktemp .env-tls.XXXXXXXX) || return 1
  sed '/^NWV_TLS_MODE=/d; /^PANEL_HTTPS_PORT=/d; /^COMPOSE_FILE=/d; /^COMPOSE_PROFILES=/d' .env > "$tmp" || return 1
  printf 'NWV_TLS_MODE=local\nPANEL_HTTPS_PORT=%s\nCOMPOSE_FILE=docker-compose.yml:compose.local.yml\nCOMPOSE_PROFILES=caddy\n' "$port" >> "$tmp" || return 1
  install -d -m 0755 tls-trust || return 1
  mv -f "$tmp" .env || return 1
  PROXY=local; PANEL_HTTPS_PORT=$port
  if docker compose config --quiet && docker compose up -d --no-deps --wait --wait-timeout 60 panel caddy && bash scripts/export-ca.sh 9>&- && wait_install_https; then
    rm -f "$saved"; echo 'HTTPS local verificado / verified.'; return 0
  fi
  echo 'No se pudo activar la CA privada; se restaura la configuración anterior. / Private CA failed; restoring previous configuration.' >&2
  mv -f "$saved" .env || return 1
  docker compose up -d --no-deps --wait --wait-timeout 60 panel caddy || echo 'Restore requires review / Revisar restauración.' >&2
  return 1
)
finish_install_https() {
  local choice mode=${PROXY} manual_requested=no
  if grep -qx 'NWV_ACME_REQUESTED=yes' .env; then manual_requested=yes; fi
  while :; do
    if [[ $mode == caddy ]]; then
      echo 'Comprobando emisión ACME automática / Checking automatic ACME (bounded wait)...'
      if docker compose up -d --no-deps --wait --wait-timeout 60 caddy && wait_install_https; then
        if install_https_probe dns; then return 0; fi
        echo 'TLS público válido en loopback; la ruta por DNS normal no responde. Puede ser NAT o firewall, no un fallo del certificado.' >&2
        echo 'Public TLS valid on loopback; normal DNS path failed. This may be routing, not certificate failure.' >&2
        read -rp 'KEEP = conservar certificado / keep (default); CHANGE = cambiar método / change: ' choice || return 1
        case ${choice^^} in ''|KEEP) return 0;; CHANGE) ;; *) echo 'Invalid choice; keeping pending.'; return 1;; esac
      else
        echo 'No se confirmó HTTPS público. Revise docker compose logs caddy. / Public HTTPS not verified.' >&2
      fi
      echo 'RETRY = reintentar ACME; LOCAL = CA privada; TXT = Let’s Encrypt DNS-01 manual; PAUSE = reanudar después.'
      read -rp 'Método / Method [LOCAL]: ' choice || return 1
      case ${choice^^} in
        RETRY) continue;;
        ''|LOCAL|TXT)
          local selected=${choice^^}
          if ! install_local_https; then echo 'HTTPS fallback failed; retry or pause.' >&2; continue; fi
          load_setting PANEL_HTTPS_PORT || return 1
          load_setting NWV_TLS_MODE || return 1
          PROXY=$NWV_TLS_MODE; mode=$PROXY
          if [[ $selected == TXT ]]; then
            # Keep recovery intent across an interrupted manual request.
            grep -qx 'NWV_ACME_REQUESTED=yes' .env || printf 'NWV_ACME_REQUESTED=yes\n' >> .env
            manual_requested=yes
          else return 0; fi;;
        PAUSE) return 1;; *) echo 'Invalid choice'; continue;;
      esac
    fi
    if [[ $mode == manual ]]; then
      echo 'Certificate already activated / Certificado ya activado.'
      wait_install_https && return 0
      echo 'Certificate installed but local TLS not verified; review before resuming.' >&2
      return 1
    fi
    if [[ $mode == local && $manual_requested == yes ]]; then
      if bash scripts/certificates.sh enable 9>&- && bash scripts/certificates.sh issue 9>&-; then
        load_setting NWV_TLS_MODE || return 1
        PROXY=$NWV_TLS_MODE; mode=$PROXY
        [[ $mode == manual ]] && wait_install_https && return 0
        echo 'Certificate state not confirmed; inspect before resuming.' >&2; return 1
      fi
      echo 'DNS-01 no completado; se conserva la CA privada. / DNS-01 incomplete; private CA retained.' >&2
      read -rp 'RETRY = reintentar; LOCAL = continuar con CA privada; PAUSE = reanudar después [LOCAL]: ' choice || return 1
      case ${choice^^} in
        RETRY) continue;;
        ''|LOCAL)
          # Do not leave a worker that might asynchronously replace the local certificate.
          if systemctl is-active --quiet networld-vpn-certificate.service; then
            systemctl stop networld-vpn-certificate.service || return 1
          fi
          load_setting NWV_TLS_MODE || return 1
          PROXY=$NWV_TLS_MODE
          wait_install_https && return 0
          echo 'Local HTTPS not verified; installation remains pending.' >&2; return 1;;
        PAUSE) return 1;; *) echo 'Invalid choice'; continue;;
      esac
    fi
    [[ $mode == local ]] && wait_install_https && return 0
    return 1
  done
}
