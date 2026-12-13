"""Run only in the isolated source-built panel container during Docker CI."""
import http.cookiejar
import os
import re
import socket
import ssl
import sys
import urllib.parse
import urllib.request
import urllib.error
import rate_limit
import model

host=os.environ['PANEL_DOMAIN']
port=443
proxy=socket.gethostbyname('caddy')
with socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as s:
    s.connect((proxy,port)); origin=s.getsockname()[0]
original=socket.getaddrinfo
# Resolve the certificate's name to the actual Caddy container, retaining SNI
# and normal certificate validation. This is an isolated CI fixture only.
def resolve(name,*args,**kwargs):
    return original(proxy if name==host else name,*args,**kwargs)
socket.getaddrinfo=resolve
ctx=ssl.create_default_context(cafile='/tls-trust/root.crt')
opener=urllib.request.build_opener(urllib.request.ProxyHandler({}),urllib.request.HTTPSHandler(context=ctx),urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
url=f'https://{host}/login'
with opener.open(url,timeout=15) as response:
    csrf=re.search(r'name="csrf" value="([^"]+)"',response.read().decode())[1]
for spoof in ('198.51.100.1','198.51.100.2'):
    body=urllib.parse.urlencode({'csrf':csrf,'identity':'admin','password':'ci-invalid-only'}).encode()
    req=urllib.request.Request(url,data=body,headers={'X-NWV-Client-IP':spoof,'X-Forwarded-For':spoof})
    with opener.open(req,timeout=15) as response: assert 'Credenciales incorrectas' in response.read().decode()
with model.db() as c:
    rows=c.execute("SELECT bucket,count FROM auth_rate_buckets WHERE scope='login'").fetchall()
    assert [(row[0],row[1]) for row in rows]==[(rate_limit._key(origin),2)], rows
    # Clean only the fixture's rate buckets. Never run this test on deployment.
    rate_limit.clear_admin(c)
print('Real Caddy proxy identity and header replacement: OK')

# First run explicitly restricts Caddy, second run verifies public defaults.
if len(sys.argv)>1 and sys.argv[1]=='restricted':
    for route in ('/portal','/portal/login','/portal/logout','/portal/language'):
        try:
            opener.open(f'https://{host}'+route,timeout=15)
        except urllib.error.HTTPError as exc:
            assert exc.code==403,(route,exc.code)
        else:
            raise AssertionError('Portal bypass: '+route)
else:
    with opener.open(f'https://{host}/portal',timeout=15) as response:
        assert response.status==200
    # Application policy may narrow public Caddy access, without altering admin.
    import portal_access
    with model.db() as c: portal_access.save(c,'192.0.2.0/24')
    try:
        req=urllib.request.Request(f'https://{host}/portal',headers={'X-NWV-Client-IP':'192.0.2.1'})
        try: opener.open(req,timeout=15)
        except urllib.error.HTTPError as exc: assert exc.code==403
        else: raise AssertionError('Application portal policy bypass')
        with opener.open(f'https://{host}/login',timeout=15) as response: assert response.status==200
        with model.db() as c: portal_access.save(c,origin+'/32')
        with opener.open(f'https://{host}/portal',timeout=15) as response: assert response.status==200
    finally:
        with model.db() as c: portal_access.save(c,'')
with opener.open(f'https://{host}/static/style.css',timeout=15) as response:
    assert response.status==200
print('Exclusive portal allowlist and shared admin assets: OK')
