import base64, ipaddress, os, pathlib, re, secrets, sqlite3
from cryptography.fernet import Fernet
from cryptography.hazmat.primitives.asymmetric.x25519 import X25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding, PrivateFormat, PublicFormat, NoEncryption

DATA=pathlib.Path(os.getenv('NWV_DATA','/data'))
NETWORK=ipaddress.IPv4Network(os.getenv('VPN_NETWORK','10.66.66.0/24'))
SERVER=next(NETWORK.hosts())
ENDPOINT=os.getenv('VPN_ENDPOINT','vpn.example.org')
PORT=int(os.getenv('VPN_PORT','51820'))
DNS=os.getenv('VPN_DNS','1.1.1.1')

def secret_file(name, factory):
    path=DATA/name
    try:
        fd=os.open(path,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600)
    except FileExistsError: return path.read_bytes()
    with os.fdopen(fd,'wb') as f:
        f.write(factory()); f.flush(); os.fsync(f.fileno())
    return path.read_bytes()

def cipher(): return Fernet(secret_file('peer.key',Fernet.generate_key))
def keys():
    k=X25519PrivateKey.generate()
    private=base64.b64encode(k.private_bytes(Encoding.Raw,PrivateFormat.Raw,NoEncryption())).decode()
    public=base64.b64encode(k.public_key().public_bytes(Encoding.Raw,PublicFormat.Raw)).decode()
    return cipher().encrypt(private.encode()).decode(),public

def client_public_key(value):
    """Canonical 32-byte X25519 public key; reject low-order keys."""
    from cryptography.hazmat.primitives.asymmetric.x25519 import X25519PublicKey
    try:
        raw=base64.b64decode(value,validate=True)
        if len(raw)!=32 or base64.b64encode(raw).decode()!=value: raise ValueError('invalid public key')
        X25519PrivateKey.generate().exchange(X25519PublicKey.from_public_bytes(raw))
    except (ValueError,TypeError): raise ValueError('invalid public key') from None
    return value

def db():
    c=sqlite3.connect(DATA/'vpn.sqlite3',timeout=10); c.row_factory=sqlite3.Row
    c.execute('PRAGMA busy_timeout=10000'); return c

def init():
    DATA.mkdir(mode=0o700,parents=True,exist_ok=True)
    with db() as c:
        c.execute('PRAGMA journal_mode=WAL')
        c.executescript('''CREATE TABLE IF NOT EXISTS admin(id INTEGER PRIMARY KEY CHECK(id=1),password TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS peers(id INTEGER PRIMARY KEY AUTOINCREMENT,name TEXT NOT NULL,description TEXT NOT NULL,ip TEXT NOT NULL UNIQUE,public TEXT NOT NULL UNIQUE,private TEXT NOT NULL,routes TEXT NOT NULL,dns TEXT NOT NULL,mtu INTEGER,keepalive INTEGER NOT NULL,enabled INTEGER NOT NULL DEFAULT 1,created TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);
        CREATE TABLE IF NOT EXISTS attempts(ts INTEGER NOT NULL);
        CREATE TABLE IF NOT EXISTS audit(id INTEGER PRIMARY KEY,ts TEXT DEFAULT CURRENT_TIMESTAMP,action TEXT NOT NULL,peer_id INTEGER);''')
        c.executescript("""CREATE TABLE IF NOT EXISTS peer_history(public TEXT PRIMARY KEY, peer_id INTEGER NOT NULL, name TEXT NOT NULL);
        INSERT OR IGNORE INTO peer_history SELECT public,id,name FROM peers;""")
        c.executescript("""CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY,value TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS quota_profiles(id INTEGER PRIMARY KEY AUTOINCREMENT,name TEXT NOT NULL UNIQUE,policy TEXT NOT NULL);""")
        for col,decl in [('category',"TEXT NOT NULL DEFAULT ''"),('expires','INTEGER NOT NULL DEFAULT 0'),('profile_id','INTEGER'),('dns_mode',"TEXT NOT NULL DEFAULT 'custom'"),('psk',"TEXT NOT NULL DEFAULT ''"),('acl',"TEXT NOT NULL DEFAULT ''"),('ipv6_protect','INTEGER NOT NULL DEFAULT 1')]:
            if col not in {r[1] for r in c.execute('PRAGMA table_info(peers)')}: c.execute(f'ALTER TABLE peers ADD COLUMN {col} {decl}')
        for col,decl in [('peer_name',"TEXT NOT NULL DEFAULT ''"),('actor',"TEXT NOT NULL DEFAULT ''"),('detail',"TEXT NOT NULL DEFAULT ''")]:
            if col not in {r[1] for r in c.execute('PRAGMA table_info(audit)')}: c.execute(f'ALTER TABLE audit ADD COLUMN {col} {decl}')
        c.execute('CREATE TABLE IF NOT EXISTS delivery_links(digest TEXT PRIMARY KEY,pid INTEGER NOT NULL,expires INTEGER NOT NULL,config_digest TEXT NOT NULL)')
        c.execute('DELETE FROM delivery_links WHERE pid NOT IN (SELECT id FROM peers)')
        c.execute('CREATE INDEX IF NOT EXISTS audit_ts ON audit(ts)')
        c.execute('CREATE INDEX IF NOT EXISTS peer_history_id ON peer_history(peer_id)')
        c.execute('CREATE INDEX IF NOT EXISTS peers_category ON peers(category)')
        c.execute('CREATE INDEX IF NOT EXISTS peers_expiry ON peers(expires)')
        c.execute('CREATE INDEX IF NOT EXISTS peers_created ON peers(created,id)')
    cipher(); secret_file('session.key' ,lambda:secrets.token_hex(32).encode())

def ipv4_list(s, networks=False):
    parts=[x.strip() for x in s.split(',') if x.strip()]
    if not parts or len(parts)>32: raise ValueError('invalid list')
    fn=ipaddress.IPv4Network if networks else ipaddress.IPv4Address
    return ', '.join(dict.fromkeys(str(fn(p)) for p in parts))

def fields(c, form, current=None):
    name=str(form.get('name','')).strip(); desc=str(form.get('description','')).strip()
    if not name or len(name)>80 or len(desc)>500: raise ValueError('invalid name/description')
    ip=str(form.get('ip','')).strip()
    if not ip:
        used={r[0] for r in c.execute('SELECT ip FROM peers')}
        if current: used.discard(current['ip'])
        ip=next((str(i) for i in NETWORK.hosts() if i!=SERVER and str(i) not in used),'')
    addr=ipaddress.IPv4Address(ip)
    if addr not in NETWORK or addr in (SERVER,NETWORK.network_address,NETWORK.broadcast_address): raise ValueError('invalid VPN address')
    routes=ipv4_list(str(form.get('routes','0.0.0.0/0')),True)
    mode=dns_choice(form,current)
    dns=str(form.get('dns','')).strip() if mode=='custom' else (DNS if mode=='default' else str(SERVER))
    dns=ipv4_list(dns) if dns else ''
    mtu=int(form['mtu']) if form.get('mtu') else None
    keep=int(form.get('keepalive','25'))
    if (mtu is not None and not 576<=mtu<=1500) or not 0<=keep<=65535: raise ValueError('invalid MTU/keepalive')
    return name,desc,str(addr),routes,dns,mtu,keep

def pihole_enabled():
    return os.getenv('NWV_PIHOLE_ENABLED','0')=='1'

def dns_choice(form, current=None):
    mode=str(form.get('dns_mode', current['dns_mode'] if current is not None and 'dns_mode' in current.keys() else 'custom'))
    if mode not in ('default','custom','pihole'): raise ValueError('invalid DNS mode')
    if mode=='pihole' and not pihole_enabled(): raise ValueError('Pi-hole not installed')
    return mode

def effective_dns(peer):
    mode=peer['dns_mode'] if 'dns_mode' in peer.keys() else 'custom'
    if mode=='default': return ipv4_list(DNS) if DNS else ''
    if mode=='pihole':
        if not pihole_enabled(): raise ValueError('Pi-hole not installed')
        return str(SERVER)
    return peer['dns']

COMMENT_DEFAULTS={'brand':'NETWORLD VPN','website':'https://networldcu.com','support':'','message':'','name':'1','date':'1','version':'1','dns':'1','portal':'0','qr':'1'}
COMMENT_LIMITS={'brand':80,'website':200,'support':100,'message':200}

def comment_settings(c):
    return {**COMMENT_DEFAULTS, **{k[5:]:v for k,v in c.execute("SELECT key,value FROM settings WHERE key LIKE 'conf_%'") if k[5:] in COMMENT_DEFAULTS}}

def validate_comments(form):
    result={}
    for k,limit in COMMENT_LIMITS.items():
        v=str(form.get(k,'')).strip()
        if len(v.encode("utf-8"))>limit or any(not ch.isprintable() for ch in v): raise ValueError('invalid comment')
        result[k]=v
    for k in ('name','date','version','dns','portal','qr'): result[k]='1' if form.get(k)=='1' else '0'
    return result

def comment_header(peer,settings,portal_url='',token=None,version='',for_qr=False):
    if for_qr and settings['qr']!='1': return ''
    lines=[settings[k] for k in ('brand','website') if settings[k]]
    if settings['name']=='1': lines.append('Peer: '+str(peer['name']))
    if settings['date']=='1': lines.append('Created (UTC): '+str(peer['created']))
    if settings['dns']=='1': lines.append('DNS: '+(effective_dns(peer) or '—'))
    if settings['portal']=='1' and token: lines.extend(['Portal: '+portal_url,'Portal key: '+token])
    if settings['support']: lines.append('Support: '+settings['support'])
    if settings['message']: lines.append(settings['message'])
    if settings['version']=='1': lines.append('Generated by NETWORLD VPN '+version)
    # Every line is a comment, including untrusted legacy peer names. Strip control characters.
    return ''.join('# '+''.join(ch if ch.isprintable() else ' ' for ch in line)+'\n' for line in lines)+'\n' if lines else ''

def peer_security(form,current=None):
    psk=current['psk'] if current else ''
    mode=form.get('psk_mode','keep')
    if mode=='generate': psk=cipher().encrypt(base64.b64encode(secrets.token_bytes(32))).decode()
    elif mode=='disable': psk=''
    elif mode!='keep': raise ValueError('invalid PSK mode')
    acl=current['acl'] if current else ''
    if 'acl_mode' in form:
        if form['acl_mode']=='off': acl=''
        elif form['acl_mode']=='allow':
            acl=ipv4_list(str(form.get('acl','')),networks=True)
            if not acl: raise ValueError('empty ACL')
        else: raise ValueError('invalid ACL mode')
    return psk,acl

def pihole_https_domain():
    domain=os.getenv('NWV_PIHOLE_HTTPS_DOMAIN','')
    if not pihole_enabled() or not re.fullmatch(r'(?=.{1,253}$)(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?',domain): return ''
    return domain

def pihole_admin_keys(c):
    import json
    if not pihole_https_domain(): return set()
    r=c.execute("SELECT value FROM settings WHERE key='pihole_admin_keys'").fetchone()
    try:
        keys=json.loads(r[0]) if r else []
        if not isinstance(keys,list) or len(keys)>50 or any(not isinstance(k,str) for k in keys): return set()
        return set(keys)
    except (ValueError,TypeError): return set()

def replace_pihole_admin_key(c, old, new):
    import json
    row=c.execute("SELECT value FROM settings WHERE key='pihole_admin_keys'").fetchone()
    if not row: return
    try: keys=json.loads(row[0])
    except (ValueError,TypeError): return
    if not isinstance(keys,list) or len(keys)>50 or any(not isinstance(k,str) for k in keys) or old not in keys: return
    c.execute("UPDATE settings SET value=? WHERE key='pihole_admin_keys'",(json.dumps(sorted({new if k==old else k for k in keys})),))


def config(peer, server_public, template=False):
    if not peer['private'] and not template: raise ValueError('client-owned key: template only')
    private=cipher().decrypt(peer['private'].encode()).decode() if peer['private'] else '<CLIENT_PRIVATE_KEY>'
    lines=['[Interface]',f'PrivateKey = {private}',f"Address = {peer['ip']}/32"]
    dns=effective_dns(peer)
    if dns: lines.append(f'DNS = {dns}')
    routes=peer['routes']
    with db() as c: admin_access=peer['public'] in pihole_admin_keys(c) if 'public' in peer.keys() else False
    if (('dns_mode' in peer.keys() and peer['dns_mode']=='pihole') or admin_access) and not any(SERVER in ipaddress.IPv4Network(r.strip()) for r in routes.split(',')):
        routes+=f', {SERVER}/32'
    # Route IPv6 into the tunnel only for full IPv4 tunnels. The server does not route IPv6.
    if '0.0.0.0/0' in (r.strip() for r in routes.split(',')) and ('ipv6_protect' not in peer.keys() or peer['ipv6_protect']):
        routes+=', ::/0'
    if peer['mtu']: lines.append(f"MTU = {peer['mtu']}")
    lines+=['','[Peer]',f'PublicKey = {server_public}',f'Endpoint = {ENDPOINT}:{PORT}',f"AllowedIPs = {routes}",f"PersistentKeepalive = {peer['keepalive']}"]
    if 'psk' in peer.keys() and peer['psk']: lines.insert(lines.index('[Peer]')+2,'PresharedKey = '+cipher().decrypt(peer['psk'].encode()).decode())
    return '\n'.join(lines)+'\n'


def quota_thresholds(c=None):
    if c is None:
        with db() as conn: return quota_thresholds(conn)
    values=dict(c.execute("SELECT key,value FROM settings WHERE key IN ('quota_warning','quota_critical')"))
    try: warning,critical=int(values.get('quota_warning',80)),int(values.get('quota_critical',90))
    except ValueError: return 80,90
    return (warning,critical) if 1<=warning<critical<=99 else (80,90)

def portal_config():
    with db() as c:
        return {k.removeprefix('portal_'):v for k,v in c.execute("SELECT key,value FROM settings WHERE key IN ('portal_name','portal_support','portal_message')") if k!='portal_support' or valid_support(v)}

def valid_support(value):
    from urllib.parse import urlsplit
    if not value: return True
    if len(value)>500 or any(ch.isspace() or ord(ch)<32 or ch=='\\' for ch in value): return False
    try:
        u=urlsplit(value)
        if u.scheme=='https': return bool(u.hostname and not u.username and not u.password)
        if u.scheme=='mailto': return bool(not u.netloc and not u.query and not u.fragment and re.fullmatch(r'[^@<>]+@[^@<>]+\.[^@<>]+',u.path))
    except ValueError: pass
    return False
