"""Read-only metrics, explicitly scoped to kernel/container filesystem."""
import os, shutil, socket, ssl, time
from pathlib import Path

def metrics():
    result={}
    try:
        result['load']=round(os.getloadavg()[0],2)
        result['cpus']=os.cpu_count()
        mem={line.split(':')[0]:int(line.split()[1])*1024 for line in Path('/proc/meminfo').read_text().splitlines() if ':' in line and len(line.split())>=2 and line.split()[1].isdigit()}
        result['ram_total']=mem['MemTotal']; result['ram_used']=mem['MemTotal']-mem['MemAvailable']
        result['uptime']=int(float(Path('/proc/uptime').read_text().split()[0]))
        d=shutil.disk_usage('/data');result['disk_total']=d.total;result['disk_used']=d.used
    except (OSError,ValueError,KeyError): pass
    return result

def certificate(domain):
    ctx=ssl.create_default_context()
    mode=os.getenv('TLS_PROXY','external')
    target='caddy' if mode in ('caddy','local','custom') else domain
    try:
        port=443 if target=='caddy' else int(os.getenv('PANEL_HTTPS_PORT','443'))
        ca=Path('/tls-trust/root.crt')
        if mode in ('local','custom') and ca.is_file(): ctx.load_verify_locations(cafile=str(ca))
        with socket.create_connection((target,port),timeout=4) as conn:
            with ctx.wrap_socket(conn,server_hostname=domain) as tls:
                cert=tls.getpeercert()
                return {'ok':True,'issuer':', '.join(v for part in cert['issuer'] for k,v in part if k in ('organizationName','commonName')),'start':cert['notBefore'],'end':cert['notAfter'],'days':int((ssl.cert_time_to_seconds(cert['notAfter'])-time.time())//86400),'tls':tls.version(),'target':target}
    except (OSError,ValueError): return {'ok':False,'target':target}
