#!/usr/bin/env bash
set -Eeuo pipefail
strict=0
if [[ ${1:-} == --strict ]]; then strict=1; shift; fi
[[ $# == 0 ]] || { echo 'Usage: verify.sh [--strict]' >&2; exit 2; }
cd /opt/networld-vpn
printf 'NETWORLD VPN %s · %s\n' "$(cat VERSION)" "$(cat REVISION)"
docker compose config --quiet
docker compose ps
# Compare the running panel image, not merely host metadata.
if ! docker compose exec -T --interactive=false panel python -c 'import app,sys; print("Panel:",app.VERSION,app.REVISION); sys.exit(0 if (app.VERSION,app.REVISION)==tuple(sys.argv[1:]) else 1)' "$(cat VERSION)" "$(cat REVISION)"; then
  echo 'Panel identity mismatch / La versión o revisión del panel no coincide' >&2
  if ((strict)); then exit 1; fi
fi
docker compose exec -T --interactive=false agent wg show wg0 public-key
docker compose exec -T --interactive=false agent wg show wg0 listen-port
docker compose exec -T --interactive=false agent wg show wg0 peers
printf '\n=== Forwarding / handshake / host zone ===\n'
forward=$(docker compose exec -T --interactive=false agent cat /proc/sys/net/ipv4/ip_forward)
printf '%s\n' "$forward"
if ((strict)); then [[ $forward == 1 ]]; fi
docker compose exec -T --interactive=false agent wg show wg0 latest-handshakes
printf 'Host zone: %s\n' "$(bash scripts/host-zone.sh)"
docker compose exec -T --interactive=false panel python -c 'import app,time; s=app.call("stats"); print("Agent socket OK:", bool(s["public"])); print("Telemetry sample:",s.get("telemetry",{}).get("ts")); now=int(time.time()); h=app.call("history",start=now-now%86400,end=now-now%86400+86400); print("History OK:", "totals" in h, "last_sample:",h["last_sample"]); q=app.call("quotas"); print("Quotas OK:","policies" in q); import sys; sys.exit(0 if sys.argv[1]=="0" or (bool(s["public"]) and "totals" in h and isinstance(q.get("policies"),dict)) else 1)' "$strict"
DOMAIN=$(sed -n 's/^PANEL_DOMAIN=//p' .env)
[[ $DOMAIN =~ ^[a-zA-Z0-9.-]+$ ]] || exit 1
printf '\n=== DNS / IPv4 ===\n'; getent ahostsv4 "$DOMAIN" || true
printf '\n=== Interfaces / routes ===\n'; ip -br -4 addr; ip -4 route
MODE=$(sed -n 's/^NWV_TLS_MODE=//p' .env); MODE=${MODE:-external}
if grep -qx 'COMPOSE_PROFILES=caddy' .env && [[ $MODE == external ]]; then MODE=caddy; fi
PORT=$(sed -n 's/^PANEL_HTTPS_PORT=//p' .env); PORT=${PORT:-443}
[[ $PORT =~ ^[0-9]+$ ]] || exit 1
URL="https://$DOMAIN"; [[ $PORT == 443 ]] || URL+=":$PORT"
args=(); if [[ -f tls-trust/root.crt && ( $MODE == local || $MODE == custom ) ]]; then args+=(--cacert tls-trust/root.crt); fi
probe() {
  local code
  code=$(curl --noproxy '*' "${args[@]}" -sS --max-time 8 -o /dev/null -w '%{http_code}' "$@" "$URL/login") || return 1
  printf 'HTTP %s\n' "$code"
  [[ $code == 200 ]] || [[ $code == 403 && ${NWV_VERIFY_ALLOW_403:-0} == 1 ]]
}
if [[ $MODE != external ]]; then
  printf '\n=== HTTPS loopback (SNI, certificate verification) ===\n'
  if ! probe --resolve "$DOMAIN:$PORT:127.0.0.1"; then
    echo 'Local HTTPS not verified; inspect Caddy, CA and allowlist.' >&2
    if ((strict)); then exit 1; fi
  fi
else echo 'External proxy: verify HTTPS at configured address.'; fi
printf '\n=== HTTPS via normal DNS ===\n'
if ! probe; then
  echo 'DNS path failed or HTTP status unexpected; inspect DNS, routing, NAT reflection or allowlist.' >&2
  # Internal proxy verified locally; NAT reflection is not a requirement.
  if ((strict)) && [[ $MODE == external ]]; then exit 1; fi
fi
if ((strict)); then
  for svc in panel agent; do
    echo "[...] SQLite $svc (max 45s)" >&2
    result=$(python3 scripts/bounded-exec.py 45 docker compose exec -T --interactive=false "$svc" python -c "$(cat scripts/maintenance-probe.py)" "$svc" 8>&-)
    python3 - "$svc" "$result" <<'PYCODE'
import sys,json
s,r=sys.argv[1],json.loads(sys.argv[2]); print(s, 'integrity:', r.get('integrity'), 'permissions:', r.get('permissions'))
if not (r.get('integrity') is True and r.get('permissions') is True and (s!='agent' or r.get('totals_match') is True)): sys.exit(1)
PYCODE
  done
  if grep -q '^COMPOSE_FILE=.*:compose\.pihole\.yml$' .env; then
    python3 scripts/bounded-exec.py 15 docker compose exec -T --interactive=false panel python -c 'import app; s=app.call("pihole_status"); assert s["udp"] and s["tcp"]' 8>&-
  fi
fi
echo 'Expected HTTP 200. Explicit NWV_VERIFY_ALLOW_403=1 accepts a known IP allowlist. No TLS validation bypass used.'
