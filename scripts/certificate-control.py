#!/usr/bin/env python3
"""Host-only ACME DNS-01 controller. The panel may request only fixed operations.
Never accept a domain, command, file, credentials or ACME endpoint from the panel.
"""
import contextlib, fcntl, hashlib, json, os, pathlib, re, secrets, signal, socket, ssl, stat, struct, subprocess, sys, tempfile, time

ROOT = pathlib.Path('/opt/networld-vpn')
DATA = pathlib.Path('/var/lib/networld-vpn/acme')
EXPORT = pathlib.Path('/var/lib/networld-vpn/exports')
STATE = DATA/'state.json'
SIGNAL = DATA/'signal.json'
UNIT = 'networld-vpn-certificate.service'
ENV = {'PATH':'/usr/sbin:/usr/bin:/sbin:/bin','HOME':'/root','LANG':'C.UTF-8'}
DOMAIN = re.compile(r'(?=.{1,253}$)(?:[a-zA-Z0-9](?:[a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?\.)+[a-zA-Z](?:[a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?\Z')
TOKEN = re.compile(r'[A-Za-z0-9_-]{43}\Z')
JOB = re.compile(r'[a-f0-9]{32}\Z')
ACME = 'https://acme-v02.api.letsencrypt.org/directory'

def trusted(p):
    s=p.lstat()
    if s.st_uid!=0 or s.st_mode & 0o022 or stat.S_ISLNK(s.st_mode): raise ValueError(f'Untrusted host path: {p}')
    return s

def run(*args, timeout=25, check=True, **kw):
    return subprocess.run(args, cwd=ROOT, env=ENV, timeout=timeout, check=check, **kw)

def atomic(path, data, mode=0o600, gid=0):
    fd,name=tempfile.mkstemp(prefix='.nwv-',dir=path.parent)
    try:
        with os.fdopen(fd,'wb') as f:
            os.fchmod(f.fileno(),mode); os.fchown(f.fileno(),0,gid)
            f.write(data); f.flush(); os.fsync(f.fileno())
        os.replace(name,path)
        d=os.open(path.parent,os.O_RDONLY|os.O_DIRECTORY); os.fsync(d); os.close(d)
    finally:
        pathlib.Path(name).unlink(missing_ok=True)

def read_json(p):
    try:
        trusted(p)
        if p.stat().st_size>8192: return {}
        value=json.loads(p.read_text()); return value if isinstance(value,dict) else {}
    except (OSError,ValueError): return {}

def settings():
    for p in (ROOT,ROOT/'scripts',ROOT/'.env',DATA,EXPORT): trusted(p)
    rows=(ROOT/'.env').read_text().splitlines()
    def get(key):
        values=[line.split('=',1)[1] for line in rows if line.startswith(key+'=')]
        if len(values)!=1: raise ValueError('Missing or duplicate deployment setting')
        return values[0]
    domain=get('PANEL_DOMAIN'); mode=get('NWV_TLS_MODE'); port=get('PANEL_HTTPS_PORT'); compose=get('COMPOSE_FILE')
    if not DOMAIN.fullmatch(domain) or not port.isdecimal() or not 1024<=int(port)<=65535: raise ValueError('Invalid deployment identity')
    if mode not in ('local','manual') or compose not in tuple(f'docker-compose.yml:compose.{mode}.yml'+suffix for suffix in ('',':compose.pihole.yml',':compose.pihole-https.yml:compose.pihole.yml')): raise ValueError('Unsupported HTTPS mode')
    return domain.lower(),mode,int(port),compose

def publish(phase,job,**fields):
    value={'phase':phase,'job':job,'updated':int(time.time()),**fields}
    raw=(json.dumps(value)+'\n').encode()
    atomic(STATE,raw); atomic(EXPORT/'certificate-status.json',raw,0o640,10001)

def active():
    return run('/usr/bin/systemctl','show','--property=ActiveState','--value',UNIT,capture_output=True,text=True).stdout.strip() not in ('inactive','failed')

def parse(line):
    if not line.endswith(b'\n') or len(line)>256: raise ValueError('Invalid request')
    obj=json.loads(line)
    if not isinstance(obj,dict): raise ValueError('Invalid request')
    op=obj.get('op')
    if op=='start' and set(obj)=={'op'}: return op,''
    if op in ('check','cancel') and set(obj)=={'op','job'} and isinstance(obj['job'],str) and JOB.fullmatch(obj['job']): return op,obj['job']
    raise ValueError('Unsupported operation')

@contextlib.contextmanager
def locked(path):
    fd=os.open(path,os.O_CREAT|os.O_RDWR|os.O_NOFOLLOW,0o600)
    try:
        fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB); yield
    finally: os.close(fd)

def request(op,job=''):
    settings()
    with locked(DATA/'requests.lock'):
        state=read_json(STATE)
        if op=='start':
            if active() or time.time()-state.get('started',0)<60: return False
            job=secrets.token_hex(16); SIGNAL.unlink(missing_ok=True)
            publish('starting',job,started=int(time.time()))
            if run('/usr/bin/systemctl','start','--no-block',UNIT,check=False).returncode:
                publish('failed',job,started=int(time.time())); return False
            return True
        if not active() or state.get('job')!=job or state.get('phase') not in ('starting','waiting','dns_not_ready'): return False
        atomic(SIGNAL,(json.dumps({'op':op,'job':job})+'\n').encode()); return True

def dns_ready(name,token):
    # Compare exact TXT value; CNAME responses may include unrelated lines.
    for resolver in ('1.1.1.1','8.8.8.8'):
        try:
            answer=run('/usr/bin/dig','@'+resolver,'+time=3','+tries=1','+short','TXT',name,timeout=5,capture_output=True,text=True).stdout
            if '"'+token+'"' not in answer.splitlines(): return False
        except (OSError,subprocess.SubprocessError): return False
    return True

def hook():
    domain,_,_,_=settings(); state=read_json(STATE); job=state.get('job',''); started=state.get('started',0)
    token=os.environ.get('CERTBOT_VALIDATION','')
    if os.environ.get('CERTBOT_DOMAIN','').lower()!=domain or not TOKEN.fullmatch(token) or not JOB.fullmatch(job) or state.get('phase')!='starting': raise ValueError('Unexpected challenge')
    name='_acme-challenge.'+domain
    expires=int(time.time())+900
    publish('waiting',job,name=name,value=token,started=started,expires=expires)
    deadline=time.monotonic()+900
    while time.monotonic()<deadline:
        signal=read_json(SIGNAL)
        if signal.get('job')==job:
            SIGNAL.unlink(missing_ok=True)
            if signal.get('op')=='cancel':
                publish('cancelled',job,started=started); raise ValueError('Cancelled')
            if signal.get('op')=='check':
                if dns_ready(name,token):
                    publish('validating',job,started=started); return
                publish('dns_not_ready',job,name=name,value=token,started=started,expires=expires)
        time.sleep(2)
    publish('failed',job,started=started,reason='dns_timeout')
    raise TimeoutError('DNS challenge expired')

def volume_path():
    name='networld-vpn_caddy-data'
    raw=run('/usr/bin/docker','--host','unix:///var/run/docker.sock','volume','inspect',name,capture_output=True,text=True).stdout
    v,=json.loads(raw)
    if v.get('Name')!=name or v.get('Driver')!='local' or v.get('Scope')!='local' or v.get('Options') or v.get('Labels',{}).get('com.docker.compose.project')!='networld-vpn' or v.get('Labels',{}).get('com.docker.compose.volume')!='caddy-data': raise ValueError('Unexpected Caddy volume')
    p=pathlib.Path(v['Mountpoint'])
    if not p.is_absolute() or p.resolve()!=p or p.name!='_data' or p.parent.name!=name: raise ValueError('Unexpected volume location')
    for parent in (p,*p.parents): trusted(parent)
    return p

def validate_pair(chain,key,domain):
    # Validate host, lifetime, key match and public chain with system trust.
    def openssl(*args, **kw): return run('/usr/bin/openssl',*args,capture_output=True,**kw).stdout
    if b'does match certificate' not in openssl('x509','-in',str(chain),'-noout','-checkhost',domain): raise ValueError('Wrong certificate name')
    openssl('x509','-in',str(chain),'-noout','-checkend','86400')
    if openssl('x509','-in',str(chain),'-pubkey','-noout')!=openssl('pkey','-in',str(key),'-passin','pass:','-pubout'): raise ValueError('Key mismatch')
    openssl('verify','-purpose','sslserver','-verify_hostname',domain,'-CAfile','/etc/ssl/certs/ca-certificates.crt','-untrusted',str(chain),str(chain))
    return chain.read_bytes()+b'\n'+key.read_bytes()

def leaf_der(pem):
    match=re.search(rb'-----BEGIN CERTIFICATE-----.*?-----END CERTIFICATE-----',pem,re.S)
    if not match: raise ValueError('No leaf certificate')
    return ssl.PEM_cert_to_DER_cert(match.group().decode())

def probe(domain,port,pem):
    ctx=ssl.create_default_context(); expected=leaf_der(pem)
    for i in range(12):
        try:
            with socket.create_connection(('127.0.0.1',port),timeout=3) as conn:
                with ctx.wrap_socket(conn,server_hostname=domain) as tls:
                    if tls.getpeercert(binary_form=True)==expected: return
        except (OSError,ValueError): pass
        time.sleep(1)
    raise ValueError('HTTPS verification failed')

def compose(*args,timeout=90):
    return run('/usr/bin/docker','--host','unix:///var/run/docker.sock','compose',*args,timeout=timeout,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)

def reload_caddy(mode):
    if mode=='local':
        compose('up','-d','--no-deps','--no-build','--pull','never','caddy')
    else:
        compose('exec','-T','caddy','caddy','reload','--config','/etc/caddy/Caddyfile','--adapter','caddyfile','--force')

def deployment_identity():
    return hashlib.sha256(b'\0'.join((ROOT/p).read_bytes() for p in ('VERSION','REVISION','.env'))).digest()

def deploy(expected,pem,identity):
    domain,mode,port,config=expected
    with locked('/run/lock/networld-vpn-maintenance.lock'):
        if settings()!=expected or deployment_identity()!=identity: raise ValueError('Deployment changed during challenge')
        target=volume_path()/'nwv-manual.pem'; env=ROOT/'.env'; oldenv=env.read_bytes()
        old=None
        if target.exists() or target.is_symlink():
            s=trusted(target)
            if not stat.S_ISREG(s.st_mode) or s.st_size>131072: raise ValueError('Invalid existing TLS bundle')
            old=target.read_bytes()
        if mode=='manual' and old is None: raise ValueError('Missing current TLS bundle')
        # Single PEM (leaf + chain + key) gives atomic replacement, including on restart.
        atomic(target,pem)
        try:
            if mode=='local':
                new=oldenv.decode().replace('NWV_TLS_MODE=local\n','NWV_TLS_MODE=manual\n').replace('COMPOSE_FILE='+config+'\n','COMPOSE_FILE='+config.replace('compose.local.yml','compose.manual.yml')+'\n')
                if new==oldenv.decode(): raise ValueError('No mode transition')
                atomic(env,new.encode()); compose('config','--quiet')
            reload_caddy(mode); probe(domain,port,pem)
        except BaseException:
            if old is None: target.unlink(missing_ok=True)
            else: atomic(target,old)
            atomic(env,oldenv)
            try: reload_caddy(mode)
            except Exception: print('TLS rollback reload failed; inspect Caddy from SSH',file=sys.stderr)
            raise

def worker():
    state=read_json(STATE); job=state.get('job',''); started=state.get('started',0)
    if state.get('phase')!='starting' or not JOB.fullmatch(job): raise ValueError('No queued request')
    try:
        expected=settings(); identity=deployment_identity(); domain=expected[0]; contact=DATA/'email'; trusted(contact)
        email=contact.read_text().strip()
        if not re.fullmatch(r'[^\s@]+@[^\s@]+\.[^\s@]+',email) or len(email)>254: raise ValueError('Invalid ACME contact')
        config=DATA/'config'; work=DATA/'work'; logs=DATA/'logs'
        for p in (config,work,logs): p.mkdir(mode=0o700,exist_ok=True); trusted(p)
        # Ignore global Certbot configuration, use our own directories and one fixed name.
        cli=DATA/'cli.ini'; atomic(cli,b'')
        run('/usr/bin/certbot','--config',str(cli),'certonly','--manual','--preferred-challenges','dns','--manual-auth-hook','/usr/bin/python3 -I /opt/networld-vpn/scripts/certificate-control.py hook','--non-interactive','--agree-tos','--email',email,'--server',ACME,'--cert-name','networld-vpn-panel','--keep-until-expiring','--config-dir',str(config),'--work-dir',str(work),'--logs-dir',str(logs),'--no-directory-hooks','-d',domain,timeout=1050,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        phase=read_json(STATE).get('phase')
        if phase not in ('starting','validating') or read_json(SIGNAL).get('op')=='cancel': raise ValueError('Challenge was not confirmed')
        live=config/'live'/'networld-vpn-panel'
        publish('applying',job,started=started)
        pem=validate_pair(live/'fullchain.pem',live/'privkey.pem',domain)
        deploy(expected,pem,identity)
        publish('success',job,started=started)
    except (OSError,ValueError,TypeError,subprocess.SubprocessError):
        if read_json(STATE).get('phase') not in ('cancelled','failed'): publish('failed',job,started=started,reason='acme_or_tls')
        print('Manual ACME failed; inspect root-only logs and current HTTPS',file=sys.stderr)
        raise
    finally: SIGNAL.unlink(missing_ok=True)

def broker():
    with socket.socket(fileno=0) as conn:
        conn.settimeout(5)
        reason='busy_or_stale'
        try:
            _,uid,_=struct.unpack('3i',conn.getsockopt(socket.SOL_SOCKET,socket.SO_PEERCRED,struct.calcsize('3i')))
            if uid!=10001: raise PermissionError('Unexpected client')
            with conn.makefile('rb') as f: op,job=parse(f.readline(257))
            ok=request(op,job)
        except (OSError,ValueError,TypeError,subprocess.SubprocessError) as exc:
            # Diagnostics remain in root-owned journal; never echo exceptions to the panel.
            print('Certificate request rejected:', type(exc).__name__, str(exc) if isinstance(exc,ValueError) and str(exc).startswith('Untrusted host path:') else '', file=sys.stderr)
            reason='host_permissions' if isinstance(exc,ValueError) and str(exc).startswith('Untrusted host path:') else 'host_error'
            ok=False
        try: conn.sendall(json.dumps({'ok':ok,**({} if ok else {'reason':reason})}).encode()+b'\n')
        except OSError: pass

def interactive():
    if not request('start'): raise ValueError('ACME request refused; inspect existing request or wait 60 seconds')
    while True:
        state=read_json(STATE); phase=state.get('phase'); job=state.get('job','')
        if phase in ('waiting','dns_not_ready'):
            print('TXT:',state['name'],state['value'],flush=True)
            if phase=='dns_not_ready': print('TXT not visible on both public resolvers yet.')
            response=input('ENTER = comprobar DNS / check DNS; CANCEL = cancelar: ')
            if response=='CANCEL': request('cancel',job); return 1
            if not request('check',job): return 1
            for _ in range(12):
                time.sleep(1)
                if read_json(STATE)!=state: break
        elif phase=='success': return 0
        elif phase in ('failed','cancelled'): return 1
        elif not active() and time.time()-state.get('updated',0)>10: return 1
        else: time.sleep(2)

if __name__=='__main__':
    os.umask(0o077)
    try:
        if os.geteuid()!=0: raise PermissionError('Root required')
        cmd=sys.argv[1:]
        if cmd==['broker']: broker()
        elif cmd==['preflight']:
            settings()
            trusted(ROOT/'scripts/certificate-control.py')
            print('Certificate controller host paths verified')
        elif cmd==['worker']:
            def terminate(signum,frame): raise InterruptedError('Worker stopped')
            signal.signal(signal.SIGTERM,terminate)
            worker()
        elif cmd==['finalize']:
            state=read_json(STATE)
            if state.get('phase') in ('starting','waiting','dns_not_ready','validating','applying') and JOB.fullmatch(state.get('job','')):
                publish('failed',state['job'],started=state.get('started',0))
            SIGNAL.unlink(missing_ok=True)
        elif cmd==['hook']: hook()
        elif cmd==['issue']: sys.exit(interactive())
        else: raise ValueError('Invalid operation')
    except (OSError,ValueError,TypeError,subprocess.SubprocessError,KeyboardInterrupt,EOFError) as e:
        print('Certificate operation failed:',type(e).__name__,str(e) if isinstance(e,ValueError) and str(e).startswith('Untrusted host path:') else '',file=sys.stderr); sys.exit(1)
