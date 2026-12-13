"""Bounded SQLite rate buckets and explicit proxy trust for authentication.

Call within the same write transaction as the protected operation. Windows are
anchored to the first attempt; rejected attempts never extend a window.
"""
import hashlib
import ipaddress
import os
import socket
import time


def init(c):
    c.execute('''CREATE TABLE IF NOT EXISTS auth_rate_buckets(
        scope TEXT NOT NULL, bucket TEXT NOT NULL, expires INTEGER NOT NULL,
        count INTEGER NOT NULL, PRIMARY KEY(scope,bucket))''')
    c.execute('CREATE INDEX IF NOT EXISTS auth_rate_expiry ON auth_rate_buckets(expires)')


def _ip(value):
    try:
        if not isinstance(value,str) or '%' in value: return None
        ip=ipaddress.ip_address(value)
        return (ip.ipv4_mapped or ip) if ip.version==6 else ip
    except ValueError: return None


def _caddy_ips():
    try:
        return {_ip(item[4][0]) for item in socket.getaddrinfo('caddy',8080,type=socket.SOCK_STREAM)}
    except OSError: return set()


def client_address(req, *, verified=False):
    """Only a verified immediate proxy may supply a single literal IP.

    Uvicorn proxy headers stay disabled. Never trust an arbitrary XFF chain.
    Docker DNS identifies the built-in Caddy, not an entire bridge subnet.
    External proxies require explicitly configured exact socket peer IPs.
    """
    peer=_ip(req.client.host if req.client else None)
    raw=req.headers.getlist('x-nwv-client-ip')
    claimed=_ip(raw[0]) if len(raw)==1 else None
    mode=os.getenv('TLS_PROXY','external')
    trusted=False
    if peer is not None and claimed is not None:
        if mode in ('caddy','local','manual','custom'):
            trusted=peer in _caddy_ips()
        elif mode=='external':
            trusted=peer in {_ip(x) for x in os.getenv('NWV_EXTERNAL_PROXY_IPS','').split()}
    if trusted and claimed is not None: return claimed
    if verified: return None
    return peer


def source(req):
    peer=client_address(req)
    if peer is None: return 'unknown'
    # IPv6 privacy addresses in a /64 must not create unlimited buckets.
    return str(ipaddress.ip_network((peer,64),strict=False)) if peer.version==6 else str(peer)


def _key(value):
    return hashlib.sha256(value.encode()).hexdigest()


def take(c, rules, now=None):
    """Atomically consume all rules or none. Caller serializes DB mutations.

    rules: (scope, identity, maximum, window_seconds). Global overload budgets
    bound new buckets even if source addresses change. All keys are hashed.
    """
    now=int(time.time() if now is None else now)
    # Start a write transaction before reading counts, including callers that
    # have not issued BEGIN IMMEDIATE themselves.
    c.execute('DELETE FROM auth_rate_buckets WHERE expires<=?',(now,))
    keys=[]
    for scope,identity,limit,window in rules:
        bucket=_key(identity)
        row=c.execute('SELECT count FROM auth_rate_buckets WHERE scope=? AND bucket=?',(scope,bucket)).fetchone()
        if row and row[0]>=limit: return False
        keys.append((scope,bucket,now+window))
    for scope,bucket,expires in keys:
        c.execute('''INSERT INTO auth_rate_buckets VALUES(?,?,?,1)
            ON CONFLICT(scope,bucket) DO UPDATE SET count=count+1''',(scope,bucket,expires))
    return True


def login(c, origin, now=None):
    return take(c,[('login',origin,10,300),('login-load','global',300,60)],now)


def second(c, origin, challenge, now=None):
    return take(c,[('second-ip',origin,10,300),('second-challenge',challenge,5,300),('second-load','global',300,60)],now)


def reauth(c, sid, now=None):
    # Validated server-side admin session only, never shared with public traffic.
    return take(c,[('reauth',sid,5,300)],now)


def reauth_success(c, sid):
    # Refund only this successful operation; do not erase earlier failures.
    c.execute("UPDATE auth_rate_buckets SET count=count-1 WHERE scope='reauth' AND bucket=? AND count>0",(_key(sid),))

def portal(c, origin, now=None):
    return take(c,[('portal',origin,60,60),('portal-load','global',1200,60)],now)


def clear_admin(c):
    c.execute("DELETE FROM auth_rate_buckets WHERE scope IN ('login','login-load','second-ip','second-challenge','second-load','reauth')")
