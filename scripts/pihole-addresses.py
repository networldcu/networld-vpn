#!/usr/bin/env python3
"""Derive distinct static addresses; migrate only the staged environment."""
import ipaddress, os, pathlib, sys, tempfile, json, subprocess


def addresses(subnet, target):
    net = ipaddress.IPv4Network(subnet)
    ip = ipaddress.IPv4Address(target)
    if not 24 <= net.prefixlen <= 29 or not any(net.subnet_of(ipaddress.IPv4Network(x)) for x in ('10.0.0.0/8','172.16.0.0/12','192.168.0.0/16')):
        raise ValueError('Invalid private addon subnet')
    gateway = net.network_address + 1
    if ip not in net or ip in (net.network_address, net.broadcast_address, gateway):
        raise ValueError('Invalid Pi-hole address')
    return str(gateway), str(next(h for h in net.hosts() if h not in (gateway, ip)))


def migrate(path, inspect=False):
    path = pathlib.Path(path)
    text = path.read_text()
    def setting(key):
        values = [line.split('=',1)[1] for line in text.splitlines() if line.startswith(key+'=')]
        if len(values) != 1: raise ValueError('Missing or duplicate '+key)
        return values[0]
    if not any(line.startswith('COMPOSE_FILE=') and line.endswith(':compose.pihole.yml') for line in text.splitlines()): return
    subnet, target = setting('NWV_PIHOLE_SUBNET'), setting('NWV_PIHOLE_TARGET')
    gateway, agent = addresses(subnet, target)
    if ipaddress.IPv4Network(subnet).overlaps(ipaddress.IPv4Network(setting('VPN_NETWORK'))): raise ValueError('VPN/addon overlap')
    if inspect:
        raw = subprocess.check_output(['docker','network','inspect','networld-vpn_dns-addon'], text=True)
        n, = json.loads(raw)
        if n.get('Labels',{}).get('com.docker.compose.project') != 'networld-vpn' or n.get('Labels',{}).get('com.docker.compose.network') != 'dns-addon': raise ValueError('Unexpected addon network ownership')
        configs = n['IPAM']['Config']
        if len(configs)!=1 or configs[0].get('Subnet')!=subnet or configs[0].get('Gateway')!=gateway: raise ValueError('Unexpected addon IPAM; manual review required')
        if any(c.get('Name') not in ('networld-vpn-agent-1','networld-vpn-pihole-1') for c in (n.get('Containers') or {}).values()): raise ValueError('Foreign endpoint on addon network; no changes made')
    lines = [line for line in text.splitlines() if not line.startswith('NWV_PIHOLE_AGENT_IP=')]
    updated = '\n'.join(lines + ['NWV_PIHOLE_AGENT_IP='+agent])+'\n'
    fd, tmp = tempfile.mkstemp(prefix='.env-addresses-',dir=path.parent)
    try:
        with os.fdopen(fd,'w') as f: f.write(updated)
        os.replace(tmp,path)
    finally:
        if os.path.exists(tmp): os.unlink(tmp)
    print('Addon addresses: Pi-hole '+target+'; agent '+agent+'; existing bridge retained')

if __name__ == '__main__':
    try:
        if len(sys.argv)==3 and sys.argv[1]=='--migrate': migrate(sys.argv[2],True)
        elif len(sys.argv)==3: print(addresses(*sys.argv[1:])[1])
        else: raise ValueError('Usage: pihole-addresses.py SUBNET TARGET | --migrate STAGED_ENV')
    except (ValueError, OSError, KeyError, subprocess.CalledProcessError) as e: sys.exit(str(e))
