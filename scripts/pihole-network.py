#!/usr/bin/env python3
"""Validate a private, non-overlapping IPv4 bridge and loopback admin port."""
import ipaddress, json, sys, subprocess
from preflight import inspect, output, overlaps, port_busy

def choose(subnet, vpn, networks, routes):
    net=ipaddress.IPv4Network(subnet)
    if not any(net.subnet_of(ipaddress.IPv4Network(x)) for x in ('10.0.0.0/8','172.16.0.0/12','192.168.0.0/16')) or not 24<=net.prefixlen<=29:
        raise ValueError('Use a private /24 through /29 subnet')
    if net.overlaps(ipaddress.IPv4Network(vpn)) or list(overlaps(net,networks,routes)): raise ValueError('Network overlap')
    return str(net),str(net.network_address+2)

if __name__=='__main__':
    try:
        subnet,vpn,port=sys.argv[1:]; port=int(port)
        if not 1024<=port<=65535: raise ValueError('Invalid admin port')
        if port_busy('tcp',port,inspect('container',output('docker','ps','-q').split())): raise ValueError('Admin port already in use')
        net,ip=choose(subnet,vpn,inspect('network',output('docker','network','ls','-q').split()),json.loads(output('ip','-j','-4','route','show','table','all')))
        print(net); print(ip)
    except (OSError,ValueError,KeyError,subprocess.CalledProcessError) as exc: sys.exit(str(exc))
