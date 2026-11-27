#!/usr/bin/env bash
set -Eeuo pipefail
cd /opt/networld-vpn
printf 'NETWORLD VPN %s\n' "$(cat VERSION)"
docker compose config --quiet
docker compose ps
docker compose exec -T agent wg show wg0 public-key
docker compose exec -T agent wg show wg0 listen-port
docker compose exec -T agent wg show wg0 peers
printf '\n=== Forwarding / handshake / host zone ===\n'
docker compose exec -T agent cat /proc/sys/net/ipv4/ip_forward
docker compose exec -T agent wg show wg0 latest-handshakes
printf 'Host zone: %s\n' "$(bash scripts/host-zone.sh)"
docker compose exec -T panel python -c 'import app,time; s=app.call("stats"); print("Agent socket OK:", bool(s["public"])); print("Telemetry sample:",s.get("telemetry",{}).get("ts")); now=int(time.time()); h=app.call("history",start=now-now%86400,end=now-now%86400+86400); print("History OK:", "totals" in h, "last_sample:",h["last_sample"]); q=app.call("quotas"); print("Quotas OK:","policies" in q)'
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
probe() { curl "${args[@]}" -sS --max-time 8 -o /dev/null -w 'HTTP %{http_code}\n' "$@" "$URL/login"; }
if [[ $MODE != external ]]; then
  printf '\n=== HTTPS loopback (SNI, certificate verification) ===\n'
  probe --resolve "$DOMAIN:$PORT:127.0.0.1" || echo 'Local TLS not verified; inspect Caddy and CA.'
else echo 'External proxy: verify HTTPS at configured address.'; fi
printf '\n=== HTTPS via normal DNS ===\n'
probe || echo 'DNS path failed; inspect DNS, routing or NAT reflection. No firewall changes applied.'
echo 'Expected HTTP 200; 403 may indicate the configured IP allowlist. No TLS validation bypass used.'
