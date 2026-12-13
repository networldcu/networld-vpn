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
    target='caddy' if mode in ('caddy','local','custom','manual') else domain
    try:
        port=443 if target=='caddy' else int(os.getenv('PANEL_HTTPS_PORT','443'))
        ca=Path('/tls-trust/root.crt')
        if mode in ('local','custom') and ca.is_file(): ctx.load_verify_locations(cafile=str(ca))
        with socket.create_connection((target,port),timeout=4) as conn:
            with ctx.wrap_socket(conn,server_hostname=domain) as tls:
                cert=tls.getpeercert()
                return {'ok':True,'issuer':', '.join(v for part in cert['issuer'] for k,v in part if k in ('organizationName','commonName')),'start':cert['notBefore'],'end':cert['notAfter'],'days':int((ssl.cert_time_to_seconds(cert['notAfter'])-time.time())//86400),'lifetime_days':(ssl.cert_time_to_seconds(cert['notAfter'])-ssl.cert_time_to_seconds(cert['notBefore']))/86400,'tls':tls.version(),'target':target}
    except (OSError,ValueError): return {'ok':False,'target':target}

# Only a fixed schema of aggregate fields crosses from host export to the panel.
def read_export(name, root=Path('/exports')):
    import json
    try:
        p=root/name
        if p.is_symlink() or p.stat().st_size>256*1024: return None
        with p.open() as f: return json.load(f)
    except (OSError,ValueError,TypeError): return None

def upgrade_history(root=Path('/exports')):
    import re
    rows=read_export('upgrade-history.json',root)
    if not isinstance(rows,list): return []
    version=r'\d+\.\d+\.\d+(?:-(beta|rc)\.\d+)?'
    return [{**{k:row[k] for k in ('stamp','source','target')},'status':row.get('status') if row.get('status') in ('completed','failed','recovered') else 'completed','phase':row.get('phase') if row.get('phase') in ('prepare','snapshot','switch','verify','complete','recovery') else None} for row in rows[:100] if isinstance(row,dict) and all(isinstance(row.get(k),str) for k in ('stamp','source','target')) and re.fullmatch(r'\d{8}T\d{6}Z',row['stamp']) and all(re.fullmatch(version,row[k]) for k in ('source','target'))]

def maintenance(data,root=Path('/exports')):
    import datetime, re
    report={'panel_bytes':None,'backup_bytes':None,'backup_count':None,'backup_status':None,'backup_utc':None,'backup_age_hours':None,'host_check':None,'history':upgrade_history(root)}
    def size(p):
        return p.stat().st_size if p.is_file() and not p.is_symlink() else 0
    try: report['panel_bytes']=sum(size(data/('vpn.sqlite3'+suffix)) for suffix in ('','-wal','-shm'))
    except OSError: pass
    try:
        files=[p for p in root.glob('networld-vpn-*.tar.gz.gpg') if p.is_file() and not p.is_symlink()]
        report['backup_count']=len(files); report['backup_bytes']=sum(size(p) for p in files)
    except OSError: pass
    def utc(s):
        try: return datetime.datetime.strptime(s,'%Y-%m-%dT%H:%M:%SZ').strftime('%Y-%m-%dT%H:%M:%SZ')
        except (ValueError,TypeError): return None
    backup=read_export('status.json',root)
    if isinstance(backup,dict):
        report['backup_status']=backup.get('status') if backup.get('status') in ('ok','failed') else None
        report['backup_utc']=utc(backup.get('utc'))
        if report['backup_status']=='ok' and report['backup_utc']:
            stamp=datetime.datetime.strptime(report['backup_utc'],'%Y-%m-%dT%H:%M:%SZ').replace(tzinfo=datetime.timezone.utc)
            age=(datetime.datetime.now(datetime.timezone.utc)-stamp).total_seconds()
            if age>=0: report['backup_age_hours']=int(age//3600)
    verified=read_export('backup-verify.json',root)
    report['backup_verify']=None
    if isinstance(verified,dict) and verified.get('status') in ('ok','failed','offline_required') and utc(verified.get('utc')):
        report['backup_verify']={'status':verified['status'],'utc':utc(verified['utc'])}
    check=read_export('maintenance.json',root)
    if isinstance(check,dict) and utc(check.get('utc')):
        result={'utc':utc(check['utc'])}
        if isinstance(check.get('version'),str) and re.fullmatch(r'\d+\.\d+\.\d+(?:-(beta|rc)\.\d+)?',check['version']): result['version']=check['version']
        if isinstance(check.get('revision'),str) and re.fullmatch(r'R[1-9][0-9]*|initial',check['revision']): result['revision']=check['revision']
        for svc in ('panel','agent'):
            v=check.get(svc)
            if not isinstance(v,dict): continue
            result[svc]={k:v[k] for k in ('integrity','bytes','permissions','totals_match') if k in v and ((k=='bytes' and type(v[k]) is int and v[k]>=0) or (k!='bytes' and type(v[k]) is bool))}
        if isinstance(check.get('pihole'),dict): result['pihole']={k:check['pihole'].get(k) is True for k in ('udp','tcp')}
        report['host_check']=result
    return report


def pihole_certificate(domain,root=Path('/exports'),now=None):
    import datetime
    if not domain: return None
    r=read_export('pihole-cert.json',root)
    if not isinstance(r,dict) or r.get('domain')!=domain or type(r.get('ok')) is not bool: return None
    try:
        stamp=datetime.datetime.strptime(r['utc'],'%Y-%m-%dT%H:%M:%SZ').replace(tzinfo=datetime.timezone.utc).timestamp()
        age=(time.time() if now is None else now)-stamp
        if age<0 or age>48*3600: return None
        days=r.get('days')
        if r['ok'] and (type(days) is not int or not -1<=days<=10000): return None
        return {'ok':r['ok'],'days':days if r['ok'] else None,'utc':r['utc']}
    except (KeyError,ValueError,TypeError): return None


def pihole_summary(domain,root=Path('/exports'),now=None):
    import datetime
    if not domain: return None
    r=read_export('pihole-summary.json',root)
    if not isinstance(r,dict) or r.get('domain')!=domain or r.get('ok') is not True: return None
    try:
        stamp=datetime.datetime.strptime(r['utc'],'%Y-%m-%dT%H:%M:%SZ').replace(tzinfo=datetime.timezone.utc).timestamp()
        age=(time.time() if now is None else now)-stamp
        values={k:r[k] for k in ('total','blocked','domains')}
        if not 0<=age<=3600 or any(type(v) is not int or not 0<=v<=2**63-1 for v in values.values()) or values['blocked']>values['total']: return None
        return {**values,'utc':r['utc']}
    except (KeyError,ValueError,TypeError): return None
