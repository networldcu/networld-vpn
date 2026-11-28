#!/usr/bin/env bash
# Read-only checks in separate processes; never send commands from the web panel.
set -Eeuo pipefail
umask 077
[[ $EUID == 0 ]] || { echo 'Run as root'; exit 1; }
cd /opt/networld-vpn
EXPORT=/var/lib/networld-vpn/exports
install -d -m 0750 -o root -g 10001 "$EXPORT"
TMP=$(mktemp -d); trap 'rm -rf -- "$TMP"' EXIT
python3 - "$TMP/history.json" <<'PY'
import json,pathlib,re,sys
p=pathlib.Path('upgrade-history.tsv'); rows=[]
ver=r'\d+\.\d+\.\d+(?:-(beta|rc)\.\d+)?'
if p.is_file():
    for line in p.read_text().splitlines()[-100:]:
        fields=line.split('\t')
        if len(fields)!=4: continue
        stamp,source,target,_=fields
        if re.fullmatch(r'\d{8}T\d{6}Z',stamp) and all(re.fullmatch(ver,v) for v in (source,target)):
            rows.append(dict(stamp=stamp,source=source,target=target))
pathlib.Path(sys.argv[1]).write_text(json.dumps(rows[::-1])+'\n')
PY
install -m 0640 -o root -g 10001 "$TMP/history.json" "$EXPORT/.upgrade-history.$$.tmp"
mv -f "$EXPORT/.upgrade-history.$$.tmp" "$EXPORT/upgrade-history.json"
[[ ${1:-check} != history ]] || exit 0
[[ ${1:-check} == check ]] || { echo 'Usage: maintenance.sh check | history'; exit 1; }
# serialize with backup, restore and upgrade; timeout prevents hanging indefinitely
exec 8>/run/lock/networld-vpn-maintenance.lock
flock -n 8 || { echo 'Maintenance already running'; exit 1; }
for svc in panel agent; do
    # The probe runs independently of the accounting loop, using a read-only SQLite connection.
    if ! timeout 120 docker compose exec -T "$svc" python - "$svc" < scripts/maintenance-probe.py > "$TMP/$svc.json"; then echo "Check failed: $svc" >&2; printf '{}\n' > "$TMP/$svc.json"; fi
done
python3 - "$TMP" <<'PY'
import json,pathlib,sys,datetime
p=pathlib.Path(sys.argv[1]); result={'utc':datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'),'version':pathlib.Path('VERSION').read_text().strip()}
for svc in ('panel','agent'):
    try: result[svc]=json.loads((p/(svc+'.json')).read_text())
    except ValueError: result[svc]={}
(p/'report.json').write_text(json.dumps(result)+'\n')
PY
install -m 0640 -o root -g 10001 "$TMP/report.json" "$EXPORT/.maintenance.$$.tmp"
mv -f "$EXPORT/.maintenance.$$.tmp" "$EXPORT/maintenance.json"
cat "$TMP/report.json"
python3 - "$TMP/report.json" <<'PY'
import json,sys
r=json.load(open(sys.argv[1])); sys.exit(0 if all(r[s].get('integrity') is True and r[s].get('permissions') is True for s in ('panel','agent')) and r['agent'].get('totals_match') is True else 1)
PY
