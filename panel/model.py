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
        for col,decl in [('category',"TEXT NOT NULL DEFAULT ''"),('expires','INTEGER NOT NULL DEFAULT 0'),('profile_id','INTEGER')]:
            if col not in {r[1] for r in c.execute('PRAGMA table_info(peers)')}: c.execute(f'ALTER TABLE peers ADD COLUMN {col} {decl}')
        for col,decl in [('peer_name',"TEXT NOT NULL DEFAULT ''"),('actor',"TEXT NOT NULL DEFAULT ''"),('detail',"TEXT NOT NULL DEFAULT ''")]:
            if col not in {r[1] for r in c.execute('PRAGMA table_info(audit)')}: c.execute(f'ALTER TABLE audit ADD COLUMN {col} {decl}')
        c.execute('CREATE INDEX IF NOT EXISTS audit_ts ON audit(ts)')
        c.execute('CREATE INDEX IF NOT EXISTS peer_history_id ON peer_history(peer_id)')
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
    dns=str(form.get('dns','')).strip(); dns=ipv4_list(dns) if dns else ''
    mtu=int(form['mtu']) if form.get('mtu') else None
    keep=int(form.get('keepalive','25'))
    if (mtu is not None and not 576<=mtu<=1500) or not 0<=keep<=65535: raise ValueError('invalid MTU/keepalive')
    return name,desc,str(addr),routes,dns,mtu,keep

def config(peer, server_public):
    private=cipher().decrypt(peer['private'].encode()).decode()
    lines=['[Interface]',f'PrivateKey = {private}',f"Address = {peer['ip']}/32"]
    if peer['dns']: lines.append(f"DNS = {peer['dns']}")
    if peer['mtu']: lines.append(f"MTU = {peer['mtu']}")
    lines+=['','[Peer]',f'PublicKey = {server_public}',f'Endpoint = {ENDPOINT}:{PORT}',f"AllowedIPs = {peer['routes']}",f"PersistentKeepalive = {peer['keepalive']}"]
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
