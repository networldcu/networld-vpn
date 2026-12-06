#!/usr/bin/env python3
"""Read-only input and resource validation for the interactive installer."""
import ipaddress
import json
import re
import subprocess
import sys
from preflight import output, inspect, overlaps, port_busy

FQDN = r'(?=.{1,253}$)(?:[a-zA-Z0-9](?:[a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?\.)+[a-zA-Z](?:[a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?'


def containers():
    return inspect('container', output('docker', 'ps', '-q').split())


def valid_port(value, minimum=1024):
    if not re.fullmatch(r'[1-9][0-9]{0,4}', value) or not minimum <= int(value) <= 65535:
        raise ValueError(f'Port must be {minimum}–65535')
    return int(value)


def choose_port(proto, start, items):
    # Search common alternate ports first, then a bounded contiguous range.
    for port in dict.fromkeys([start, *range(start, min(start+100,65536)), *range(8443,8543)]):
        if not port_busy(proto, port, items):
            return port
    raise ValueError('No free suggested port; specify a free port manually')


def check_field(field, value):
    if field in ('domain','endpoint'):
        if field == 'endpoint':
            try: return str(ipaddress.IPv4Address(value))
            except ValueError: pass
        if not re.fullmatch(FQDN,value): raise ValueError('Invalid FQDN')
    elif field == 'network':
        n = ipaddress.IPv4Network(value)
        if not 20 <= n.prefixlen <= 29 or not any(n.subnet_of(ipaddress.IPv4Network(x)) for x in ('10.0.0.0/8','172.16.0.0/12','192.168.0.0/16')):
            raise ValueError('Use RFC1918 IPv4 /20–/29')
        conflicts = list(overlaps(n, inspect('network',output('docker','network','ls','-q').split()),json.loads(output('ip','-j','-4','route','show','table','all'))))
        if conflicts: raise ValueError('Network overlap: '+', '.join(conflicts))
    elif field == 'dns':
        value = ','.join(str(ipaddress.IPv4Address(x.strip())) for x in value.split(','))
    elif field == 'public-port': valid_port(value,443)
    else: raise ValueError('Unknown field')
    return value


def main(args):
    cmd,*rest=args
    if cmd == 'field': print(check_field(*rest))
    elif cmd == 'suggest':
        proto,start=rest; print(choose_port(proto,valid_port(start),containers()))
    elif cmd == 'check-port':
        proto,value=rest; port=valid_port(value)
        if port_busy(proto,port,containers()): raise ValueError(f'{proto.upper()} {port} occupied')
        print(port)
    elif cmd == 'acme':
        items=containers(); used=[str(x) for x in (80,443) if port_busy('tcp',x,items)]
        print(', '.join(used))
    else: raise ValueError('Unknown command')

if __name__=='__main__':
    try: main(sys.argv[1:])
    except (ValueError,OSError,subprocess.CalledProcessError,KeyError) as exc: sys.exit(str(exc))
