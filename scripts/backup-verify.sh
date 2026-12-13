#!/usr/bin/env bash
# Verify latest retained encrypted backup without stopping services. No restore.
set -Eeuo pipefail
umask 077
[[ $EUID == 0 ]] || exit 1
cd /opt/networld-vpn
BASE=/var/lib/networld-vpn; EXPORT=$BASE/exports; KEY=$BASE/backup.passphrase
if [[ -e $BASE/backup.recipient || -L $BASE/backup.recipient ]]; then echo "Public-key mode: decrypt and verify on the offline recovery device; this host has no private key." >&2; exit 1; fi
[[ -f $KEY && ! -L $KEY && $(stat -c '%u:%a' "$KEY") == 0:600 ]] || { echo 'Backup passphrase not configured' >&2; exit 1; }
exec 9>"$BASE/backup.lock"; flock -n 9 || { echo 'Backup operation running' >&2; exit 1; }
TMP=$(mktemp -d "$BASE/verify.XXXXXXXX")
finish() {
  local rc=$? status=ok
  trap - EXIT
  set +e
  if ((rc)); then status=failed; fi
  printf '{"status":"%s","utc":"%s"}\n' "$status" "$(date -u +%FT%TZ)" > "$TMP/status.json"
  if ! install -m 0640 -o root -g 10001 "$TMP/status.json" "$EXPORT/.backup-verify.$$.tmp" || ! mv -f "$EXPORT/.backup-verify.$$.tmp" "$EXPORT/backup-verify.json"; then rc=1; fi
  rm -rf -- "$TMP"
  exit "$rc"
}
trap finish EXIT
latest=$(find "$EXPORT" -maxdepth 1 -type f -name 'networld-vpn-????????T??????Z.tar.gz.gpg' -printf '%f\n' | sort -r | sed -n '1p')
[[ -n $latest ]] || { echo 'No encrypted backups' >&2; exit 1; }
gpg --batch --pinentry-mode loopback --passphrase-file "$KEY" --output "$TMP/plain.tar.gz" --decrypt "$EXPORT/$latest"
python3 scripts/validate-backup.py --bundle "$TMP/plain.tar.gz"
echo "Verified: $latest"
