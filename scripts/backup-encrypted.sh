#!/usr/bin/env bash
# Root-only cold backup, encrypted with GnuPG (AES256 + integrity protection).
set -Eeuo pipefail
umask 077
[[ $EUID == 0 ]] || { echo 'Run as root'; exit 1; }
cd /opt/networld-vpn
command -v gpg >/dev/null || { echo 'Install gnupg first'; exit 1; }
BASE=/var/lib/networld-vpn
EXPORT=$BASE/exports
KEY=$BASE/backup.passphrase
install -d -m 0700 -o root -g root "$BASE"
install -d -m 0750 -o root -g 10001 "$EXPORT"
exec 9>"$BASE/backup.lock"; flock -n 9 || { echo 'Backup already running'; exit 1; }
if [[ ${1:-} == --configure ]]; then
  [[ ! -e $KEY ]] || { echo 'Passphrase already configured; keep it to decrypt existing archives'; exit 1; }
  read -rsp 'Backup passphrase (min. 20 characters): ' p; echo
  read -rsp 'Confirm: ' q; echo
  [[ ${#p} -ge 20 && $p == "$q" ]] || exit 1
  printf '%s\n' "$p" > "$KEY"; unset p q
  echo 'Store passphrase separately from server. Never publish it.'; exit 0
fi
[[ -f $KEY && ! -L $KEY && $(stat -c '%u:%a' "$KEY") == 0:600 ]] || { echo 'Run --configure first'; exit 1; }
KEEP=${NWV_BACKUP_KEEP:-7}; [[ $KEEP =~ ^[1-9][0-9]{0,2}$ ]] || exit 1
STAMP=$(date -u +%Y%m%dT%H%M%SZ); TMP=$(mktemp -d "$BASE/tmp.XXXXXXXX")
status() { printf '{"status":"%s","utc":"%s"}\n' "$1" "$(date -u +%FT%TZ)" > "$TMP/status.json"; chgrp 10001 "$TMP/status.json"; chmod 640 "$TMP/status.json"; mv -f "$TMP/status.json" "$EXPORT/status.json"; }
finish() { rc=$?; if ((rc!=0)); then status failed || true; fi; rm -rf -- "$TMP"; exit "$rc"; }; trap finish EXIT
bash scripts/backup.sh "$TMP/plain.tar.gz"
python3 scripts/validate-backup.py --bundle "$TMP/plain.tar.gz"
# Restore is intentionally console-only; the panel receives encrypted files only.
gpg --batch --yes --pinentry-mode loopback --passphrase-file "$KEY" --symmetric --cipher-algo AES256 --output "$TMP/backup.gpg" "$TMP/plain.tar.gz"
gpg --batch --pinentry-mode loopback --passphrase-file "$KEY" --decrypt "$TMP/backup.gpg" | cmp -s - "$TMP/plain.tar.gz"
chgrp 10001 "$TMP/backup.gpg"; chmod 640 "$TMP/backup.gpg"
OUT="$EXPORT/networld-vpn-$STAMP.tar.gz.gpg"; [[ ! -e $OUT ]]; mv "$TMP/backup.gpg" "$OUT"
mapfile -t files < <(find "$EXPORT" -maxdepth 1 -type f -name 'networld-vpn-????????T??????Z.tar.gz.gpg' -printf '%f\n' | sort -r)
for ((i=KEEP;i<${#files[@]};i++)); do rm -- "$EXPORT/${files[i]}"; done
status ok
printf '%s\n' "$OUT"
