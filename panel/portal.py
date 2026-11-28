"""Read-only peer portal. Tokens and sessions are unrelated to WireGuard credentials."""
import hashlib, hmac, re, secrets, time
import model as m

COOKIE='__Host-nwv_portal'
CSRF='__Host-nwv_portal_csrf'
TTL=8*3600
TOKEN=re.compile(r'[A-Za-z0-9_-]{43}')

def digest(s): return hashlib.sha256(s.encode()).hexdigest()
def valid(s): return isinstance(s,str) and TOKEN.fullmatch(s) is not None

def init():
    with m.db() as c:
        c.executescript("""CREATE TABLE IF NOT EXISTS portal_keys(pid INTEGER PRIMARY KEY, digest TEXT UNIQUE NOT NULL);
        CREATE TABLE IF NOT EXISTS portal_sessions(digest TEXT PRIMARY KEY, pid INTEGER NOT NULL, expires INTEGER NOT NULL);
        CREATE INDEX IF NOT EXISTS portal_sessions_pid ON portal_sessions(pid);
        CREATE TABLE IF NOT EXISTS portal_attempts(ts INTEGER NOT NULL);
        CREATE INDEX IF NOT EXISTS portal_sessions_expires ON portal_sessions(expires);""")
        if 'encrypted' not in {r[1] for r in c.execute('PRAGMA table_info(portal_keys)')}:
            c.execute('ALTER TABLE portal_keys ADD COLUMN encrypted TEXT')
        c.execute('DELETE FROM portal_keys WHERE pid NOT IN (SELECT id FROM peers)')
        c.execute('DELETE FROM portal_sessions WHERE pid NOT IN (SELECT pid FROM portal_keys) OR expires<=?',(int(time.time()),))

def enabled(c,pid): return bool(c.execute('SELECT 1 FROM portal_keys WHERE pid=?',(pid,)).fetchone())

def revoke(c,pid):
    c.execute('DELETE FROM portal_sessions WHERE pid=?',(pid,))
    c.execute('DELETE FROM portal_keys WHERE pid=?',(pid,))

def issue(c,pid):
    revoke(c,pid); key=secrets.token_urlsafe(32)
    c.execute('INSERT INTO portal_keys(pid,digest,encrypted) VALUES(?,?,?)',(pid,digest(key),m.cipher().encrypt(key.encode()).decode()))
    return key

def recover(c,pid):
    row=c.execute('SELECT digest,encrypted FROM portal_keys WHERE pid=?',(pid,)).fetchone()
    if not row or not row['encrypted']: return None
    from cryptography.fernet import InvalidToken
    try: key=m.cipher().decrypt(row['encrypted'].encode()).decode()
    except (InvalidToken,UnicodeError): return None
    return key if valid(key) and hmac.compare_digest(digest(key),row['digest']) else None

def login(c,key,now=None):
    now=int(time.time() if now is None else now)
    c.execute('BEGIN IMMEDIATE')
    c.execute('DELETE FROM portal_attempts WHERE ts<=?',(now-60,))
    c.execute('DELETE FROM portal_sessions WHERE expires<=?',(now,))
    if c.execute('SELECT COUNT(*) FROM portal_attempts').fetchone()[0]>=60: return 'limited',None
    c.execute('INSERT INTO portal_attempts VALUES(?)',(now,))
    row=c.execute('SELECT k.pid FROM portal_keys k JOIN peers p ON p.id=k.pid WHERE k.digest=?',(digest(key),)).fetchone() if valid(key) else None
    if not row: return 'invalid',None
    session=secrets.token_urlsafe(32)
    c.execute('INSERT INTO portal_sessions VALUES(?,?,?)',(digest(session),row[0],now+TTL))
    return session,row[0]

def current(c,sid,now=None):
    if not valid(sid): return None
    now=int(time.time() if now is None else now)
    return c.execute('SELECT p.id,p.name,p.ip,p.enabled,p.expires FROM portal_sessions s JOIN portal_keys k ON k.pid=s.pid JOIN peers p ON p.id=s.pid WHERE s.digest=? AND s.expires>?',(digest(sid),now)).fetchone()

def logout(c,sid):
    if valid(sid): c.execute('DELETE FROM portal_sessions WHERE digest=?',(digest(sid),))

def csrf_ok(cookie,value): return valid(cookie) and valid(value) and hmac.compare_digest(cookie,value)
