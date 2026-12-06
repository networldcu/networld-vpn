#!/usr/bin/env bash
# Restore only your authenticated, matching-version backup. Keep a snapshot first.
set -Eeuo pipefail
umask 077
[[ $EUID == 0 ]] || exit 1
cd /opt/networld-vpn
FILE=$(realpath -- "${1:?encrypted backup path required}")
[[ -f $FILE ]] || exit 1
TMP=$(mktemp -d); trap 'rm -rf -- "$TMP"' EXIT
read -rsp 'Backup passphrase: ' p; echo
printf '%s\n' "$p" > "$TMP/pass"; unset p
gpg --batch --pinentry-mode loopback --passphrase-file "$TMP/pass" --output "$TMP/plain.tar.gz" --decrypt "$FILE"
rm -f "$TMP/pass"
# GPG must return success before restoration is offered.
tar -tzf "$TMP/plain.tar.gz" >/dev/null
bash scripts/restore.sh "$TMP/plain.tar.gz"
