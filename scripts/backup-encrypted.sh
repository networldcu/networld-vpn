#!/usr/bin/env bash
# Root-only cold backup, encrypted with GnuPG (AES256 + integrity protection).
set -Eeuo pipefail
umask 077
set +x
[[ $EUID == 0 ]] || { echo 'Run as root'; exit 1; }
cd /opt/networld-vpn
command -v gpg >/dev/null || { echo 'Install gnupg first'; exit 1; }
BASE=/var/lib/networld-vpn
EXPORT=$BASE/exports
KEY=$BASE/backup.passphrase
install -d -m 0700 -o root -g root "$BASE"
install -d -m 0750 -o root -g 10001 "$EXPORT"
exec 9>"$BASE/backup.lock"; flock -n 9 || { echo 'Backup already running'; exit 1; }
PUBLIC=$BASE/backup.recipient
if [[ ${1:-} == --configure-public ]]; then
  [[ $# == 3 ]] || { echo 'Usage: --configure-public PUBLIC_KEY_FILE FINGERPRINT'; exit 1; }
  source scripts/backup-public-key.sh
  nwv_public_configure "$2" "$3"
  exit
fi
if [[ ${1:-} == --configure ]]; then
  [[ ! -e $PUBLIC && ! -L $PUBLIC ]] || { echo 'Public-key mode already configured'; exit 1; }
  [[ ! -e $KEY && ! -L $KEY ]] || { echo 'Passphrase already configured; keep it to decrypt existing archives'; exit 1; }
  while true; do
    IFS= read -rsp 'Contraseña de respaldo (mín. 20 caracteres) / Backup passphrase (min. 20 characters): ' p || { echo; exit 1; }; echo
    if [[ ${#p} -lt 20 ]]; then echo 'Contraseña demasiado corta / Passphrase too short' >&2; unset p; continue; fi
    IFS= read -rsp 'Confirmar / Confirm: ' q || { echo; exit 1; }; echo
    if [[ $p != "$q" ]]; then echo 'Las contraseñas no coinciden / Passphrases do not match' >&2; unset p q; continue; fi
    break
  done
  printf '%s\n' "$p" > "$KEY"; unset p q
  echo 'Store passphrase separately from server. Never publish it.'; exit 0
fi
public_mode=0
if [[ -e $PUBLIC || -L $PUBLIC ]]; then public_mode=1; source scripts/backup-public-key.sh
else [[ -f $KEY && ! -L $KEY && $(stat -c '%u:%a' "$KEY") == 0:600 ]] || { echo 'Run --configure or --configure-public first'; exit 1; }; fi
mode=${1:-cold}
[[ $# -le 1 && $mode =~ ^(cold|--hot)$ ]] || { echo 'Usage: backup-encrypted.sh [--configure|--hot]'; exit 1; }
MAX_DAYS=${NWV_BACKUP_MAX_DAYS:-0}; [[ $MAX_DAYS =~ ^(0|[1-9][0-9]{0,3})$ ]] || exit 1
KEEP=${NWV_BACKUP_KEEP:-7}; [[ $KEEP =~ ^[1-9][0-9]{0,2}$ ]] || exit 1
STAMP=$(date -u +%Y%m%dT%H%M%SZ); TMP=$(mktemp -d "$BASE/tmp.XXXXXXXX")
status() { printf '{"status":"%s","utc":"%s"}\n' "$1" "$(date -u +%FT%TZ)" > "$TMP/status.json"; chgrp 10001 "$TMP/status.json"; chmod 640 "$TMP/status.json"; mv -f "$TMP/status.json" "$EXPORT/status.json"; }
finish() { rc=$?; if ((rc!=0)); then status failed || true; fi; rm -rf -- "$TMP"; exit "$rc"; }; trap finish EXIT
if [[ $mode == --hot ]]; then bash scripts/backup-hot.sh "$TMP/plain.tar.gz" 9>&-; else bash scripts/backup.sh "$TMP/plain.tar.gz" 9>&-; fi
python3 scripts/validate-backup.py --bundle "$TMP/plain.tar.gz"
# Restore is intentionally console-only; the panel receives encrypted files only.
if ((public_mode)); then
  nwv_public_encrypt "$TMP/plain.tar.gz" "$TMP/backup.gpg" "$TMP/gpg-home"
else
  gpg --batch --yes --pinentry-mode loopback --passphrase-file "$KEY" --symmetric --cipher-algo AES256 --output "$TMP/backup.gpg" "$TMP/plain.tar.gz"
  gpg --batch --pinentry-mode loopback --passphrase-file "$KEY" --decrypt "$TMP/backup.gpg" | cmp -s - "$TMP/plain.tar.gz"
fi
chgrp 10001 "$TMP/backup.gpg"; chmod 640 "$TMP/backup.gpg"
OUT="$EXPORT/networld-vpn-$STAMP.tar.gz.gpg"; [[ ! -e $OUT ]]; mv "$TMP/backup.gpg" "$OUT"
mapfile -t files < <(find "$EXPORT" -maxdepth 1 -type f -name 'networld-vpn-????????T??????Z.tar.gz.gpg' -printf '%f\n' | sort -r)
remaining=$((KEEP-1))
for file in "${files[@]}"; do
  [[ $file != "$(basename "$OUT")" ]] || continue
  if ((remaining>0)); then remaining=$((remaining-1)); else rm -- "$EXPORT/$file"; fi
done
if (( MAX_DAYS > 0 )); then
  # Keep the just-created verified backup, even if the clock changed.
  find "$EXPORT" -maxdepth 1 -type f -name 'networld-vpn-????????T??????Z.tar.gz.gpg' ! -name "$(basename "$OUT")" -mtime "+$((MAX_DAYS-1))" -delete
fi
if ((public_mode)); then
  # The server cannot validate plaintext after encryption. Invalidate prior verification status.
  printf '{"status":"offline_required","utc":"%s"}\n' "$(date -u +%FT%TZ)" > "$TMP/verify.json"
  chgrp 10001 "$TMP/verify.json"; chmod 640 "$TMP/verify.json"; mv -f "$TMP/verify.json" "$EXPORT/backup-verify.json"
fi
status ok
printf '%s\n' "$OUT"
