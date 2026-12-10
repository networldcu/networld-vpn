#!/usr/bin/env bash
set -Eeuo pipefail
cd "$(dirname "$0")/.."
work=$(mktemp -d); trap 'rm -rf -- "$work"' EXIT
cp .env.example "$work/env"
# Use explicit flags so the developer .env cannot change the mode.
for mode in caddy local custom manual external; do
  args=(-f docker-compose.yml --env-file "$work/env")
  [[ $mode == caddy ]] || args+=(-f "compose.$mode.yml")
  if [[ $mode == external ]]; then profile=; else profile=caddy; fi
  COMPOSE_PROFILES="$profile" NWV_TLS_MODE="$mode" PANEL_HTTPS_PORT=8443 docker compose "${args[@]}" config --format json > "$work/$mode.json"
  python3 - "$mode" "$work/$mode.json" <<'PY'
import json,sys
mode=sys.argv[1]; s=json.load(open(sys.argv[2]))['services']
if mode=='external':
    assert 'caddy' not in s
    assert [(p.get('host_ip'),str(p['published']),p['target']) for p in s['panel']['ports']]==[('127.0.0.1','18080',8080)]
else:
    ports={(str(p['published']),p['target']) for p in s['caddy']['ports']}
    assert ports==({('80',80),('443',443)} if mode=='caddy' else {('8443',443)})
    assert not s['panel'].get('ports')
    if mode!='caddy':
        assert len([v for v in s['caddy']['volumes'] if v['target']=='/etc/caddy/Caddyfile'])==1
        if mode!='manual': assert any(v['target']=='/tls-trust' and v['read_only'] for v in s['panel']['volumes'])
        assert not any(v['target']=='/certs' for v in s['panel']['volumes'])
PY
done
mkdir "$work/certs"
openssl req -x509 -newkey rsa:2048 -nodes -days 2 -subj /CN=vpn.example.org -addext 'subjectAltName=DNS:vpn.example.org' -keyout "$work/certs/key.pem" -out "$work/certs/fullchain.pem" >/dev/null 2>&1
image=${NWV_TEST_CADDY_IMAGE:-networld-vpn-caddy:latest}
if [[ -z ${NWV_TEST_CADDY_IMAGE:-} ]]; then
  docker build --pull -t "$image" ./caddy
fi
cat "$work/certs/fullchain.pem" "$work/certs/key.pem" > "$work/certs/nwv-manual.pem"
for file in Caddyfile Caddyfile.local Caddyfile.custom Caddyfile.manual; do
  docker run --rm --network none -e PANEL_DOMAIN=vpn.example.org -e 'PANEL_ALLOWED_CIDRS=0.0.0.0/0 ::/0' -v "$PWD/$file:/etc/caddy/Caddyfile:ro" -v "$work/certs:/certs:ro" -v "$work/certs/nwv-manual.pem:/data/nwv-manual.pem:ro" "$image" caddy validate --config /etc/caddy/Caddyfile --adapter caddyfile
done
for mode in caddy local custom manual external; do
  args=(-f docker-compose.yml --env-file "$work/env")
  [[ $mode == caddy ]] || args+=(-f "compose.$mode.yml")
  args+=(-f compose.pihole.yml)
  if [[ $mode == external ]]; then profile=; else profile=caddy; fi
  COMPOSE_PROFILES="$profile" NWV_TLS_MODE="$mode" NWV_PIHOLE_SUBNET=172.31.254.0/29 NWV_PIHOLE_TARGET=172.31.254.2 NWV_PIHOLE_AGENT_IP=172.31.254.3 NWV_PIHOLE_PASSWORD=fixture-only NWV_PIHOLE_IMAGE=ghcr.io/networldcu/networld-vpn-pihole@sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa docker compose "${args[@]}" config --format json > "$work/pihole-$mode.json"
  python3 - "$work/pihole-$mode.json" <<'PY'
import json,sys
s=json.load(open(sys.argv[1]))['services']; p=s['pihole']
assert [(x.get('host_ip'),int(x['published']),x['target']) for x in p['ports']]==[('127.0.0.1',18081,80)]
assert set(s['agent']['networks'])=={'vpn-egress','dns-addon'} and s['agent']['networks']['vpn-egress']['gw_priority']==100
assert s['agent']['networks']['dns-addon']['ipv4_address']=='172.31.254.3' and p['networks']['dns-addon']['ipv4_address']=='172.31.254.2'
assert s['agent']['depends_on']['pihole']['condition']=='service_started' and s['agent']['depends_on']['pihole']['required'] is False
assert 'dns-addon' not in s['panel']['networks'] and set(p['networks'])=={'dns-addon'}
assert not p.get('privileged') and p['environment']['FTLCONF_dhcp_active']=='false'
PY
done

# R1: private HTTPS overlay must not publish a new host port or grant Docker access.
COMPOSE_PROFILES=caddy NWV_PIHOLE_HTTPS_DOMAIN=dns.example.org NWV_PIHOLE_WEB_PORTS=80,443s NWV_PIHOLE_SUBNET=172.31.254.0/29 NWV_PIHOLE_TARGET=172.31.254.2 NWV_PIHOLE_AGENT_IP=172.31.254.3 NWV_PIHOLE_PASSWORD=fixture-only NWV_PIHOLE_IMAGE=ghcr.io/networldcu/networld-vpn-pihole@sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa docker compose -f docker-compose.yml -f compose.pihole-https.yml -f compose.pihole.yml --env-file "$work/env" config --format json > "$work/pihole-https.json"
python3 - "$work/pihole-https.json" <<'PYCODE'
import json,sys
s=json.load(open(sys.argv[1]))['services']; p=s['pihole']
assert [(x.get('host_ip'),int(x['published']),x['target']) for x in p['ports']]==[('127.0.0.1',18081,80)]
assert p['environment']['FTLCONF_webserver_port']=='80,443s'
assert p['environment']['FTLCONF_webserver_domain']=='dns.example.org'
assert p['environment']['FTLCONF_webserver_tls_cert']=='/etc/pihole/nwv-admin.pem'
assert s['agent']['environment']['NWV_PIHOLE_HTTPS_DOMAIN']=='dns.example.org'
assert any(v['target']=='/run/nwv-pihole-control' and v['read_only'] for v in s['panel']['volumes'])
assert all('docker.sock' not in str(v) for v in s['panel']['volumes'])
PYCODE
# R4: Compose must preserve quoted password characters without interpolation.
cp "$work/env" "$work/password-env"
printf "NWV_PIHOLE_PASSWORD='%s'\n" 'Fixture@#!%+=.,:?-123' >> "$work/password-env"
COMPOSE_PROFILES=caddy NWV_PIHOLE_SUBNET=172.31.254.0/29 NWV_PIHOLE_TARGET=172.31.254.2 NWV_PIHOLE_AGENT_IP=172.31.254.3 NWV_PIHOLE_IMAGE=ghcr.io/networldcu/networld-vpn-pihole@sha256:aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa docker compose -f docker-compose.yml -f compose.pihole.yml --env-file "$work/password-env" config --format json > "$work/password.json"
python3 - "$work/password.json" <<'PYCODE'
import json,sys
assert json.load(open(sys.argv[1]))['services']['pihole']['environment']['FTLCONF_webserver_api_password']=='Fixture@#!%+=.,:?-123'
PYCODE
