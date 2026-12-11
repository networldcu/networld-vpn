#!/usr/bin/env python3
"""Inventory host IPv4 destinations before deploying the isolated VPN agent.
No host firewall changes. Never source the deployment .env as shell code.
"""
import ipaddress, json, os, pathlib, subprocess, sys, tempfile


def output(*args, timeout=20):
    return subprocess.check_output(args, text=True, timeout=timeout)


def inventory(addresses, networks, aliases=()):
    protected = set()
    for iface in addresses:
        for item in iface.get('addr_info', []):
            if item.get('family') == 'inet':
                protected.add(ipaddress.IPv4Network(item['local'] + '/32'))
    for network in networks:
        for item in network.get('IPAM', {}).get('Config') or []:
            if item.get('Subnet'):
                net = ipaddress.ip_network(item['Subnet'], strict=False)
                if net.version == 4:
                    if net.prefixlen == 0: raise ValueError('Unexpected Docker default network')
                    protected.add(net)
    for alias in aliases:
        protected.add(ipaddress.IPv4Network(str(ipaddress.IPv4Address(alias)) + '/32'))
    return sorted(protected, key=lambda n: (int(n.network_address), n.prefixlen))


def update(path):
    rows = path.read_text().splitlines()
    names = {row.split('=',1)[1] for row in rows if row.startswith(('PANEL_DOMAIN=', 'VPN_ENDPOINT='))}
    addresses = json.loads(output('ip','-j','-4','addr','show'))
    ids = output('docker','network','ls','-q').split()
    networks = json.loads(output('docker','network','inspect',*ids)) if ids else []
    aliases = set()
    for name in sorted(names):
        try:
            aliases.add(str(ipaddress.IPv4Address(name)))
        except ValueError:
            try:
                aliases.update(line.split()[0] for line in output('getent','ahostsv4',name,timeout=5).splitlines() if line.split())
            except (subprocess.SubprocessError, OSError):
                print('Network guard: public endpoint DNS unavailable; host addresses still protected. Refresh after DNS changes.', file=sys.stderr)
    if not any(i.get('family')=='inet' for a in addresses for i in a.get('addr_info', [])):
        raise ValueError('Host IPv4 inventory unavailable')
    protected = inventory(addresses, networks, aliases)
    if len(protected) > 4096: raise ValueError('Too many protected destinations')
    rows = [row for row in rows if not row.startswith('NWV_PROTECTED_DESTINATIONS=')]
    rows.append('NWV_PROTECTED_DESTINATIONS='+','.join(map(str,protected)))
    fd, name = tempfile.mkstemp(prefix='.env-guard-', dir=path.parent)
    try:
        with os.fdopen(fd,'w') as out: out.write('\n'.join(rows)+'\n')
        os.chmod(name,0o600); os.replace(name,path)
    finally:
        pathlib.Path(name).unlink(missing_ok=True)
    print(f'Network guard: {len(protected)} protected host/Docker/endpoint networks.')


if __name__ == '__main__':
    try:
        if len(sys.argv)!=2: raise ValueError('Usage: host-network-guard.py .env')
        update(pathlib.Path(sys.argv[1]))
    except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError) as exc:
        sys.exit('Network guard inventory failed: '+str(exc))
