"""Read-only checks; fail closed on unavailable host/Docker inspection."""
import ipaddress, json, os, subprocess, sys

def output(*args):
    return subprocess.check_output(args,text=True)

def port_busy(proto, port, containers):
    if output('ss','-H','-ltn' if proto=='tcp' else '-lun',f'sport = :{port}').strip():
        return True
    return any(str(b.get('HostPort'))==str(port) for c in containers
               for k, bindings in (c.get('NetworkSettings',{}).get('Ports') or {}).items()
               if k.endswith('/'+proto) for b in (bindings or []))

def overlaps(network, networks, routes):
    for r in routes:
        dest=r.get('dst','default')
        if dest!='default' and network.overlaps(ipaddress.IPv4Network(dest,strict=False)):
            yield 'host route '+dest
    for item in networks:
        for c in item.get('IPAM',{}).get('Config') or []:
            if not c.get('Subnet'): continue
            n=ipaddress.ip_network(c['Subnet'],strict=False)
            if n.version==4 and network.overlaps(n): yield 'Docker network '+item['Name']+' '+str(n)

def inspect(kind, ids):
    return json.loads(output('docker',kind,'inspect',*ids)) if ids else []

def main():
    mode=os.environ['PROXY']; udp=int(os.environ['VPN_PORT'])
    containers=inspect('container',output('docker','ps','-q').split())
    networks=inspect('network',output('docker','network','ls','-q').split())
    routes=json.loads(output('ip','-j','-4','route','show','table','all'))
    conflicts=list(overlaps(ipaddress.IPv4Network(os.environ['VPN_NETWORK']),networks,routes))
    ports=[('udp',udp)]+([('tcp',80),('tcp',443)] if mode=='caddy' else [('tcp',int(os.environ['PANEL_LOCAL_PORT'] if mode=='external' else os.environ['PANEL_HTTPS_PORT']))])
    conflicts += [f'{p.upper()} {n} occupied' for p,n in ports if port_busy(p,n,containers)]
    if conflicts: sys.exit('Preflight conflict: '+'; '.join(conflicts))
    print('Preflight OK: selected ports and visible IPv4 networks. Remote networks still require review.')

if __name__=='__main__':
    try: main()
    except (OSError,ValueError,subprocess.CalledProcessError,KeyError) as e: sys.exit('Preflight could not complete: '+str(e))
