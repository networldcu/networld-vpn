#!/usr/bin/env python3
"""Verify private Pi-hole TLS with the exported CA; export aggregate status only."""
import datetime, ipaddress, json, os, pathlib, re, socket, ssl, sys, tempfile, time

def inspect(domain,target,ca):
    if not re.fullmatch(r'(?=.{1,253}$)(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?',domain): raise ValueError('Invalid domain')
    ipaddress.IPv4Address(target)
    if not ca.is_file() or ca.is_symlink(): raise ValueError('CA missing')
    ctx=ssl.create_default_context(cafile=str(ca))
    with socket.create_connection((target,443),timeout=5) as conn:
        with ctx.wrap_socket(conn,server_hostname=domain) as tls:
            cert=tls.getpeercert()
            return {'ok':True,'days':int((ssl.cert_time_to_seconds(cert['notAfter'])-time.time())//86400)}

def run(root,exports):
    env=dict(line.split('=',1) for line in (root/'.env').read_text().splitlines() if '=' in line and not line.startswith('#'))
    domain=env.get('NWV_PIHOLE_HTTPS_DOMAIN','')
    if not domain: return 0
    result={'ok':False,'days':None}
    try: result=inspect(domain,env.get('NWV_PIHOLE_TARGET',''),exports/'pihole-ca.crt')
    except (OSError,ValueError,KeyError): pass
    result['utc']=datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ');result['domain']=domain
    fd,path=tempfile.mkstemp(prefix='.pihole-cert-',dir=exports)
    try:
        with os.fdopen(fd,'w') as f: json.dump(result,f); f.write('\n')
        os.chown(path,0,10001);os.chmod(path,0o640);os.replace(path,exports/'pihole-cert.json')
    finally:
        if os.path.exists(path): os.unlink(path)
    print('Pi-hole certificate:', 'verified' if result['ok'] else 'unverified', 'days:',result['days'])
    return 0 if result['ok'] else 1

if __name__=='__main__':
    if os.geteuid()!=0: sys.exit(1)
    sys.exit(run(pathlib.Path('/opt/networld-vpn'),pathlib.Path('/var/lib/networld-vpn/exports')))
