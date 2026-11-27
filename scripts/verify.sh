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
docker compose exec -T panel python -c 'import app,time; print("Agent socket OK:", bool(app.call("stats")["public"])); now=int(time.time()); h=app.call("history",start=now-now%86400,end=now-now%86400+86400); print("History OK:", "totals" in h, "last_sample:",h["last_sample"]); q=app.call("quotas"); print("Quotas OK:","policies" in q)'
DOMAIN=$(sed -n 's/^PANEL_DOMAIN=//p' .env)
[[ $DOMAIN =~ ^[a-zA-Z0-9.-]+$ ]] || exit 1
printf '\n=== DNS / IPv4 ===\n'; getent ahostsv4 "$DOMAIN" || true
printf '\n=== Interfaces / routes ===\n'; ip -br -4 addr; ip -4 route
if grep -q '^COMPOSE_PROFILES=caddy$' .env; then
  printf '\n=== HTTPS loopback (SNI, certificate verification) ===\n'
  if curl -sS --max-time 8 --resolve "$DOMAIN:443:127.0.0.1" -o /dev/null -w 'HTTP %{http_code}\n' "https://$DOMAIN/login"; then
    printf '=== HTTPS LAN ===\n'
    while read -r address; do
      printf '%s: ' "$address"
      curl -sS --max-time 5 --resolve "$DOMAIN:443:$address" -o /dev/null -w 'HTTP %{http_code}\n' "https://$DOMAIN/login" || true
    done < <(ip -o -4 addr show scope global | awk '$2 !~ /^(docker|br-|veth)/ {split($4,a,"/"); print a[1]}')
  else echo 'Local TLS not yet verified; inspect Caddy logs.'; fi
else echo 'External proxy: verify HTTPS at its configured address.'; fi
printf '\n=== HTTPS via normal DNS ===\n'
if ! curl -sS --max-time 8 -o /dev/null -w 'HTTP %{http_code}\n' "https://$DOMAIN/login"; then
  echo 'DNS path failed. If local TLS succeeds, inspect DNS, routing or NAT reflection. No firewall changes applied.'
fi
