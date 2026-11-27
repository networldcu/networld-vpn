#!/usr/bin/env bash
# Restore only a trusted backup from the same version and installation.
set -Eeuo pipefail
umask 077
[[ $EUID == 0 ]] || exit 1
exec 8>/run/lock/networld-vpn-maintenance.lock
flock -n 8 || { echo "Maintenance already running"; exit 1; }
cd /opt/networld-vpn
BACKUP=$(realpath -- "${1:?backup required}")
[[ -f $BACKUP ]] || exit 1
read -rp 'This overwrites VPN data. Type RESTORE to continue: ' answer
[[ $answer == RESTORE ]] || exit 1
TMP=$(mktemp -d); trap 'rm -rf -- "$TMP"' EXIT
python3 - "$BACKUP" "$TMP" <<'PYCODE'
import sys,tarfile,pathlib,shutil
with tarfile.open(sys.argv[1],'r:gz') as t:
    files={}
    for m in t:
        n=str(pathlib.PurePosixPath(m.name))
        if m.isdir() and n=='.': continue
        if not m.isfile() or n not in {'.env','VERSION','panel-data.tar.gz','agent-data.tar.gz'} or n in files: raise SystemExit('Unexpected archive member')
        files[n]=m
    if set(files)!={'.env','VERSION','panel-data.tar.gz','agent-data.tar.gz'}: raise SystemExit('Incomplete archive')
    for n,m in files.items():
        with t.extractfile(m) as src, open(pathlib.Path(sys.argv[2])/n,'wb') as dst: shutil.copyfileobj(src,dst)
PYCODE
[[ -f $TMP/.env && -f $TMP/panel-data.tar.gz && -f $TMP/agent-data.tar.gz ]] || exit 1
cmp -s VERSION "$TMP/VERSION" || { echo "Version mismatch"; exit 1; }
# Prevent restoring settings incompatible with the current deployment.
cmp -s .env "$TMP/.env" || { echo 'Configuration mismatch; restore matching deployment first'; exit 1; }
python3 scripts/validate-backup.py "$TMP/panel-data.tar.gz" "$TMP/agent-data.tar.gz"
docker pull alpine:3.22
R=$(mktemp -d /root/networld-vpn-before-restore-XXXXXXXX)
cp .env VERSION "$R/"
docker compose stop
for vol in panel-data agent-data; do
  docker run --rm --network none -v "networld-vpn_${vol}:/source:ro" -v "$R:/out" alpine:3.22 tar -czf "/out/$vol.tar.gz" -C /source .
done
python3 scripts/validate-backup.py "$R/panel-data.tar.gz" "$R/agent-data.tar.gz"
tar -czf "$R/recovery.tar.gz" -C "$R" .env VERSION panel-data.tar.gz agent-data.tar.gz
printf 'Pre-restore recovery: %s/recovery.tar.gz\n' "$R"
for vol in panel-data agent-data; do
  docker run --rm --network none -v "networld-vpn_${vol}:/target" -v "$TMP:/in:ro" alpine:3.22 sh -ec 'find /target -mindepth 1 -maxdepth 1 -exec rm -rf -- {} \; ; tar -xzf "/in/$1.tar.gz" -C /target' sh "$vol"
done
docker compose up -d --wait
