#!/usr/bin/env bash
set -Eeuo pipefail
[[ ${GITHUB_ACTIONS:-} == true && ( ${GITHUB_REPOSITORY:-} == networldcu/networld-vpn || ${GITHUB_REPOSITORY:-} == networldcu/networld-vpn-dev ) && ${RUNNER_ENVIRONMENT:-} == github-hosted ]] || { echo 'Only GitHub-hosted project CI'; exit 1; }
cd "$(dirname "$0")/.."
export COMPOSE_PROFILES=caddy NWV_TLS_MODE=local PANEL_HTTPS_PORT=18443 VPN_PORT=51821
mkdir -p tls-trust
sudo install -d -m 0750 -o root -g 10001 /var/lib/networld-vpn/exports
cmd=(docker compose -p nwv-ci -f docker-compose.yml -f compose.local.yml --env-file .env.example)
cleanup() { "${cmd[@]}" down -v --remove-orphans >/dev/null 2>&1 || true; }
trap cleanup EXIT
PANEL_PORTAL_ALLOWED_CIDRS='127.0.0.1/32 ::1/128' "${cmd[@]}" up -d --no-build --wait --wait-timeout 150
"${cmd[@]}" exec -T agent wg show wg0 public-key >/dev/null
docker inspect "$("${cmd[@]}" ps -q caddy)" | python3 -c 'import json,sys; c=json.load(sys.stdin)[0]["HostConfig"]; assert {x.removeprefix("CAP_") for x in c["CapDrop"]}=={"ALL"} and {x.removeprefix("CAP_") for x in c["CapAdd"]}=={"NET_BIND_SERVICE"} and any(x.replace("=",":")=="no-new-privileges:true" for x in c["SecurityOpt"])'
"${cmd[@]}" exec -T panel python -c 'import app; s=app.call("accounting_status"); assert s["status"] in ("unknown","ok")'
"${cmd[@]}" exec -T panel python -c 'import app,sys; assert (app.VERSION,app.REVISION)==tuple(sys.argv[1:])' "$(cat VERSION)" "$(cat REVISION)"
"${cmd[@]}" exec -T panel python -c 'import app,time; s=app.call("stats"); assert s["public"]; h=app.call("history",start=0,end=86400); assert "totals" in h; assert "policies" in app.call("quotas")'
"${cmd[@]}" exec -T caddy cat /data/caddy/pki/authorities/local/root.crt > tls-trust/root.crt
curl --fail --silent --show-error --max-time 15 --cacert tls-trust/root.crt --resolve vpn.example.org:18443:127.0.0.1 https://vpn.example.org:18443/login >/dev/null
# Actual TLS request through Caddy: verify client-supplied IP headers are overwritten.
"${cmd[@]}" exec -T panel python - restricted < tests/auth-proxy-smoke.py
# Verify the inverse allowlists with a real TLS connection in the isolated CI stack.
# Docker's "Started" does not guarantee that Caddy has opened its TLS listener.
source tests/wait-ci-https.sh
connection=(--cacert tls-trust/root.crt --resolve vpn.example.org:18443:127.0.0.1)
probe=(curl --silent --show-error --max-time 10 "${connection[@]}" -o /dev/null -w '%{http_code}')
PANEL_ALLOWED_CIDRS=192.0.2.0/24 PANEL_PORTAL_ALLOWED_CIDRS='0.0.0.0/0 ::/0' "${cmd[@]}" up -d --no-build --no-deps --force-recreate --wait --wait-timeout 120 caddy
nwv_ci_wait_https "${connection[@]}" https://vpn.example.org:18443/static/style.css
[[ $("${probe[@]}" https://vpn.example.org:18443/portal) == 200 ]]
[[ $("${probe[@]}" https://vpn.example.org:18443/static/style.css) == 200 ]]
[[ $("${probe[@]}" https://vpn.example.org:18443/login) == 403 ]]
echo 'Inverse portal/admin allowlists: OK'
"${cmd[@]}" up -d --no-build --no-deps --force-recreate --wait --wait-timeout 120 caddy
nwv_ci_wait_https "${connection[@]}" https://vpn.example.org:18443/static/style.css
[[ $("${probe[@]}" https://vpn.example.org:18443/login) == 200 ]]
"${cmd[@]}" exec -T panel python - < tests/auth-proxy-smoke.py
echo 'Original portal/admin allowlists restored: OK'
# Exercise actual audited-image archive tool with a disposable volume and UID/mode preservation.
source scripts/archive-helper.sh
archive_id=$(docker inspect --format '{{.Image}}' "$("${cmd[@]}" ps -q agent)")
archive_work=$(mktemp -d)
archive_vol=$(docker volume create)
archive_cleanup() { docker volume rm "$archive_vol" >/dev/null 2>&1 || true; sudo rm -rf -- "$archive_work"; cleanup; }
trap archive_cleanup EXIT
nwv_archive -v "$archive_vol:/target" --entrypoint /bin/sh "$archive_id" -ec 'printf fixture > /target/test; chown 10001:10001 /target/test; chmod 600 /target/test'
nwv_archive -v "$archive_vol:/source:ro" -v "$archive_work:/out" --entrypoint /bin/tar "$archive_id" --numeric-owner -czf /out/fixture.tar.gz -C /source .
nwv_archive -v "$archive_vol:/target" -v "$archive_work:/in:ro" --entrypoint /bin/sh "$archive_id" -ec 'rm /target/test; tar --numeric-owner -xzf /in/fixture.tar.gz -C /target; test "$(cat /target/test)" = fixture; test "$(stat -c %u:%g:%a /target/test)" = 10001:10001:600'
docker volume rm "$archive_vol" >/dev/null
sudo rm -rf -- "$archive_work"
trap cleanup EXIT
for svc in panel agent; do
  "${cmd[@]}" exec -T "$svc" python - "$svc" < scripts/maintenance-probe.py | python3 -c 'import json,sys;r=json.load(sys.stdin);assert r["integrity"] and r["permissions"] and r.get("totals_match",True)'
done
# Restart and ensure same WireGuard identity; no simulated packets or external clients.
key=$("${cmd[@]}" exec -T agent wg show wg0 public-key)
"${cmd[@]}" stop
"${cmd[@]}" up -d --no-build --wait --wait-timeout 150
[[ $("${cmd[@]}" exec -T agent wg show wg0 public-key) == "$key" ]]
# Actual source-built Pi-hole in isolated CI only. Audit remains separate.
# Check the formerly conflicting stop/start sequence repeatedly and both IPs.
docker build --pull -t nwv-ci-pihole:local ./pihole
export NWV_PIHOLE_IMAGE=nwv-ci-pihole:local NWV_PIHOLE_SUBNET=172.31.254.0/29 NWV_PIHOLE_TARGET=172.31.254.2 NWV_PIHOLE_AGENT_IP=172.31.254.3 NWV_PIHOLE_PASSWORD=ci-fixture-only-not-a-deployment NWV_PIHOLE_ADMIN_PORT=18081
cmd+=( -f compose.pihole.yml )
"${cmd[@]}" up -d --no-build --wait --wait-timeout 150
for i in 1 2; do
  "${cmd[@]}" stop
  "${cmd[@]}" up -d --no-build --wait --wait-timeout 150
  docker network inspect nwv-ci_dns-addon | python3 -c 'import json,sys; n=json.load(sys.stdin)[0]; a={v["Name"]:v["IPv4Address"] for v in n["Containers"].values()}; assert a=={"nwv-ci-agent-1":"172.31.254.3/29","nwv-ci-pihole-1":"172.31.254.2/29"},a'
  [[ $("${cmd[@]}" exec -T agent wg show wg0 public-key) == "$key" ]]
  # DNS may need a few seconds after container health checks.
  for attempt in {1..8}; do
    if "${cmd[@]}" exec -T --interactive=false panel python -c 'import app; s=app.call("pihole_status"); assert s["udp"] and s["tcp"]'; then break; fi
    [[ $attempt != 8 ]] || exit 1
    sleep 3
  done
done
# R2: exercise the isolated online snapshot helper with live agent SQLite.
# Full Pi-hole/Caddy backup and restore remain mandatory lab checks.
snap=$(mktemp -d)
cleanup_r2() { sudo rm -rf -- "$snap"; cleanup; }
trap cleanup_r2 EXIT
helper=$(docker inspect --format '{{.Image}}' "$("${cmd[@]}" ps -q agent)")
agent_id=$("${cmd[@]}" ps -q agent); dns_id=$("${cmd[@]}" ps -q pihole)
agent_started=$(docker inspect --format '{{.State.StartedAt}}' "$agent_id")
dns_started=$(docker inspect --format '{{.State.StartedAt}}' "$dns_id")
"${cmd[@]}" stop panel
for vol in panel-data agent-data; do
  mkdir -m 700 "$snap/$vol"
  source_mount="type=volume,source=nwv-ci_$vol,target=/source,readonly"
  owner_caps=()
  if [[ $vol == agent-data || $vol == pihole-data ]]; then
    # Live SQLite readers need WAL/SHM coordination on the original filesystem.
    source_mount="${source_mount%,readonly}"
    owner_caps=(--cap-add SETUID --cap-add SETGID)
  fi
  echo "Online snapshot: $vol" >&2
  docker run --rm --pull never --network none --read-only --cap-drop ALL \
    --cap-add DAC_OVERRIDE --cap-add CHOWN --cap-add FOWNER "${owner_caps[@]}" --security-opt no-new-privileges \
    --user 0:0 --mount "$source_mount" \
    --mount "type=bind,source=$PWD/scripts/hot-snapshot.py,target=/snapshot.py,readonly" \
    --mount "type=bind,source=$snap/$vol,target=/out" --entrypoint python "$helper" \
    /snapshot.py /source "/out/$vol.tar.gz" "$vol"
done
"${cmd[@]}" up -d --no-deps --no-build --wait --wait-timeout 120 panel
sudo python3 scripts/validate-backup.py "$snap/panel-data/panel-data.tar.gz" "$snap/agent-data/agent-data.tar.gz"
[[ $(docker inspect --format '{{.State.StartedAt}}' "$agent_id") == "$agent_started" ]]
[[ $(docker inspect --format '{{.State.StartedAt}}' "$dns_id") == "$dns_started" ]]
[[ $("${cmd[@]}" exec -T agent wg show wg0 public-key) == "$key" ]]
"${cmd[@]}" exec -T --interactive=false panel python -c 'import app; s=app.call("pihole_status"); assert s["udp"] and s["tcp"]'
