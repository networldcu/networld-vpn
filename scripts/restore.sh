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
        if not m.isfile() or n not in {'.env','VERSION','panel-data.tar.gz','agent-data.tar.gz','pihole-data.tar.gz'} or n in files: raise SystemExit('Unexpected archive member')
        files[n]=m
    if not {'.env','VERSION','panel-data.tar.gz','agent-data.tar.gz'}<=set(files): raise SystemExit('Incomplete archive')
    for n,m in files.items():
        with t.extractfile(m) as src, open(pathlib.Path(sys.argv[2])/n,'wb') as dst: shutil.copyfileobj(src,dst)
PYCODE
[[ -f $TMP/.env && -f $TMP/panel-data.tar.gz && -f $TMP/agent-data.tar.gz ]] || exit 1
cmp -s VERSION "$TMP/VERSION" || { echo "Version mismatch"; exit 1; }
# Prevent restoring settings incompatible with the current deployment.
cmp -s .env "$TMP/.env" || { echo 'Configuration mismatch; restore matching deployment first'; exit 1; }
python3 scripts/validate-backup.py "$TMP/panel-data.tar.gz" "$TMP/agent-data.tar.gz"
volumes=(panel-data agent-data)
if grep -q '^COMPOSE_FILE=.*:compose\.pihole\.yml$' .env; then
  python3 scripts/validate-backup.py --pihole "$TMP/pihole-data.tar.gz"
  volumes+=(pihole-data)
elif [[ -f $TMP/pihole-data.tar.gz ]]; then echo 'Addon state mismatch'; exit 1; fi
docker pull alpine:3.22
R=$(mktemp -d /root/networld-vpn-before-restore-XXXXXXXX)
cp .env VERSION "$R/"
trap 'echo "Recovery snapshot failed; restarting original stack" >&2; docker compose up -d --wait || true' ERR
docker compose stop
rm -f /var/lib/networld-vpn/exports/pihole-ca.crt
for vol in "${volumes[@]}"; do
  docker run --rm --network none -v "networld-vpn_${vol}:/source:ro" -v "$R:/out" alpine:3.22 tar -czf "/out/$vol.tar.gz" -C /source .
done
python3 scripts/validate-backup.py "$R/panel-data.tar.gz" "$R/agent-data.tar.gz"
if [[ -f $R/pihole-data.tar.gz ]]; then python3 scripts/validate-backup.py --pihole "$R/pihole-data.tar.gz"; fi
(cd "$R"; tar -czf recovery.tar.gz .env VERSION *.tar.gz)
trap 'echo "Restore interrupted; use pre-restore snapshot at $R" >&2' ERR
printf 'Pre-restore recovery: %s/recovery.tar.gz\n' "$R"
for vol in "${volumes[@]}"; do
  docker run --rm --network none -v "networld-vpn_${vol}:/target" -v "$TMP:/in:ro" alpine:3.22 sh -ec 'find /target -mindepth 1 -maxdepth 1 -exec rm -rf -- {} \; ; tar -xzf "/in/$1.tar.gz" -C /target' sh "$vol"
done
# Clear one-time download capabilities before bringing up the panel.
docker run --rm --network none -v networld-vpn_panel-data:/data --entrypoint python "$(docker compose images -q panel | head -n1)" -c 'import sqlite3; c=sqlite3.connect("/data/vpn.sqlite3"); c.execute("DELETE FROM delivery_links"); c.commit()'
docker compose up -d --wait

if grep -q '^NWV_PIHOLE_HTTPS_DOMAIN=.' .env; then bash scripts/pihole-ca-export.sh || echo 'CA export not confirmed; run pihole.sh setup' >&2; fi
