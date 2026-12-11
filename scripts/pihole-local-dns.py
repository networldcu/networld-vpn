#!/usr/bin/env python3
"""Add only the selected private hostname; never replace existing DNS records."""
import ipaddress, json, re, subprocess, sys, time, tomllib


def merge(config, domain, address):
    domain = domain.lower().rstrip('.')
    if not re.fullmatch(r'(?=.{1,253}$)(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?', domain):
        raise ValueError('Invalid DNS name')
    address = str(ipaddress.IPv4Address(address))
    dns = config['dns']
    hosts = dns['hosts']
    if not isinstance(hosts, list) or not all(isinstance(x, str) for x in hosts):
        raise ValueError('Unexpected DNS hosts format')
    for entry in dns.get('cnameRecords', []):
        if entry.split(',')[0].strip().lower().rstrip('.') == domain:
            raise ValueError('Existing CNAME conflict; review manually')
    matching = False
    for entry in hosts:
        parts = entry.split('#', 1)[0].split()
        if domain in [x.lower().rstrip('.') for x in parts[1:]]:
            if parts[0] != address:
                raise ValueError('Existing DNS record conflict; review manually')
            matching = True
    return hosts if matching else hosts + [f'{address} {domain}']


def exec_pihole(*args):
    return subprocess.check_output(['docker','compose','exec','-T','-u','0','pihole',*args], stderr=subprocess.DEVNULL, text=True, timeout=30)


def read_config():
    return tomllib.loads(exec_pihole('cat','/etc/pihole/pihole.toml'))


def set_hosts(hosts):
    exec_pihole('pihole-FTL','--config','dns.hosts',json.dumps(hosts,ensure_ascii=False))


def reload_dns():
    # FTL persists dns.hosts before its running resolver necessarily sees it.
    exec_pihole('pihole', 'reloaddns')


def configure(domain,address):
    config = read_config()
    old = config['dns']['hosts']
    new = merge(config,domain,address)
    changed = new != old
    try:
        if changed: set_hosts(new)
        # Reload even when the record already exists: the live cache may be stale.
        reload_dns()
        # Query the actual FTL listener; require the exact single A answer.
        for _ in range(10):
            try:
                result = exec_pihole('dig','+short','+time=2','+tries=1','@127.0.0.1',domain,'A').split()
                if result == [address]: return
            except subprocess.SubprocessError: pass
            time.sleep(2)
        raise ValueError('Local DNS resolution not confirmed')
    except Exception:
        if changed:
            try:
                if read_config()['dns']['hosts'] == new:
                    set_hosts(old)
                    reload_dns()
                else:
                    print('DNS recovery not confirmed; inspect Local DNS.',file=sys.stderr)
            except Exception: print('DNS recovery not confirmed; inspect Local DNS.',file=sys.stderr)
        raise


if __name__=='__main__':
    try: configure(*sys.argv[1:])
    except ValueError as exc:
        # Only known, non-secret diagnoses are displayed.
        safe={'Invalid DNS name','Unexpected DNS hosts format','Existing CNAME conflict; review manually','Existing DNS record conflict; review manually','Local DNS resolution not confirmed'}
        sys.exit('Private DNS setup failed / Configuración DNS privada no confirmada: '+(str(exc) if str(exc) in safe else 'Invalid DNS settings'))
    except (KeyError,TypeError,OSError,subprocess.SubprocessError): sys.exit('Private DNS setup failed / Configuración DNS privada no confirmada: check FTL status and logs')
