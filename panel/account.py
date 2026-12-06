"""Single administrator, server-side sessions, RFC 6238 TOTP and recovery codes."""
import base64, hashlib, hmac, re, secrets, struct, time
from urllib.parse import quote, urlencode
import model as m

TTL=8*3600

def init():
    with m.db() as c:
        c.executescript('''CREATE TABLE IF NOT EXISTS account(id INTEGER PRIMARY KEY CHECK(id=1), username TEXT NOT NULL DEFAULT 'admin', email TEXT NOT NULL DEFAULT '', fullname TEXT NOT NULL DEFAULT '', totp TEXT NOT NULL DEFAULT '', last_step INTEGER NOT NULL DEFAULT -1, pending TEXT NOT NULL DEFAULT '', pending_until INTEGER NOT NULL DEFAULT 0);
        INSERT OR IGNORE INTO account(id) VALUES(1);
        CREATE TABLE IF NOT EXISTS admin_sessions(token TEXT PRIMARY KEY, created INTEGER NOT NULL, expires INTEGER NOT NULL);
        CREATE TABLE IF NOT EXISTS recovery_codes(digest TEXT PRIMARY KEY);
        CREATE TABLE IF NOT EXISTS login_challenges(token TEXT PRIMARY KEY, expires INTEGER NOT NULL);''')

def digest(value): return hashlib.sha256(value.encode()).hexdigest()
def get(c): return c.execute('SELECT * FROM account WHERE id=1').fetchone()
def revoke(c):
    c.execute('DELETE FROM admin_sessions'); c.execute('DELETE FROM login_challenges')
def issue(c):
    now=int(time.time()); token=secrets.token_urlsafe(32)
    c.execute('DELETE FROM admin_sessions WHERE expires<=?',(now,)); c.execute('INSERT INTO admin_sessions VALUES(?,?,?)',(digest(token),now,now+TTL)); return token

def active(c,token):
    return bool(isinstance(token,str) and len(token)<=128 and c.execute('SELECT 1 FROM admin_sessions WHERE token=? AND expires>?',(digest(token),int(time.time()))).fetchone())
def challenge(c):
    token=secrets.token_urlsafe(32); now=int(time.time()); c.execute('DELETE FROM login_challenges WHERE expires<=?',(now,)); c.execute('INSERT INTO login_challenges VALUES(?,?)',(digest(token),now+300)); return token

def challenge_ok(c,token):
    return bool(isinstance(token,str) and c.execute('SELECT 1 FROM login_challenges WHERE token=? AND expires>?',(digest(token),int(time.time()))).fetchone())
def profile(username,email,fullname):
    username=username.strip().lower(); email=email.strip().lower(); fullname=fullname.strip()
    if not re.fullmatch(r'[a-z0-9_.-]{3,40}',username) or len(fullname)>100 or len(email)>254 or (email and not re.fullmatch(r'[^\s@]+@[^\s@]+\.[^\s@]+',email)): raise ValueError('invalid profile')
    return username,email,fullname

def new_secret(): return base64.b32encode(secrets.token_bytes(20)).decode()
def encrypt(value): return m.cipher().encrypt(value.encode()).decode()
def decrypt(value): return m.cipher().decrypt(value.encode()).decode()
def totp(secret,step):
    key=base64.b32decode(secret); d=hmac.digest(key,struct.pack('>Q',step),'sha1'); i=d[-1]&15
    return f'{(int.from_bytes(d[i:i+4],"big")&0x7fffffff)%1000000:06d}'
def match(secret,code,last=-1,now=None):
    if not re.fullmatch(r'[0-9]{6}',code): return None
    step=int(time.time() if now is None else now)//30
    for n in (step,step-1,step+1):
        if n>last and n>=0 and hmac.compare_digest(totp(secret,n),code): return n
    return None

def uri(secret,username): return 'otpauth://totp/'+quote('NETWORLD VPN:'+username,safe='')+'?'+urlencode({'secret':secret,'issuer':'NETWORLD VPN','algorithm':'SHA1','digits':6,'period':30})
def recovery(c):
    codes=[secrets.token_hex(16) for _ in range(10)]
    c.execute('DELETE FROM recovery_codes'); c.executemany('INSERT INTO recovery_codes VALUES(?)',[(digest(x),) for x in codes]); return codes

def verify_second(c,code,allow_recovery=True):
    a=get(c); code=code.strip().lower()
    if not a['totp']: return False
    n=match(decrypt(a['totp']),code,a['last_step'])
    if n is not None:
        c.execute('UPDATE account SET last_step=? WHERE id=1',(n,)); return True
    if allow_recovery and len(code)==32 and c.execute('DELETE FROM recovery_codes WHERE digest=?',(digest(code),)).rowcount==1: return True
    return False

def limited(c):
    now=int(time.time()); c.execute('DELETE FROM attempts WHERE ts<?',(now-300,)); return c.execute('SELECT count(*) FROM attempts').fetchone()[0]>=10

def failure(c): c.execute('INSERT INTO attempts VALUES(?)',(int(time.time()),))
