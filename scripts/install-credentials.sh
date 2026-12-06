#!/usr/bin/env bash
# Sourced only. Keep the password in shell memory, never in .env or argv.
collect_admin_password() {
  set +x
  set +a
  unset ADMIN_PASSWORD
  local a b LC_ALL=C.UTF-8
  while :; do
    IFS= read -rs -p 'Administrator password / Contraseña (14–1024): ' a || { echo >&2; return 1; }
    echo >&2
    if (( ${#a} < 14 || ${#a} > 1024 )); then
      echo 'Longitud inválida / Invalid length (14–1024).' >&2; continue
    fi
    IFS= read -rs -p 'Confirm / Confirmar: ' b || { echo >&2; return 1; }
    echo >&2
    if [[ $a != "$b" ]]; then echo 'No coinciden / Passwords do not match. Retry.' >&2; continue; fi
    ADMIN_PASSWORD=$a
    return 0
  done
}
