#!/usr/bin/env bash
# Read-only checks in separate processes; never send commands from the web panel.
set -Eeuo pipefail
umask 077
[[ $EUID == 0 ]] || { echo 'Run as root'; exit 1; }
cd /opt/networld-vpn
mode=${1:-check}
[[ $# -le 1 && $mode =~ ^(check|status|history)$ ]] || { echo 'Usage: maintenance.sh status | check | history'; exit 2; }
if [[ $mode != history ]]; then
  exec 8>/run/lock/networld-vpn-maintenance.lock
  flock -n 8 || { echo 'Maintenance already running; inspect: fuser -v /run/lock/networld-vpn-maintenance.lock' >&2; exit 1; }
fi
probe() { python3 scripts/bounded-exec.py "$@" 8>&-; }
trap 'exit 130' INT
trap 'exit 143' TERM
if [[ $mode == status ]]; then
  echo '[...] Containers / Contenedores'
  probe 15 docker compose ps
  services=$(probe 15 docker compose config --services)
  states=$(probe 15 docker compose ps --format json)
  python3 - "$services" "$states" <<'PYSTATE'
import json,sys
try: rows=json.loads(sys.argv[2]); rows=[rows] if isinstance(rows,dict) else rows
except json.JSONDecodeError: rows=[json.loads(s) for s in sys.argv[2].splitlines() if s.strip()]
active={r['Service'] for r in rows if r.get('State')=='running' and r.get('Health','') in ('','healthy',None)}
missing=set(sys.argv[1].splitlines())-active
if missing: sys.exit('Not running/healthy: '+', '.join(sorted(missing)))
PYSTATE
  echo '[...] Agent socket / Comunicación'
  probe 15 docker compose exec -T --interactive=false panel python -c 'import app; assert app.call("stats")["public"]; print("Agent socket OK")'
  if grep -q '^COMPOSE_FILE=.*:compose\.pihole\.yml$' .env; then
    echo '[...] Pi-hole DNS TCP/UDP'
    probe 15 docker compose exec -T --interactive=false panel python -c 'import app; s=app.call("pihole_status"); print(s); assert s["udp"] and s["tcp"]'
  fi
  echo 'Quick status complete / Estado rápido completado (no SQLite integrity check)'
  exit 0
fi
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
for row in rows: row['status']='completed'
by_stamp={(r['stamp'],r['source'],r['target']):r for r in rows}
p=pathlib.Path('/var/lib/networld-vpn/upgrade-attempts.tsv')
if p.is_file():
    for line in p.read_text().splitlines()[-100:]:
        fields=line.split('\t')
        if len(fields)!=5: continue
        stamp,source,target,status,phase=fields
        if re.fullmatch(r'\d{8}T\d{6}Z',stamp) and all(re.fullmatch(ver,v) for v in (source,target)) and status in ('completed','failed','recovered') and phase in ('prepare','snapshot','switch','verify','complete','recovery'):
            by_stamp[(stamp,source,target)]=dict(stamp=stamp,source=source,target=target,status=status,phase=phase)
pathlib.Path(sys.argv[1]).write_text(json.dumps(sorted(by_stamp.values(),key=lambda r:r['stamp'],reverse=True)[:100])+'\n')
PY
install -m 0640 -o root -g 10001 "$TMP/history.json" "$EXPORT/.upgrade-history.$$.tmp"
mv -f "$EXPORT/.upgrade-history.$$.tmp" "$EXPORT/upgrade-history.json"
[[ $mode != history ]] || exit 0
for svc in panel agent; do
    echo "[...] SQLite $svc (max 45s)" >&2
    if probe 45 docker compose exec -T --interactive=false "$svc" python -c "$(cat scripts/maintenance-probe.py)" "$svc" > "$TMP/$svc.json"; then
      if python3 - "$TMP/$svc.json" "$svc" <<'PYRESULT'
import json,sys
r=json.load(open(sys.argv[1])); sys.exit(0 if r.get('integrity') is True and r.get('permissions') is True and (sys.argv[2]!='agent' or r.get('totals_match') is True) else 1)
PYRESULT
      then echo "[OK] SQLite $svc" >&2; else echo "[FAIL] SQLite $svc" >&2; fi
    else
      echo "[FAIL] Check $svc" >&2; printf '{}\n' > "$TMP/$svc.json"
    fi
done
if grep -q '^COMPOSE_FILE=.*:compose\.pihole\.yml$' .env; then
  echo '[...] Pi-hole DNS TCP/UDP (max 15s)' >&2
  if ! probe 15 docker compose exec -T --interactive=false panel python -c 'import app,json; print(json.dumps(app.call("pihole_status")))' > "$TMP/pihole.json"; then printf '{"udp":false,"tcp":false}\n' > "$TMP/pihole.json"; fi
fi
python3 - "$TMP" <<'PY'
import json,pathlib,sys,datetime
p=pathlib.Path(sys.argv[1]); result={'utc':datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ'),'version':pathlib.Path('VERSION').read_text().strip(),'revision':pathlib.Path('REVISION').read_text().strip()}
for svc in ('panel','agent'):
    try:
        raw=json.loads((p/(svc+'.json')).read_text()); result[svc]=raw if isinstance(raw,dict) else {}
    except (ValueError, OSError): result[svc]={}
if (p/'pihole.json').is_file():
    try:
        raw=json.loads((p/'pihole.json').read_text()); result['pihole']={k:raw.get(k) is True for k in ('udp','tcp')}
    except (ValueError,AttributeError): result['pihole']={'udp':False,'tcp':False}
(p/'report.json').write_text(json.dumps(result)+'\n')
PY
install -m 0640 -o root -g 10001 "$TMP/report.json" "$EXPORT/.maintenance.$$.tmp"
mv -f "$EXPORT/.maintenance.$$.tmp" "$EXPORT/maintenance.json"
cat "$TMP/report.json"
python3 - "$TMP/report.json" <<'PY'
import json,sys
r=json.load(open(sys.argv[1])); sys.exit(0 if all(r[s].get('integrity') is True and r[s].get('permissions') is True for s in ('panel','agent')) and r['agent'].get('totals_match') is True and ('pihole' not in r or all(r['pihole'].values())) else 1)
PY
