import csv, decimal, hashlib, re
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
import asyncio, contextlib, getpass, hmac, io, json, os, secrets, socket, sqlite3, sys, time
from pathlib import Path
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from argon2 import PasswordHasher
from argon2.exceptions import VerificationError
from fastapi import FastAPI, Request, HTTPException
from fastapi.responses import RedirectResponse, Response, FileResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from starlette.middleware.sessions import SessionMiddleware
from starlette.middleware.trustedhost import TrustedHostMiddleware
import qrcode
import model as m
import monitor
import account
import rate_limit
import notifications
import releases
import portal
import portal_access
import peer_listing
import events as event_meta
from zoneinfo import available_timezones
from datetime import datetime, timezone, timedelta

def release_identity():
    here = Path(__file__).resolve().parent
    root = here if (here / 'VERSION').exists() or (here / 'REVISION').exists() else here.parent
    version = (root / 'VERSION').read_text().strip()
    revision = (root / 'REVISION').read_text().strip()
    if releases.version_key(version) is None or version.startswith('v') or not re.fullmatch(r'R[1-9][0-9]*|initial', revision):
        raise RuntimeError('Invalid release identity')
    return version, revision

VERSION, REVISION = release_identity()
RELEASE_LABEL = f'{VERSION} · {REVISION}'

def asset_identity(root, version, revision):
    # Content identity, not a manually maintained revision suffix. Include the
    # templates as well so a presentation-only correction gets a new cache key.
    digest = hashlib.sha256()
    for folder in ('static', 'templates'):
        for path in sorted((root / folder).rglob('*')):
            if path.is_file():
                digest.update(path.relative_to(root).as_posix().encode() + b'\0')
                digest.update(hashlib.sha256(path.read_bytes()).digest())
    return f'{version}-{revision.lower()}-{digest.hexdigest()[:16]}'

ASSET_VERSION = asset_identity(Path(__file__).resolve().parent, VERSION, REVISION)
DOMAIN=os.getenv('PANEL_DOMAIN','vpn.example.org')
SOCK=os.getenv('NWV_SOCKET','/run/nwv/agent.sock')
PH=PasswordHasher()
m.init()
account.init()
with m.db() as c: rate_limit.init(c)
notifications.init()
portal.init()
DUMMY=PH.hash(secrets.token_urlsafe(32))

def call(op, **data):
    with socket.socket(socket.AF_UNIX,socket.SOCK_STREAM) as s:
        s.settimeout(20); s.connect(SOCK)
        s.sendall(json.dumps({'op':op,**data}).encode()+b'\n')
        with s.makefile('rb') as f: reply=json.loads(f.readline(16777216))
    if not reply.get('ok'): raise RuntimeError('agent error')
    return reply['result']

def desired():
    with m.db() as c:
        result=[]
        pihole_admins=m.pihole_admin_keys(c)
        for r in c.execute('SELECT public,ip,psk,acl FROM peers WHERE enabled=1 ORDER BY id'):
            item={'public':r['public'],'ip':r['ip']}
            if r['psk']: item['psk']=m.cipher().decrypt(r['psk'].encode()).decode()
            if r['acl']: item['acl']=[x.strip() for x in r['acl'].split(',')]
            if r['public'] in pihole_admins: item['pihole_admin']=True
            result.append(item)
        return result

def sync():
    with m.db() as c:
        ids={}
        for r in c.execute('SELECT h.peer_id,h.public FROM peer_history h JOIN peers p ON p.id=h.peer_id'):
            ids.setdefault(str(r[0]),[]).append(r[1])
        expiry={str(r[0]):r[1] for r in c.execute('SELECT id,expires FROM peers WHERE expires>0')}
        linked={str(r[0]):json.loads(r[1]) for r in c.execute('SELECT p.id,q.policy FROM peers p JOIN quota_profiles q ON q.id=p.profile_id')}
    return call('sync',peers=desired(),identities=ids,expiry=expiry,linked=linked)

@contextlib.asynccontextmanager
async def lifespan(app):
    task=asyncio.create_task(reconcile()); alerts=asyncio.create_task(observe_alerts())
    yield
    for t in (task,alerts): t.cancel()
    for t in (task,alerts):
        with contextlib.suppress(asyncio.CancelledError): await t

class BoundedFormBody:
    """All POST endpoints accept small forms; no upload endpoints exist."""
    def __init__(self, app, limit=65536): self.app=app; self.limit=limit
    async def __call__(self, scope, receive, send):
        if scope['type']!='http' or scope['method']!='POST':
            return await self.app(scope,receive,send)
        headers=dict(scope.get('headers',[]))
        try: declared=int(headers.get(b'content-length',b'0'))
        except ValueError: declared=-1
        if declared<0 or declared>self.limit:
            return await Response('Request body too large',status_code=413)(scope,receive,send)
        body=bytearray()
        while True:
            message=await receive()
            if message['type']=='http.disconnect': return
            part=message.get('body',b'')
            if len(body)+len(part)>self.limit:
                return await Response('Request body too large',status_code=413)(scope,receive,send)
            body.extend(part)
            if not message.get('more_body',False): break
        first=True
        async def replay():
            nonlocal first
            if first:
                first=False
                return {'type':'http.request','body':bytes(body),'more_body':False}
            return await receive()
        return await self.app(scope,replay,send)

app=FastAPI(lifespan=lifespan,docs_url=None,redoc_url=None,openapi_url=None)
app.add_middleware(SessionMiddleware,secret_key=(m.DATA/'session.key').read_text(),https_only=True,same_site='strict',max_age=8*3600,session_cookie='nwv_session')
app.add_middleware(BoundedFormBody)
app.add_middleware(TrustedHostMiddleware,allowed_hosts=[DOMAIN])
base=Path(__file__).parent
app.mount('/static',StaticFiles(directory=base/'static'),name='static')
templates=Jinja2Templates(directory=base/'templates')
templates.env.globals.update(release_label=RELEASE_LABEL, asset_version=ASSET_VERSION)

@app.middleware('http')
async def headers(request,call_next):
    is_portal=request.url.path=='/portal' or request.url.path.startswith('/portal/')
    permitted=True
    if is_portal:
        with m.db() as c: permitted=portal_access.allowed(request,portal_access.read(c))
    r=await call_next(request) if permitted else Response('Forbidden',status_code=403)
    if request.method=='POST': _history_cache.clear()
    for k,v in {'Cache-Control':'no-store','X-Content-Type-Options':'nosniff','X-Frame-Options':'DENY','Referrer-Policy':'no-referrer','Permissions-Policy':'camera=(), microphone=(), geolocation=()','Content-Security-Policy':"default-src 'self'; img-src 'self'; style-src 'self'; script-src 'self'; frame-ancestors 'none'; form-action 'self'; base-uri 'none'"}.items(): r.headers[k]=v
    # Read-only polling must not reissue a stale session cookie after logout or a settings change.
    if (request.url.path in ('/dashboard/live','/statistics/live') or request.url.path.endswith('/rates')) and 'set-cookie' in r.headers: del r.headers['set-cookie']
    if is_portal:
        r.raw_headers=[(k,v) for k,v in r.raw_headers if not (k.lower()==b'set-cookie' and v.startswith(b'nwv_session='))]
    return r

# A single event-loop worker serializes mutations; the lock also guards reconciliation.
lock=asyncio.Lock()
# Reconciliation must take the same lock as manual changes.
async def reconcile():
    while True:
        async with lock:
            try: await asyncio.to_thread(sync)
            except (OSError,ValueError,RuntimeError): pass
        await asyncio.sleep(30)

async def observe_alerts():
    while True:
        await asyncio.sleep(60)
        try:
            try:
                data=await asyncio.to_thread(call,'quotas')
                if not isinstance(data.get('policies'),dict): data=None
            except (OSError,ValueError,RuntimeError,KeyError): data=None
            cert=await asyncio.to_thread(monitor.certificate,DOMAIN)
            backup=None
            try: backup=json.loads(Path('/exports/status.json').read_text())
            except (OSError,ValueError): pass
            dns=None
            if m.pihole_enabled():
                try:
                    result=await asyncio.to_thread(call,'pihole_status')
                    dns=bool(result.get('udp') and result.get('tcp'))
                except (OSError,ValueError,RuntimeError,KeyError,AttributeError): dns=False
            pihole_cert=monitor.pihole_certificate(m.pihole_https_domain()) if m.pihole_enabled() else None
            await asyncio.to_thread(notifications.observe,data,cert,backup,dns=dns,pihole_cert=pihole_cert)
            await asyncio.to_thread(notifications.deliver_one)
            await asyncio.to_thread(prune_audit)
        except Exception as exc: print('notification worker:',type(exc).__name__,flush=True)

def tr(req,es,en): return en if req.session.get('lang',os.getenv('DEFAULT_LANG','es'))=='en' else es

def csrf(req):
    if 'csrf' not in req.session: req.session['csrf']=secrets.token_urlsafe(32)
    return req.session['csrf']

def auth(req):
    if req.session.get('admin')!=1: return False
    with m.db() as c:
        r=c.execute('SELECT password FROM admin WHERE id=1').fetchone()
        return bool(r and hmac.compare_digest(req.session.get('stamp',''),stamp(r[0])) and account.active(c,req.session.get('sid')))

def stamp(password_hash):
    return hmac.digest((m.DATA/'session.key').read_bytes(),password_hash.encode(),'sha256').hex()

def require(req):
    if not auth(req): raise HTTPException(401,'Authentication required')

async def checked(req):
    form=await req.form(max_fields=110 if req.url.path in ('/profiles/bulk','/peers/bulk','/services/pihole/access') else 30,max_files=0)
    if not hmac.compare_digest(str(form.get('csrf','')),csrf(req)): raise HTTPException(403,'Invalid CSRF token')
    return form

def render(req,name,**kw):
    return templates.TemplateResponse(request=req,name=name,context={'version':VERSION,'revision':REVISION,'csrf':csrf(req),'t':lambda es,en:tr(req,es,en),'lang':req.session.get('lang',os.getenv('DEFAULT_LANG','es')),'admin':auth(req),'theme':req.session.get('theme','dark'),'pihole_enabled':m.pihole_enabled(),**kw})

def redirect(url='/'): return RedirectResponse(url,status_code=303)

def flash(req,es,en): req.session['message']=tr(req,es,en)

def peer(pid):
    with m.db() as c: r=c.execute('SELECT * FROM peers WHERE id=?',(pid,)).fetchone()
    if not r: raise HTTPException(404,'Peer not found')
    return r

def human(n):
    if n is None: return '—'
    for unit in ('B','KiB','MiB','GiB','TiB'):
        if n<1024 or unit=='TiB': return f'{n:.1f} {unit}' if unit!='B' else f'{int(n)} B'
        n/=1024

def audit(c,action,pid=None,detail='',actor='admin',name=None):
    if name is None and pid is not None:
        r=c.execute('SELECT name FROM peers WHERE id=? UNION ALL SELECT name FROM peer_history WHERE peer_id=? LIMIT 1',(pid,pid)).fetchone()
        name=r[0] if r else ''
    c.execute('INSERT INTO audit(action,peer_id,peer_name,actor,detail) VALUES(?,?,?,?,?)',(action,pid,name or '',actor,detail))

@app.post('/language')
async def language(req:Request):
    f=await checked(req); lang=f.get('lang')
    if lang in ('es','en'): req.session['lang']=lang
    return redirect('/' if auth(req) else '/login')

@app.get('/login')
def login_page(req:Request):
    if auth(req): return redirect()
    return render(req,'login.html',message=req.session.pop('message',''))

def session_login(req, token, password_hash):
    lang=req.session.get('lang',os.getenv('DEFAULT_LANG','es')); theme=req.session.get('theme','dark')
    req.session.clear(); req.session.update(admin=1,stamp=stamp(password_hash),sid=token,lang=lang,theme=theme); csrf(req)
    return redirect()

@app.post('/login')
async def login(req:Request):
    f=await checked(req); password=str(f.get('password','')); identity=str(f.get('identity','')).strip().lower()
    with m.db() as c:
        c.execute('BEGIN IMMEDIATE')
        if not rate_limit.login(c,rate_limit.source(req)): return render(req,'login.html',message=tr(req,'Demasiados intentos. Espera 5 minutos.','Too many attempts. Wait 5 minutes.'))
        r=c.execute('SELECT password FROM admin WHERE id=1').fetchone(); a=account.get(c)
        try: valid=len(password)<=1024 and PH.verify(r[0] if r else DUMMY,password) and bool(r) and bool(identity) and identity in (a['username'],a['email'])
        except VerificationError: valid=False
        if not valid:
            audit(c,'login_failed',actor='unknown'); return render(req,'login.html',message=tr(req,'Credenciales incorrectas.','Invalid credentials.'))
        if a['totp']:
            pending=account.challenge(c); lang=req.session.get('lang','es'); theme=req.session.get('theme','dark'); req.session.clear(); req.session.update(challenge=pending,lang=lang,theme=theme)
            return redirect('/login/2fa')
        audit(c,'login'); token=account.issue(c)
    return session_login(req,token,r[0])

@app.get('/login/2fa')
def second_page(req:Request):
    with m.db() as c:
        if not account.challenge_ok(c,req.session.get('challenge')): return redirect('/login')
    return render(req,'second.html',message=req.session.pop('message',''))

@app.post('/login/2fa')
async def second(req:Request):
    f=await checked(req); code=str(f.get('code','')); challenge=req.session.get('challenge')
    with m.db() as c:
        c.execute('BEGIN IMMEDIATE')
        if not account.challenge_ok(c,challenge): return redirect('/login')
        if not rate_limit.second(c,rate_limit.source(req),challenge): return render(req,'second.html',message=tr(req,'Demasiados intentos. Espera 5 minutos.','Too many attempts. Wait 5 minutes.'))
        if not account.verify_second(c,code):
            audit(c,'2fa_failed',actor='unknown'); return render(req,'second.html',message=tr(req,'Código incorrecto o utilizado.','Invalid or used code.'))
        c.execute('DELETE FROM login_challenges WHERE token=?',(account.digest(challenge),)); audit(c,'login_2fa'); token=account.issue(c); r=c.execute('SELECT password FROM admin WHERE id=1').fetchone()
    return session_login(req,token,r[0])

@app.post('/logout')
async def logout(req:Request):
    await checked(req)
    with m.db() as c:
        if req.session.get('sid'): c.execute('DELETE FROM admin_sessions WHERE token=?',(account.digest(req.session['sid']),))
        if req.session.get('challenge'): c.execute('DELETE FROM login_challenges WHERE token=?',(account.digest(req.session['challenge']),))
        if req.session.get('admin')==1: audit(c,'logout')
    req.session.clear(); return redirect('/login')

def quota_display(q, confirmed, thresholds=None):
    """Presentation only. Choose the limiting direction, never sum overlapping limits."""
    if not confirmed: return {'status':'unknown','percent':None,'limits':[],'next':None}
    q=q or {}
    u,d=q.get('used_up',0),q.get('used_down',0)
    limits=[{'kind':kind,'used':used,'limit':limit,'percent':100*used/limit,'remaining':max(0,limit-used)} for kind,used,limit in [('down',d,q.get('down',0)),('up',u,q.get('up',0)),('total',u+d,q.get('total',0))] if limit>0]
    if not limits: return {'status':'unlimited','percent':None,'limits':[],'next':None}
    worst=max(limits,key=lambda item:item['percent']); percent=worst['percent']
    warning,critical=thresholds or m.quota_thresholds()
    status='exhausted' if q.get('blocked') or percent>=100 else 'critical' if percent>=critical else 'warning' if percent>=warning else 'normal'
    return {'status':status,'percent':percent,'limits':limits,'worst':worst,'next':q.get('next'),'zone':q.get('zone','UTC')}

def quota_overview(rows, policies, confirmed, now):
    counts={k:0 for k in ('normal','warning','critical','exhausted','unlimited','unknown')}
    ranked=[]; renewals=[]; thresholds=m.quota_thresholds()
    for p in rows:
        v=quota_display(policies.get(str(p['id'])),confirmed,thresholds)
        p['quota_view']=v; counts[v['status']]+=1
        if v['percent'] is not None:
            ranked.append(p)
            if v['next'] and v['next']>now: renewals.append(p)
    ranked.sort(key=lambda p:(-p['quota_view']['percent'],p['name'].casefold(),p['id']))
    renewals.sort(key=lambda p:(p['quota_view']['next'],p['id']))
    return dict(thresholds=thresholds,counts=counts,ranked=ranked[:8],renewals=renewals[:5],confirmed=confirmed,assigned=sum(counts[k] for k in ('normal','warning','critical','exhausted')))

@app.get('/')
@app.get('/peers')
@app.get('/dashboard/live')
async def dashboard(req:Request,category:str='',page:int=1,qtext:str='',status:str='',dns_mode:str='',sort:str='name'):
    live=req.url.path=='/dashboard/live'
    if not auth(req):
        if live: raise HTTPException(401,'Authentication required')
        return redirect('/login')
    is_peers=req.url.path=='/peers'
    sql_page=is_peers and status not in ('recent','quota_blocked') and sort!='usage'
    pager=None
    if sort not in ('name','ip','expiry','created','usage'): sort='name'
    with m.db() as c:
        categories=sorted(r[0] for r in c.execute("SELECT DISTINCT category FROM peers WHERE category!=''"))
        if sql_page:
            rows,pager=peer_listing.select(c,category,qtext,status,dns_mode,sort,page,time.time())
        else:
            rows=[dict(r) for r in c.execute('SELECT '+peer_listing.FIELDS+' FROM peers ORDER BY category COLLATE NOCASE,name COLLATE NOCASE,id')]
    if is_peers and category and not sql_page: rows=[p for p in rows if p['category']==category]
    try: state=await asyncio.to_thread(call,'stats')
    except (OSError,ValueError,RuntimeError): state=None
    accounting=state.get('accounting',{}) if state else {}
    if state is None:
        try: accounting=await asyncio.to_thread(call,'accounting_status')
        except (OSError,ValueError,RuntimeError,KeyError): accounting={}
    hist=await history_data(7,zone=zone_name(),cache=live)
    q={}; quota_known=False
    if req.url.path=='/peers':
        snapshot=state.get('quota_snapshot') if state else None
        sample=state.get('telemetry',{}).get('ts') if state else None
        if isinstance(snapshot,dict) and sample and 0<=time.time()-sample<=20: q=snapshot; quota_known=True
        # No extra enforcement from an ordinary read-only refresh. Unknown remains unconfirmed.
    total_up=total_down=recent=0; now=time.time()
    history_by_id=hist['by_id'] if hist else {}
    for p in rows:
        s=state['peers'].get(p['public']) if state else None
        p.update(up=human(s['upload'] if s else None),down=human(s['download'] if s else None),recent=bool(s and s['handshake'] and 0<=now-s['handshake']<=180),applied=(bool(s and s['allowed']==p['ip']+'/32') if p['enabled'] else s is None) if state else False)
        p['raw_up']=s['upload'] if s else None; p['raw_down']=s['download'] if s else None
        p['expired']=bool(p['expires'] and p['expires']<=now)
        p['expiry_label']=format_time(p['expires'],zone_name())
        p['quota_blocked']=bool(q.get(str(p['id']),{}).get('blocked'))
        if p['quota_blocked'] or p['expired']: p['applied']=state is not None and s is None
        h=history_by_id.get(p['id'],(0,0)); p.update(up=human(h[0]) if hist else '—',down=human(h[1]) if hist else '—')
        recent+=int(p['recent'])
    with m.db() as c: enabled_keys={r[0] for r in c.execute('SELECT public FROM peers WHERE enabled=1')}
    unexpected=len(set(state['peers'])-enabled_keys) if state else 0
    tele=state.get('telemetry',{}) if state else {}; ts=tele.get('ts')
    fresh=bool(ts and 0<=now-ts<=20)
    history_fresh=bool(hist and hist.get('last_ts') and 0<=now-hist['last_ts']<=20)
    rates=tele.get('rates',{}) if fresh else {}; series=tele.get('series',[]) if fresh else []
    for p in rows: p['rate']=rates.get(p['public'])
    policies=state.get('quota_snapshot') if state else None
    quota_summary=quota_overview(rows,policies if isinstance(policies,dict) else {},fresh and isinstance(policies,dict),now)
    total_rate=tele.get('totals') if fresh else None
    chart_max=max([0.001]+[v for point in series for v in point[1:] if v is not None])
    if is_peers and not sql_page:
        qtext=qtext[:160].strip(); needle=qtext.casefold()
        if needle: rows=[p for p in rows if any(needle in str(p[k]).casefold() for k in ('name','ip','description','category'))]
        if dns_mode in ('pihole','default','custom'): rows=[p for p in rows if p['dns_mode']==dns_mode]
        if status=='enabled': rows=[p for p in rows if p['enabled']]
        elif status=='disabled': rows=[p for p in rows if not p['enabled']]
        elif status in ('recent','expired','quota_blocked'): rows=[p for p in rows if p[status]]
        if sort=='usage': rows.sort(key=lambda p: (-sum(history_by_id.get(p['id'],(0,0))),p['id']))
        elif sort=='expiry': rows.sort(key=lambda p:(p['expires'] or 2**63,p['id']))
        elif sort=='created': rows.sort(key=lambda p:(p['created'],p['id']),reverse=True)
        elif sort=='ip': rows.sort(key=lambda p:tuple(map(int,p['ip'].split('.'))))
        else: sort='name'; rows.sort(key=lambda p:(p['name'].casefold(),p['id']))
        rows,pager=paginate(rows,page,dict(category=category,qtext=qtext,status=status,dns_mode=dns_mode,sort=sort))
    return render(req,'dashboard_data.html' if live else ('peers.html' if req.url.path=='/peers' else 'dashboard.html'),peers=rows,pager=pager,quota_known=quota_known,categories=categories,category=category,qtext=qtext,status=status,dns_mode=dns_mode,sort=sort,online=state is not None,unexpected=unexpected,up=human(hist['up']) if hist else '—',down=human(hist['down']) if hist else '—',recent=recent,message='' if live else req.session.pop('message',''),network=str(m.NETWORK),endpoint=f'{m.ENDPOINT}:{m.PORT}',hist=hist,zone=zone_name(),refresh=False,dashboard_live=req.url.path=='/',accounting_status=accounting.get('status') if isinstance(accounting,dict) else None,metrics=monitor.metrics(),quota_summary=quota_summary,human=human,telemetry_fresh=fresh,history_fresh=history_fresh,telemetry_time=format_time(ts,zone_name()) if ts else '—',total_rate=total_rate,series=series,chart_max=chart_max,fmt=format_time,raw_up=sum(p['raw_up'] or 0 for p in rows),raw_down=sum(p['raw_down'] or 0 for p in rows))

@app.get('/peers/new')
def new(req:Request):
    require(req); return render(req,'edit.html',p={'name':'','description':'','ip':'','routes':'0.0.0.0/0','ipv6_protect':1,'dns':m.DNS,'dns_mode':'pihole' if m.pihole_enabled() else 'default','mtu':'','keepalive':25,'category':'','expiry_value':''},pid=None,message='')

@app.get('/peers/{pid}/edit')
def edit(req:Request,pid:int):
    require(req); p=dict(peer(pid)); p['expiry_value']=datetime.fromtimestamp(p['expires'],ZoneInfo(zone_name())).strftime('%Y-%m-%dT%H:%M') if p['expires'] else ''; return render(req,'edit.html',p=p,pid=pid,message='')

async def sync_message(req):
    try:
        await asyncio.to_thread(sync); flash(req,'Cambios aplicados.','Changes applied.')
    except (OSError,ValueError,RuntimeError): flash(req,'Cambios guardados; aplicación pendiente. Comprueba el agente.','Changes saved; pending application. Check agent.')

@app.post('/peers/save')
async def save(req:Request):
    require(req); f=await checked(req); pid=None
    async with lock:
        try:
            if f.get('id'): pid=int(f['id'])
            current=peer(pid) if pid else None
            with m.db() as c:
                c.execute('BEGIN IMMEDIATE'); vals=m.fields(c,f,current); dns_mode=m.dns_choice(f,current); psk,acl=m.peer_security(f,current)
                category=str(f.get('category','')).strip(); expiry=str(f.get('expiry_value','')); expires=int(datetime.strptime(expiry,'%Y-%m-%dT%H:%M').replace(tzinfo=ZoneInfo(zone_name())).timestamp()) if expiry else 0
                if len(category)>80 or expires<0: raise ValueError('invalid expiry/category')
                ipv6_protect=str(f.get('ipv6_protect',current['ipv6_protect'] if current else 1))
                if ipv6_protect not in ('0','1'): raise ValueError('invalid IPv6 setting')
                supplied=str(f.get('client_public','')).strip()
                if supplied:
                    supplied=m.client_public_key(supplied)
                    if not current or supplied!=current['public']:
                        if c.execute('SELECT 1 FROM peer_history WHERE public=?',(supplied,)).fetchone(): raise ValueError('public key already used')
                if pid:
                    if supplied and current['private']: raise ValueError('cannot change key ownership by editing')
                    if supplied and supplied!=current['public']:
                        c.execute('UPDATE peers SET public=? WHERE id=?',(supplied,pid))
                        c.execute('INSERT INTO peer_history VALUES(?,?,?)',(supplied,pid,vals[0]))
                        if portal.enabled(c,pid): portal.issue(c,pid); audit(c,'portal_issued',pid)
                        m.replace_pihole_admin_key(c,current['public'],supplied); audit(c,'rotate',pid)
                    c.execute('UPDATE peers SET dns_mode=? WHERE id=?',(dns_mode,pid)); c.execute('DELETE FROM delivery_links WHERE pid=?',(pid,))
                    c.execute('UPDATE peers SET name=?,description=?,ip=?,routes=?,dns=?,mtu=?,keepalive=? WHERE id=?',(*vals,pid)); audit(c,'edit',pid); c.execute('UPDATE peer_history SET name=? WHERE peer_id=?',(vals[0],pid)); c.execute('UPDATE peers SET category=?,expires=? WHERE id=?',(category,expires,pid))
                else:
                    private,public=('',supplied) if supplied else m.keys(); cur=c.execute('INSERT INTO peers(name,description,ip,routes,dns,mtu,keepalive,private,public) VALUES(?,?,?,?,?,?,?,?,?)',(*vals,private,public)); audit(c,'create',cur.lastrowid); c.execute('INSERT INTO peer_history VALUES(?,?,?)',(public,cur.lastrowid,vals[0])); c.execute('UPDATE peers SET category=?,expires=? WHERE id=?',(category,expires,cur.lastrowid)); c.execute('UPDATE peers SET dns_mode=? WHERE id=?',(dns_mode,cur.lastrowid)); portal.issue(c,cur.lastrowid); audit(c,'portal_issued',cur.lastrowid)
                c.execute('UPDATE peers SET psk=?,acl=?,ipv6_protect=? WHERE id=?',(psk,acl,int(ipv6_protect),pid or cur.lastrowid))
        except (ValueError, sqlite3.IntegrityError):
            return render(req,'edit.html',p=dict(f),pid=pid,message=tr(req,'Datos no válidos o IP duplicada.','Invalid data or duplicate IP.'))
        await sync_message(req)
    return redirect('/peers')

@app.post('/peers/{pid}/action')
async def action(req:Request,pid:int):
    require(req); f=await checked(req); op=f.get('action')
    if op not in ('enable','disable','delete','rotate'): raise HTTPException(400,'Invalid operation')
    if op in ('delete','rotate') and f.get('confirm')!='yes': raise HTTPException(400,'Confirmation required')
    async with lock:
        old=peer(pid)
        with m.db() as c:
            if op=='delete':
                portal.revoke(c,pid); c.execute('DELETE FROM peers WHERE id=?',(pid,))
            elif op=='rotate':
                if not old['private']: raise HTTPException(409,'Client-owned key: replace public key in Edit')
                private,public=m.keys(); c.execute('UPDATE peers SET private=?,public=? WHERE id=?',(private,public,pid)); c.execute('INSERT INTO peer_history VALUES(?,?,?)',(public,pid,old['name']))
                if portal.enabled(c,pid):
                    portal.issue(c,pid); audit(c,'portal_issued',pid)
                m.replace_pihole_admin_key(c,old['public'],public)
            else: c.execute('UPDATE peers SET enabled=? WHERE id=?',(int(op=='enable'),pid))
            c.execute('DELETE FROM delivery_links WHERE pid=?',(pid,)); audit(c,op,pid,name=old['name'])
        await sync_message(req)
    return redirect('/peers')

@app.post('/peers/bulk')
async def bulk_peers(req:Request):
    require(req); f=await checked(req); op=f.get('action')
    try: ids=sorted({int(v) for v in f.getlist('peer_ids')})
    except ValueError: raise HTTPException(400,'Invalid peer IDs')
    category=str(f.get('category','')).strip()
    if not 1<=len(ids)<=50 or min(ids)<=0 or op not in ('enable','disable','category','delete') or len(category)>80 or f.get('confirm')!='yes': raise HTTPException(400,'Invalid or unconfirmed bulk operation')
    async with lock:
        with m.db() as c:
            c.execute('BEGIN IMMEDIATE')
            for pid in ids:
                old=c.execute('SELECT name FROM peers WHERE id=?',(pid,)).fetchone()
                if not old: raise HTTPException(409,'Selection changed; reload')
                if op=='delete':
                    portal.revoke(c,pid); c.execute('DELETE FROM peers WHERE id=?',(pid,)); c.execute('DELETE FROM delivery_links WHERE pid=?',(pid,))
                elif op=='category': c.execute('UPDATE peers SET category=? WHERE id=?',(category,pid))
                else: c.execute('UPDATE peers SET enabled=? WHERE id=?',(int(op=='enable'),pid))
                c.execute('DELETE FROM delivery_links WHERE pid=?',(pid,)); audit(c,'bulk_'+op,pid,name=old['name'])
        await sync_message(req)
    return redirect('/peers')

@app.get('/peers/{pid}/portal')
def portal_settings(req:Request,pid:int):
    require(req); p=peer(pid)
    with m.db() as c: enabled=portal.enabled(c,pid)
    return render(req,'portal_admin.html',p=p,enabled=enabled,portal_url=portal_url(),key=None)

def portal_url():
    port=os.getenv('PANEL_HTTPS_PORT','443')
    return f'https://{DOMAIN}'+(':'+port if port!='443' else '')+'/portal'

@app.post('/peers/{pid}/portal')
async def portal_change(req:Request,pid:int):
    require(req); f=await checked(req); p=peer(pid); op=f.get('action')
    if op not in ('issue','revoke') or f.get('confirm')!='yes': raise HTTPException(400,'Confirmation required')
    with m.db() as c:
        c.execute('BEGIN IMMEDIATE')
        c.execute('DELETE FROM delivery_links WHERE pid=?',(pid,))
        if op=='issue': key=portal.issue(c,pid); audit(c,'portal_issued',pid)
        else: portal.revoke(c,pid); audit(c,'portal_revoked',pid); key=None
    return render(req,'portal_admin.html',p=p,enabled=op=='issue',portal_url=portal_url(),key=key)

def portal_render(req,name,**kw):
    csrf_value=req.cookies.get(portal.CSRF)
    if not portal.valid(csrf_value): csrf_value=secrets.token_urlsafe(32)
    # Independent UI; no admin session or navigation is used by the portal.
    lang=kw.pop('lang',req.cookies.get('nwv_portal_lang',os.getenv('DEFAULT_LANG','es')))
    lang='en' if lang=='en' else 'es'
    r=templates.TemplateResponse(request=req,name=name,context={'version':VERSION,'revision':REVISION,'lang':lang,'t':lambda es,en:en if lang=='en' else es,'csrf':csrf_value,'portal_config':m.portal_config(),**kw})
    r.set_cookie(portal.CSRF,csrf_value,secure=True,httponly=True,samesite='strict',path='/',max_age=portal.TTL)
    return r

@app.get('/portal')
async def portal_page(req:Request):
    sid=req.cookies.get(portal.COOKIE)
    with m.db() as c: row=portal.current(c,sid)
    if row is None: return portal_render(req,'portal_login.html',message='')
    p=dict(row); pid=p['id']; zone=zone_name()
    section=req.query_params.get('section','summary')
    if section not in ('summary','usage','activity','renewals','events'): section='summary'
    hist=await history_data(7,zone=zone,filter_id=pid) if section in ('summary','usage') else None
    try:
        view=await asyncio.to_thread(call,'peer_view',pid=pid)
        if not isinstance(view,dict) or not {'quota','activity','events','sample'}<=set(view): view=None
    except (OSError,ValueError,RuntimeError,KeyError): view=None
    # Revocation/deletion during agent I/O must not leak a stale response.
    with m.db() as c: current=portal.current(c,sid)
    if current is None or current['id']!=pid: return redirect('/portal')
    p=dict(current); now=time.time(); sample=view.get('sample') if view else None
    fresh=bool(sample and 0<=now-sample<=20)
    records=[]
    if view:
        if section=='activity': records=view['activity']
        elif section=='renewals': records=[e for e in view['events'] if e[2] in ('renew','renew_early')]
        elif section=='events': records=view['events']
    page_size=20
    pages=max(1,(len(records)+page_size-1)//page_size)
    raw_page=req.query_params.get('page','1')
    page=min(pages,max(1,int(raw_page))) if re.fullmatch(r'[0-9]{1,9}',raw_page) else 1
    return portal_render(req,'portal_home.html',p=p,view=view,hist=hist,zone=zone,fmt=format_time,human=human,now=now,fresh=fresh,quota_view=quota_display(view['quota'] if view else None,fresh),section=section,records=records[(page-1)*page_size:page*page_size],page=page,pages=pages,record_count=len(records),page_size=page_size)

async def portal_checked(req):
    f=await req.form(max_fields=6,max_files=0)
    if not portal.csrf_ok(req.cookies.get(portal.CSRF),str(f.get('csrf',''))): raise HTTPException(403,'Invalid CSRF token')
    return f

@app.post('/portal/login')
async def portal_login(req:Request):
    f=await portal_checked(req); key=str(f.get('key','')).strip()
    with m.db() as c:
        session,pid=portal.login(c,key,origin=rate_limit.source(req))
        if pid is not None:
            portal.logout(c,req.cookies.get(portal.COOKIE)); audit(c,'portal_login',pid,actor='peer')
    if pid is None:
        return portal_render(req,'portal_login.html',message=session)
    r=redirect('/portal'); r.set_cookie(portal.COOKIE,session,secure=True,httponly=True,samesite='strict',path='/',max_age=portal.TTL)
    return r

@app.post('/portal/logout')
async def portal_logout(req:Request):
    await portal_checked(req)
    with m.db() as c: portal.logout(c,req.cookies.get(portal.COOKIE))
    r=redirect('/portal'); r.delete_cookie(portal.COOKIE,path='/',secure=True,httponly=True,samesite='strict'); return r

@app.post('/portal/language')
async def portal_language(req:Request):
    f=await portal_checked(req); section=f.get('section','summary'); page=str(f.get('page','1'))
    if section not in ('summary','usage','activity','renewals','events'): section='summary'
    if not re.fullmatch(r'[0-9]{1,9}',page): page='1'
    r=redirect(f'/portal?section={section}&page={page}')
    r.set_cookie('nwv_portal_lang','en' if f.get('lang')=='en' else 'es',secure=True,httponly=True,samesite='strict',path='/portal',max_age=portal.TTL)
    return r

@app.get('/peers/{pid}/config')
async def view_config(req:Request,pid:int):
    require(req); p=peer(pid)
    with m.db() as c:
        key=portal.recover(c,pid); enabled=portal.enabled(c,pid)
    return render(req,'config.html',p=p,portal_key=key,portal_enabled=enabled,portal_url=portal_url())

async def exported(pid,for_qr=False,template=False):
    peer(pid)
    try: state=await asyncio.to_thread(call,'stats')
    except (OSError,ValueError,RuntimeError): raise HTTPException(503,'Agent unavailable')
    with m.db() as c:
        p=c.execute('SELECT * FROM peers WHERE id=?',(pid,)).fetchone()
        if not p: raise HTTPException(404,'Peer not found')
        if not p['private'] and (not template or for_qr): raise HTTPException(409,'Client-owned key: template only')
        settings=m.comment_settings(c); key=portal.recover(c,pid) if p['private'] else None
        try: return m.comment_header(p,settings,portal_url(),key,RELEASE_LABEL,for_qr)+m.config(p,state['public'],template=template)
        except ValueError: raise HTTPException(409,'Configured DNS unavailable; edit peer or enable Pi-hole')

@app.post('/peers/{pid}/delivery')
async def delivery_issue(req:Request,pid:int):
    require(req); f=await checked(req)
    op=f.get('action')
    if op not in ('issue','revoke'): raise HTTPException(400,'Invalid operation')
    async with lock:
        p=peer(pid)
        token=None
        if op=='issue':
            try: minutes=int(f.get('minutes','15'))
            except ValueError: raise HTTPException(400,'Invalid expiry')
            if not 1<=minutes<=1440 or not p['enabled']: raise HTTPException(400,'Invalid expiry or suspended peer')
            cfg=await exported(pid); token=secrets.token_urlsafe(32)
        with m.db() as c:
            c.execute('DELETE FROM delivery_links WHERE pid=? OR expires<=?',(pid,int(time.time())))
            if token: c.execute('INSERT INTO delivery_links VALUES(?,?,?,?)',(portal.digest(token),pid,int(time.time())+minutes*60,hashlib.sha256(cfg.encode()).hexdigest()))
            audit(c,'delivery_'+op,pid)
    return render(req,'delivery_admin.html',p=p,link=portal_url().removesuffix('/portal')+'/delivery#'+token if token else None)

@app.get('/delivery')
def delivery_page(req:Request):
    return render(req,'delivery.html')

@app.post('/delivery')
async def delivery_redeem(req:Request):
    f=await req.form(max_fields=2,max_files=0); token=f.get('token','')
    if not portal.valid(token): raise HTTPException(404,'Invalid or expired link')
    async with lock:
        with m.db() as c:
            row=c.execute('SELECT * FROM delivery_links WHERE digest=? AND expires>?',(portal.digest(token),int(time.time()))).fetchone()
        if not row: raise HTTPException(404,'Invalid or expired link')
        pid=row['pid']; p=peer(pid)
        if not p['enabled'] or (p['expires'] and p['expires']<=time.time()): raise HTTPException(404,'Invalid or expired link')
        cfg=await exported(pid)
        if not hmac.compare_digest(row['config_digest'],hashlib.sha256(cfg.encode()).hexdigest()): raise HTTPException(409,'Configuration changed; request a new link')
        with m.db() as c:
            if c.execute('DELETE FROM delivery_links WHERE digest=? AND expires>?',(portal.digest(token),int(time.time()))).rowcount!=1: raise HTTPException(404,'Invalid or expired link')
            audit(c,'delivery_redeemed',pid,actor='delivery')
    return Response(cfg,media_type='application/octet-stream',headers={'Content-Disposition':f'attachment; filename="peer-{pid}.conf"'})

@app.get('/peers/{pid}/download')
async def download(req:Request,pid:int):
    require(req); p=peer(pid); external=not p['private']; cfg=await exported(pid,template=external)
    suffix='.conf.template' if external else '.conf'
    return Response(cfg,media_type='application/octet-stream',headers={'Content-Disposition':f'attachment; filename="peer-{pid}{suffix}"'})

@app.get('/peers/{pid}/qr')
async def qr(req:Request,pid:int):
    require(req); cfg=await exported(pid,for_qr=True); img=qrcode.make(cfg); out=io.BytesIO(); img.save(out,format='PNG')
    return Response(out.getvalue(),media_type='image/png')

def paginate(rows,page,params,per_page=50):
    from urllib.parse import urlencode
    pages=max(1,(len(rows)+per_page-1)//per_page); page=max(1,min(page,pages))
    def url(n): return '?'+urlencode({**params,'page':n})
    return rows[(page-1)*per_page:page*per_page],{'page':page,'pages':pages,'total':len(rows),'prev':url(page-1) if page>1 else None,'next':url(page+1) if page<pages else None}

def audit_retention(c):
    r=c.execute("SELECT value FROM settings WHERE key='audit_retention'").fetchone()
    return int(r[0]) if r and r[0] in ('0','30','90','365') else 0

def prune_audit():
    with m.db() as c:
        days=audit_retention(c)
        if days: c.execute("DELETE FROM audit WHERE ts < datetime('now',?)",(f'-{days} days',))

async def audit_rows(query='',limit=1000,category='',level='',start='',end=''):
    zone=ZoneInfo(zone_name()); lo=hi=None
    try:
        if start: lo=datetime.fromisoformat(start).replace(tzinfo=zone).timestamp()
        if end: hi=(datetime.fromisoformat(end).replace(tzinfo=zone)+timedelta(days=1)).timestamp()
        if lo is not None and hi is not None and lo>=hi: raise ValueError()
    except (ValueError,OverflowError): raise HTTPException(400,'Invalid date range')
    with m.db() as c:
        days=audit_retention(c)
        names={r[0]:r[1] for r in c.execute('SELECT peer_id,name FROM peer_history')}
        names.update({r[0]:r[1] for r in c.execute('SELECT id,name FROM peers')})
        rows=[dict(r) for r in c.execute("SELECT ts,action,peer_id,peer_name,actor,detail FROM audit ORDER BY id DESC LIMIT 10000")]
    agent_available=True
    try: raw=(await asyncio.to_thread(call,'audit_events'))['events']
    except (OSError,ValueError,RuntimeError,KeyError,TypeError): raw=[]; agent_available=False
    for pid,ts,action,u,d in raw:
        rows.append({'ts':datetime.fromtimestamp(ts,timezone.utc).strftime('%Y-%m-%d %H:%M:%S'),'action':'quota_event_'+action,'peer_id':pid,'peer_name':names.get(pid,''),'actor':'agent','detail':'','up':u,'down':d})
    out=[]
    for r in rows:
        ts=datetime.fromisoformat(r['ts']).replace(tzinfo=timezone.utc).timestamp()
        if lo is not None and ts<lo or hi is not None and ts>=hi: continue
        r['peer_name']=r['peer_name'] or names.get(r['peer_id'],'')
        r=event_meta.enrich(r); r['local']=format_time(ts,str(zone))
        if category and r['category']!=category or level and r['level']!=level: continue
        if query and query.casefold() not in ' '.join(str(r.get(k,'')) for k in ('action','peer_id','peer_name','es','en','detail')).casefold(): continue
        out.append(r)
    out.sort(key=lambda r:r['ts'],reverse=True)
    return out[:limit],agent_available,days

@app.get('/audit')
async def logs(req:Request,q:str='',category:str='',level:str='',start:str='',end:str='',page:int=1):
    require(req); q=q[:100]; rows,available,days=await audit_rows(q,1000,category,level,start,end)
    rows,pager=paginate(rows,page,dict(q=q,category=category,level=level,start=start,end=end))
    return render(req,'audit.html',rows=rows,pager=pager,q=q,category=category,level=level,start=start,end=end,available=available,days=days,meta=event_meta,human=human,zone=zone_name())

@app.get('/audit.csv')
async def logs_csv(req:Request,q:str='',category:str='',level:str='',start:str='',end:str=''):
    require(req); rows,_,_=await audit_rows(q[:100],10000,category,level,start,end); out=io.StringIO(); w=csv.writer(out)
    w.writerow(['utc','local','action','category','level','actor','peer_id','peer_name','detail','upload_bytes','download_bytes'])
    for r in rows: w.writerow([event_meta.csv_safe(r.get(k,'')) for k in ('ts','local','action','category','level','actor','peer_id','peer_name','detail','up','down')])
    return Response(out.getvalue(),media_type='text/csv; charset=utf-8',headers={'Content-Disposition':'attachment; filename="networld-vpn-audit.csv"'})

@app.post('/audit/retention')
async def audit_settings(req:Request):
    require(req); f=await checked(req); days=str(f.get('days',''))
    if days not in ('0','30','90','365') or f.get('confirm')!='yes': raise HTTPException(400,'Confirmation required')
    with m.db() as c:
        c.execute("INSERT INTO settings VALUES('audit_retention',?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",(days,)); audit(c,'audit_retention',detail=days+' days')
    await asyncio.to_thread(prune_audit)
    return redirect('/audit')

def update_channel():
    with m.db() as c:
        r=c.execute("SELECT value FROM settings WHERE key='update_channel'").fetchone()
    return r[0] if r and r[0] in ('stable','beta') else 'beta'

@app.get('/help')
def help_page(req:Request):
    require(req)
    return render(req,'help.html')

@app.get('/updates')
def updates(req:Request):
    require(req)
    return render(req,'updates.html',channel=update_channel(),result=None,checked_release=False,error=False,history=monitor.upgrade_history())

@app.post('/updates')
async def updates_check(req:Request):
    require(req); f=await checked(req); channel=str(f.get('channel',''))
    if channel not in ('stable','beta'): raise HTTPException(400,'Invalid channel')
    with m.db() as c:
        c.execute("INSERT INTO settings(key,value) VALUES('update_channel',?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",(channel,))
    result=None; error=False
    try: result=await asyncio.to_thread(releases.check,VERSION,channel)
    except (OSError,ValueError,TypeError): error=True
    return render(req,'updates.html',channel=channel,result=result,checked_release=True,error=error,history=monitor.upgrade_history())

@app.get('/maintenance')
async def maintenance_page(req:Request):
    require(req)
    report=await asyncio.to_thread(monitor.maintenance,m.DATA)
    return render(req,'maintenance.html',report=report,human=human)

@app.get('/maintenance.json')
async def maintenance_json(req:Request):
    require(req)
    report=await asyncio.to_thread(monitor.maintenance,m.DATA)
    return Response(json.dumps(report,ensure_ascii=False,indent=2),media_type='application/json',headers={'Content-Disposition':'attachment; filename="networld-vpn-maintenance.json"'})

@app.get('/diagnostics')
async def diagnostics(req:Request):
    require(req); report=None
    try: report=await asyncio.to_thread(call,'diagnostics')
    except (OSError,RuntimeError,ValueError): pass
    cert=await asyncio.to_thread(monitor.certificate,DOMAIN)
    return render(req,'diagnostics.html',report=report,cert=cert,zone=zone_name(),host_zone=host_zone())

def valid_admin_password(password):
    return 14 <= len(password) <= 1024


def store_admin_password(password, initial_only=False):
    if not valid_admin_password(password):
        sys.exit('Invalid password / Contraseña no válida')
    with m.db() as c:
        c.execute('BEGIN IMMEDIATE')
        if initial_only and c.execute('SELECT 1 FROM admin WHERE id=1').fetchone():
            print('Administrator already exists; unchanged / Administrador existente, sin cambios')
            return
        c.execute('INSERT INTO admin(id,password) VALUES(1,?) ON CONFLICT(id) DO UPDATE SET password=excluded.password',(PH.hash(password),)); rate_limit.clear_admin(c); c.execute('DELETE FROM attempts'); account.revoke(c); audit(c,'password_change')
    print('Administrator configured / Administrador configurado')


def create_admin():
    while True:
        a=getpass.getpass('Administrator password / Contraseña (14–1024): ')
        if not valid_admin_password(a):
            print('Invalid length / Longitud inválida', file=sys.stderr); continue
        if a!=getpass.getpass('Confirm / Confirmar: '):
            print('Passwords do not match / No coinciden', file=sys.stderr); continue
        store_admin_password(a)
        return


def create_initial_admin_stdin():
    # Installer-only, bounded pipe input. No arguments, env, files or echo.
    raw=sys.stdin.buffer.readline(4097)
    if not raw.endswith(b'\n') or sys.stdin.buffer.read(1):
        sys.exit('Invalid password input / Entrada inválida')
    try: password=raw[:-1].decode('utf-8')
    except UnicodeError: sys.exit('Invalid password encoding')
    store_admin_password(password, initial_only=True)

@app.post('/theme')
async def theme(req:Request):
    f=await checked(req)
    if f.get('theme') in ('dark','light','auto'): req.session['theme']=f['theme']
    return_to=str(f.get('return_to',''))
    if auth(req) and re.fullmatch(r'/(?:[A-Za-z0-9_-]+/)*[A-Za-z0-9_-]*',return_to) and not return_to.startswith('//'):
        return redirect(return_to)
    return redirect('/' if auth(req) else '/login')

_history_cache={}

async def history_data(days=7,start=None,end=None,zone=None,filter_id=None,cache=False):
    z=ZoneInfo(zone or 'UTC'); today=datetime.now(z).replace(hour=0,minute=0,second=0,microsecond=0)
    start=start or today-timedelta(days=days-1); end=end or today+timedelta(days=1)
    with m.db() as c:
        mapping={r['public']:(r['peer_id'],r['name']) for r in c.execute('SELECT * FROM peer_history'+(' WHERE peer_id=?' if filter_id is not None else ''),(filter_id,) if filter_id is not None else ())}
        active={r[0] for r in c.execute('SELECT id FROM peers'+(' WHERE id=?' if filter_id is not None else ''),(filter_id,) if filter_id is not None else ())}
    keys=[k for k,(pid,name) in mapping.items() if pid==filter_id] if filter_id is not None else None
    args={'start':int(start.timestamp()),'end':int(end.timestamp())}
    if zone is not None or filter_id is not None: args.update(zone=zone or 'UTC',keys=keys)
    key=(args['start'],args['end'],zone,call)
    cached=_history_cache.get(key) if cache and filter_id is None else None
    if cached and time.monotonic()-cached[0]<8:
        raw=cached[1]
    else:
        try: raw=await asyncio.to_thread(call,'history',**args)
        except (OSError,ValueError,RuntimeError,KeyError): return None
        if not isinstance(raw,dict) or not {'totals','selected','days','last_sample'}<=raw.keys(): return None
        if cache and filter_id is None:
            _history_cache.clear(); _history_cache[key]=(time.monotonic(),raw)
    def aggregate(rows):
        out={}
        for key,u,d in rows:
            pid,name=mapping.get(key,('unknown','—'))
            if filter_id is not None and pid!=filter_id: continue
            prev=out.get(pid,(0,0)); out[pid]=(prev[0]+u,prev[1]+d)
        return out
    total=aggregate(raw['totals']); selected=aggregate(raw['selected']); names={pid:name for pid,name in mapping.values()}
    rows=[{'id':pid,'name':names.get(pid,'—'),'deleted':pid not in active,'up':human(u),'down':human(d),'total':human(u+d),'up_bytes':u,'down_bytes':d} for pid,(u,d) in sorted(selected.items(),key=lambda r:-(sum(r[1])))]
    byday={ts if isinstance(ts,str) else datetime.fromtimestamp(ts,timezone.utc).date().isoformat():(u,d) for ts,u,d in raw['days']}; count=(end.date()-start.date()).days
    maxval=max([1]+[max(v) for v in byday.values()]); chart=[]
    for i in range(count):
        date=start+timedelta(days=i); u,d=byday.get(date.date().isoformat(),(0,0)); chart.append({'date':date.strftime('%Y-%m-%d'),'up':human(u),'down':human(d),'u':round(u/maxval*100),'d':round(d/maxval*100)})
    return {'last_ts':raw.get('last_sample'),'up':sum(v[0] for v in total.values()),'down':sum(v[1] for v in total.values()),'by_id':total,'rows':rows,'chart':chart,'axis':[human(maxval*i/4) for i in (4,3,2,1,0)],'period_up':human(sum(v[0] for v in selected.values())),'period_down':human(sum(v[1] for v in selected.values())),'last':format_time(raw['last_sample'],zone or 'UTC') if raw['last_sample'] else '—'}

async def get_period(period,start,end,filter_id):
    zone=zone_name(); z=ZoneInfo(zone)
    try:
        if period=='custom':
            a=datetime.strptime(start,'%Y-%m-%d').replace(tzinfo=z); b=datetime.strptime(end,'%Y-%m-%d').replace(tzinfo=z)+timedelta(days=1)
            if not 1<=(b-a).days<=366 or a.timestamp()<0: raise ValueError()
            return await history_data(start=a,end=b,zone=zone,filter_id=filter_id)
        if period in ('1','7','30'): return await history_data(int(period),zone=zone,filter_id=filter_id)
        raise ValueError()
    except (ValueError,OverflowError): raise HTTPException(400,'Invalid period (1–366 days)')

@app.get('/peers/{pid}/rates')
async def peer_rates(req:Request,pid:int):
    require(req); p=peer(pid)
    try: state=await asyncio.to_thread(call,'stats')
    except (OSError,ValueError,RuntimeError): raise HTTPException(503,'Agent unavailable')
    tele=state.get('telemetry',{}); ts=tele.get('ts')
    rate=tele.get('rates',{}).get(p['public']) if ts and 0<=time.time()-ts<=20 else None
    return {'ts':ts,'upload':rate[0] if rate else None,'download':rate[1] if rate else None}

@app.get('/statistics/live')
@app.get('/statistics')
async def statistics(req:Request,period:str='7',start:str='',end:str='',peer_id:str='',page:int=1):
    require(req)
    try: peer_id=int(peer_id) if peer_id else None
    except ValueError: raise HTTPException(400,'Invalid peer')
    hist=await get_period(period,start,end,peer_id)
    pager=None
    if hist: hist['rows'],pager=paginate(hist['rows'],page,dict(period=period,start=start,end=end,peer_id=peer_id or ''))
    if req.url.path=='/statistics/live':
        return render(req,'statistics_data.html',hist=hist,pager=pager)
    with m.db() as c: options=c.execute('SELECT peer_id,MAX(name) AS name FROM peer_history GROUP BY peer_id ORDER BY name').fetchall()
    return render(req,'statistics.html',hist=hist,pager=pager,period=period,start=start,end=end,options=options,peer_id=peer_id,zone=zone_name(),statistics_live=True)

@app.get('/statistics.csv')
async def statistics_csv(req:Request,period:str='7',start:str='',end:str='',peer_id:str=''):
    require(req)
    try: peer_id=int(peer_id) if peer_id else None
    except ValueError: raise HTTPException(400,'Invalid peer')
    hist=await get_period(period,start,end,peer_id)
    if hist is None: raise HTTPException(503,'History unavailable')
    out=io.StringIO(); w=csv.writer(out); w.writerow(['peer_id','name','download_bytes','upload_bytes','total_bytes'])
    for p in hist['rows']:
        name=p['name']; name="'"+name if name.lstrip().startswith(('=','+','-','@')) or name.startswith(('\t','\r','\n')) else name
        w.writerow([p['id'],name,p['down_bytes'],p['up_bytes'],p['up_bytes']+p['down_bytes']])
    return Response(out.getvalue(),media_type='text/csv; charset=utf-8',headers={'Content-Disposition':'attachment; filename="networld-vpn-statistics.csv"'})

@app.get('/server')
async def server(req:Request):
    require(req)
    cert=await asyncio.to_thread(monitor.certificate,DOMAIN)
    proxy=os.getenv('TLS_PROXY','external')
    status=certificate_status()
    with m.db() as c: totp_enabled=bool(account.get(c)['totp'])
    # After a successful migration the panel itself need not restart.
    if proxy=='local' and cert.get('ok') and "let's encrypt" in cert.get('issuer','').lower(): proxy='manual'
    return render(req,'server.html',cert=cert,metrics=monitor.metrics(),human=human,domain=DOMAIN,endpoint=m.ENDPOINT,port=m.PORT,network=str(m.NETWORK),dns=m.DNS,proxy=proxy,https_port=os.getenv('PANEL_HTTPS_PORT','443'),acme=status,acme_ready=certificate_control_ready() and proxy in ('local','manual'),totp_enabled=totp_enabled,message=req.session.pop('message',''))

CERT_SOCKET=Path('/exports/certificate.sock')

def certificate_control_ready():
    try: return CERT_SOCKET.is_socket() and not CERT_SOCKET.is_symlink() and os.access(CERT_SOCKET,os.W_OK)
    except OSError: return False

def certificate_status():
    r=monitor.read_export('certificate-status.json')
    if not isinstance(r,dict) or r.get('phase') not in ('starting','waiting','dns_not_ready','validating','applying','success','failed','cancelled') or not isinstance(r.get('job'),str) or not re.fullmatch(r'[a-f0-9]{32}',r['job']) or type(r.get('updated')) is not int: return {}
    status={k:r[k] for k in ('phase','job','updated')}
    if status['phase'] in ('starting','waiting','dns_not_ready','validating','applying') and time.time()-status['updated']>1600: status['phase']='failed'
    if status['phase'] in ('waiting','dns_not_ready'):
        if r.get('name')!='_acme-challenge.'+DOMAIN.lower() or not isinstance(r.get('value'),str) or not re.fullmatch(r'[A-Za-z0-9_-]{43}',r['value']): return {}
        status.update(name=r['name'],value=r['value'])
        if type(r.get('expires')) is int and r['updated']<=r['expires']<=r['updated']+900: status['expires']=r['expires']
    if r.get('reason') in ('dns_timeout','acme_or_tls'): status['reason']=r['reason']
    return status

def certificate_request(op,job):
    with socket.socket(socket.AF_UNIX,socket.SOCK_STREAM) as conn:
        conn.settimeout(8); conn.connect(str(CERT_SOCKET))
        conn.sendall(json.dumps({'op':op,**({'job':job} if op!='start' else {})}).encode()+b'\n')
        with conn.makefile('rb') as f: reply=json.loads(f.readline(1024))
        if reply=={'ok':True}: return True
        if isinstance(reply,dict) and reply.get('ok') is False and reply.get('reason') in ('busy_or_stale','host_permissions','host_error'): return reply['reason']
        return False

@app.get('/server/certificate/status')
async def server_certificate_status(req:Request):
    require(req)
    state=certificate_status()
    return {**{k:state[k] for k in ('phase','job','expires') if k in state},'now':int(time.time()),'ready':certificate_control_ready()}

@app.post('/server/certificate')
async def server_certificate(req:Request):
    require(req); f=await checked(req); op=str(f.get('op','')); job=str(f.get('job',''))
    if op not in ('start','check','cancel') or (op!='start' and not re.fullmatch(r'[a-f0-9]{32}',job)) or not certificate_control_ready() or os.getenv('TLS_PROXY','external') not in ('local','manual'):
        raise HTTPException(400,'Invalid certificate operation')
    with m.db() as c:
        if not verify_current(c,req,str(f.get('current','')),second=lambda: not account.get(c)['totp'] or account.verify_second(c,str(f.get('code','')),allow_recovery=False)):
            flash(req,'Verificación incorrecta.','Verification failed.'); return redirect('/server')
    try: result=await asyncio.to_thread(certificate_request,op,job)
    except (OSError,ValueError,RuntimeError): result='unavailable'
    ok=result is True
    with m.db() as c: audit(c,'certificate_'+op+('_requested' if ok else '_rejected'))
    if ok: flash(req,'Solicitud enviada. El estado se actualiza automáticamente.','Request submitted. Status refreshes automatically.')
    elif result=='host_permissions': flash(req,'Permisos del controlador incorrectos. Ejecuta certificates.sh enable desde SSH como root.','Incorrect controller permissions. Run certificates.sh enable as root over SSH.')
    elif result=='busy_or_stale': flash(req,'Hay otra solicitud activa, el desafío ha cambiado o aún no han pasado 60 segundos. Comprueba el estado.','Another request is active, the challenge changed, or the 60-second cooldown has not elapsed. Check status.')
    elif result=='unavailable': flash(req,'No se pudo comunicar con el controlador. Comprueba el socket desde SSH.','Could not contact the controller. Check the socket over SSH.')
    else: flash(req,'Solicitud no aceptada. Revisa journalctl -u networld-vpn-certificate* desde SSH.','Request rejected. Inspect journalctl -u networld-vpn-certificate* over SSH.')
    return redirect('/server')

def host_zone():
    value=os.getenv('NWV_HOST_ZONE','UTC')
    try: ZoneInfo(value); return value
    except (ValueError,ZoneInfoNotFoundError): return 'UTC'

def zone_mode():
    with m.db() as c: r=c.execute("SELECT value FROM settings WHERE key='zone'").fetchone()
    return r[0] if r else 'auto'

def zone_name():
    value=zone_mode(); return host_zone() if value=='auto' else value

def format_time(ts,zone):
    return datetime.fromtimestamp(ts,ZoneInfo(zone)).strftime('%Y-%m-%d %H:%M:%S %Z') if ts else '—'

@app.get('/settings')
def settings(req:Request):
    require(req)
    with m.db() as c:
        portal_cidrs=portal_access.read(c); a=dict(account.get(c)); sessions=c.execute('SELECT token,created,expires FROM admin_sessions WHERE expires>? ORDER BY created DESC',(int(time.time()),)).fetchall(); remaining=c.execute('SELECT count(*) FROM recovery_codes').fetchone()[0]
    return render(req,'settings.html',portal_cidrs=portal_cidrs,portal_config=m.portal_config(),thresholds=m.quota_thresholds(),zone=zone_name(),zone_mode=zone_mode(),host_zone=host_zone(),zones=sorted(available_timezones()),account=a,sessions=sessions,remaining=remaining,current_session=account.digest(req.session['sid']),fmt=format_time,message=req.session.pop('message',''))

@app.get('/settings/config-files')
def config_files(req:Request):
    require(req)
    with m.db() as c: values=m.comment_settings(c)
    return render(req,'config_files.html',values=values,message=req.session.pop('message',''))

@app.post('/settings/config-files')
async def save_config_files(req:Request):
    require(req); f=await checked(req)
    try: values=m.validate_comments(f)
    except ValueError: raise HTTPException(400,'Invalid comment settings')
    with m.db() as c:
        c.executemany('INSERT INTO settings VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value',[('conf_'+k,v) for k,v in values.items()]); audit(c,'config_file_settings')
    return redirect('/settings/config-files')

def pihole_control_ready():
    try:
        p=Path('/run/nwv-pihole-control/control.sock')
        return p.is_socket() and not p.is_symlink() and os.access(p,os.W_OK)
    except OSError: return False

PIHOLE_CA=Path('/exports/pihole-ca.crt')

def public_pihole_ca():
    if not m.pihole_enabled() or not m.pihole_https_domain(): return None
    try:
        if PIHOLE_CA.is_symlink() or not PIHOLE_CA.is_file() or PIHOLE_CA.stat().st_size>16384: return None
        data=PIHOLE_CA.read_bytes()
        if data.count(b"-----BEGIN CERTIFICATE-----")!=1 or data.count(b"-----END CERTIFICATE-----")!=1 or b"PRIVATE KEY" in data: return None
        cert=x509.load_pem_x509_certificate(data)
        if not cert.extensions.get_extension_for_class(x509.BasicConstraints).value.ca: return None
        if cert.not_valid_after_utc<=datetime.now(timezone.utc): return None
        return cert.public_bytes(serialization.Encoding.PEM),cert.fingerprint(hashes.SHA256()).hex()
    except (OSError,ValueError,x509.ExtensionNotFound): return None

@app.get('/services/pihole/ca')
def download_pihole_ca(req:Request):
    require(req)
    result=public_pihole_ca()
    if result is None: raise HTTPException(404,'CA not confirmed')
    return Response(result[0],media_type='application/x-pem-file',headers={'Content-Disposition':'attachment; filename="pihole-ca.crt"'})

def first_pihole_admin():
    if not m.pihole_enabled() or not m.pihole_https_domain() or not public_pihole_ca(): raise ValueError('Private HTTPS and CA required')
    # Invoked explicitly by root on a fresh installation, never a public endpoint.
    with m.db() as c:
        c.execute('BEGIN IMMEDIATE')
        if c.execute('SELECT COUNT(*) FROM peers').fetchone()[0]: raise ValueError('Peers already exist; authorize one in the panel')
        vals=m.fields(c,{'name':'Pi-hole Admin','description':'Administrative device','routes':f'{m.SERVER}/32','dns_mode':'pihole','keepalive':'25'})
        private,public=m.keys()
        cur=c.execute('INSERT INTO peers(name,description,ip,routes,dns,mtu,keepalive,private,public,dns_mode) VALUES(?,?,?,?,?,?,?,?,?,?)',(*vals,private,public,'pihole'))
        pid=cur.lastrowid
        c.execute('INSERT INTO peer_history VALUES(?,?,?)',(public,pid,vals[0]))
        portal.issue(c,pid)
        c.execute("INSERT INTO settings VALUES('pihole_admin_keys',?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",(json.dumps([public]),))
        audit(c,'create',pid,actor='console'); audit(c,'portal_issued',pid,actor='console'); audit(c,'pihole_access_change',detail='1',actor='console')
    sync()
    return pid

@app.get('/services/pihole')
async def pihole_service(req:Request):
    require(req)
    with m.db() as c:
        selected=c.execute("SELECT COUNT(*) FROM peers WHERE dns_mode='pihole'").fetchone()[0]
        total=c.execute('SELECT COUNT(*) FROM peers').fetchone()[0]
    status=None
    if m.pihole_enabled():
        try: status=await asyncio.to_thread(call,'pihole_status')
        except (OSError,ValueError,RuntimeError): pass
    with m.db() as c:
        admin_peers=c.execute('SELECT id,name,ip,public,enabled FROM peers ORDER BY name,id').fetchall()
        admin_keys=m.pihole_admin_keys(c)
        totp_enabled=bool(account.get(c)['totp'])
    ca=public_pihole_ca()
    ca_days=(x509.load_pem_x509_certificate(ca[0]).not_valid_after_utc-datetime.now(timezone.utc)).days if ca else None
    return render(req,'pihole.html',summary=monitor.pihole_summary(m.pihole_https_domain()),leaf_cert=monitor.pihole_certificate(m.pihole_https_domain()),ca_days=ca_days,ca_fingerprint=ca[1] if ca else '',selected=selected,total=total,status=status,dns=str(m.SERVER),admin_port=os.getenv('NWV_PIHOLE_ADMIN_PORT','18081'),https_domain=m.pihole_https_domain(),admin_peers=admin_peers,admin_keys=admin_keys,totp_enabled=totp_enabled,control_ready=pihole_control_ready(),message=req.session.pop('message',''))

@app.post('/services/pihole/access')
async def pihole_access(req:Request):
    require(req); f=await checked(req)
    if not m.pihole_https_domain() or f.get('confirm')!='yes': raise HTTPException(400,'Private HTTPS not configured or confirmation missing')
    keys=set(str(x) for x in f.getlist('admin_keys'))
    if len(keys)>50: raise HTTPException(400,'Too many administrative peers')
    async with lock:
        with m.db() as c:
            valid={r[0] for r in c.execute('SELECT public FROM peers')}
            if not keys<=valid: raise HTTPException(400,'Unknown peer')
            if not verify_current(c,req,str(f.get('current','')),second=lambda: not account.get(c)['totp'] or account.verify_second(c,str(f.get('code','')),allow_recovery=False)):
                flash(req,'Verificación incorrecta.','Verification failed.'); return redirect('/services/pihole')
            c.execute("INSERT INTO settings VALUES('pihole_admin_keys',?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",(json.dumps(sorted(keys)),)); audit(c,'pihole_access_change',detail=str(len(keys)))
        try:
            await asyncio.to_thread(sync)
            flash(req,'Permisos guardados y enviados al agente.','Permissions saved and sent to the agent.')
        except (OSError,ValueError,RuntimeError):
            flash(req,'Permisos guardados, pero el agente no confirmó. No confíes en la revocación hasta verificarla.','Permissions saved but agent did not confirm. Do not rely on revocation until verified.')
    return redirect('/services/pihole')

def pihole_password_request(password):
    # Narrow, opt-in local control socket; never send commands or Docker access.
    with socket.socket(socket.AF_UNIX,socket.SOCK_STREAM) as conn:
        conn.settimeout(260); conn.connect('/run/nwv-pihole-control/control.sock')
        conn.sendall(json.dumps({'op':'password','password':password}).encode()+b'\n')
        with conn.makefile('rb') as f: result=json.loads(f.readline(4096))
    return result=={'ok':True}

@app.post('/services/pihole/password')
async def pihole_password(req:Request):
    require(req); f=await checked(req); new=str(f.get('new',''))
    if not m.pihole_enabled():
        flash(req,'Pi-hole no está habilitado.','Pi-hole is not enabled.'); return redirect('/services/pihole')
    if not re.fullmatch(r'[A-Za-z0-9_@#!%+=.,:?-]{12,128}',new):
        flash(req,'Usa de 12 a 128 caracteres permitidos: letras, números y _ @ # ! % + = . , : ? - (sin espacios).','Use 12–128 allowed characters: letters, digits and _ @ # ! % + = . , : ? - (no spaces).'); return redirect('/services/pihole')
    if new!=f.get('repeat'):
        flash(req,'Las contraseñas nuevas no coinciden.','New passwords do not match.'); return redirect('/services/pihole')
    if f.get('confirm')!='yes':
        flash(req,'Confirma la breve interrupción DNS.','Confirm the brief DNS interruption.'); return redirect('/services/pihole')
    with m.db() as c:
        if not verify_current(c,req,str(f.get('current','')),second=lambda: not account.get(c)['totp'] or account.verify_second(c,str(f.get('code','')),allow_recovery=False)):
            flash(req,'Verificación incorrecta.','Verification failed.'); return redirect('/services/pihole')
    try: ok=await asyncio.to_thread(pihole_password_request,new)
    except (OSError,ValueError,RuntimeError): ok=False
    with m.db() as c: audit(c,'pihole_password_change' if ok else 'pihole_password_unconfirmed')
    if ok: flash(req,'Contraseña de Pi-hole actualizada.','Pi-hole password updated.')
    else: flash(req,'Cambio no confirmado. Comprueba el servicio desde la consola antes de reintentar.','Change unconfirmed. Check the service from the console before retrying.')
    return redirect('/services/pihole')

@app.post('/settings/service')
async def service_settings(req:Request):
    require(req); f=await checked(req)
    name=str(f.get('name','')).strip(); support=str(f.get('support','')).strip(); message=str(f.get('message','')).strip()
    try:
        warning=int(f.get('warning',80)); critical=int(f.get('critical',90))
        if not 1<=warning<critical<=99 or len(name)>80 or len(message)>1000 or not m.valid_support(support): raise ValueError()
    except ValueError: raise HTTPException(400,'Invalid service settings')
    with m.db() as c:
        c.executemany('INSERT INTO settings VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value',[('portal_name',name),('portal_support',support),('portal_message',message),('quota_warning',str(warning)),('quota_critical',str(critical))]); audit(c,'service_settings')
    return redirect('/settings')

@app.post('/settings/portal-access')
async def save_portal_access(req:Request):
    require(req); f=await checked(req)
    try: value=portal_access.normalize(str(f.get('mode','')),str(f.get('cidrs','')))
    except ValueError: raise HTTPException(400,'Invalid portal access policy')
    with m.db() as c:
        c.execute('BEGIN IMMEDIATE')
        if not verify_current(c,req,str(f.get('current',''))):
            flash(req,'Contraseña incorrecta o demasiados intentos.','Invalid password or too many attempts.'); return redirect('/settings')
        portal_access.save(c,value); audit(c,'portal_access_change')
    flash(req,'Política del portal guardada.','Portal access policy saved.'); return redirect('/settings')

@app.post('/settings/zone')
async def change_zone(req:Request):
    require(req); f=await checked(req); zone=str(f.get('zone',''))
    try:
        if zone!='auto' and zone not in available_timezones(): raise ValueError()
    except (ValueError,ZoneInfoNotFoundError):
        flash(req,'Zona horaria IANA no válida.','Invalid IANA time zone.'); return redirect('/settings')
    with m.db() as c:
        c.execute("INSERT INTO settings VALUES('zone',?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",(zone,)); audit(c,'timezone_change')
    flash(req,'Zona guardada; las cuotas existentes conservan su zona.','Time zone saved; existing quotas keep their own zone.'); return redirect('/settings')

def verify_current(c, req, password, *, second=None):
    sid=req.session.get('sid')
    if not account.active(c,sid) or not rate_limit.reauth(c,sid): return False
    r=c.execute('SELECT password FROM admin WHERE id=1').fetchone()
    try: ok=bool(r and len(password)<=1024 and PH.verify(r[0],password))
    except VerificationError: ok=False
    if ok and second is not None: ok=bool(second())
    if ok: rate_limit.reauth_success(c,sid)
    return ok

@app.post('/settings/profile')
async def save_account(req:Request):
    require(req); f=await checked(req)
    try: values=account.profile(str(f.get('username','')),str(f.get('email','')),str(f.get('fullname','')))
    except ValueError: flash(req,'Perfil no válido.','Invalid profile.'); return redirect('/settings')
    with m.db() as c:
        c.execute('BEGIN IMMEDIATE')
        if not verify_current(c,req,str(f.get('current',''))): flash(req,'Contraseña incorrecta o demasiados intentos.','Invalid password or too many attempts.'); return redirect('/settings')
        c.execute("UPDATE account SET username=?,email=?,fullname=?,pending='',pending_until=0 WHERE id=1",values); account.revoke(c); audit(c,'profile_change')
    req.session.clear(); return redirect('/login')

@app.post('/settings/2fa/start')
async def start_2fa(req:Request):
    require(req); f=await checked(req)
    with m.db() as c:
        c.execute('BEGIN IMMEDIATE')
        if account.get(c)['totp'] or not verify_current(c,req,str(f.get('current',''))): flash(req,'No se pudo iniciar 2FA.','Could not start 2FA.'); return redirect('/settings')
        pending=account.encrypt(account.new_secret())
        c.execute('UPDATE account SET pending=?,pending_until=? WHERE id=1',(pending,int(time.time())+600))
    req.session['setup_2fa']=account.digest(pending)
    return redirect('/settings/2fa')

def setup_valid(req,a):
    marker=req.session.get('setup_2fa')
    return bool(isinstance(marker,str) and a['pending'] and not a['totp'] and a['pending_until']>time.time() and hmac.compare_digest(marker,account.digest(a['pending'])))

@app.get('/settings/2fa')
def setup_2fa(req:Request):
    require(req)
    with m.db() as c: a=account.get(c)
    if not setup_valid(req,a): return redirect('/settings')
    return render(req,'setup2fa.html',secret=account.decrypt(a['pending']),message=req.session.pop('message',''))

@app.get('/settings/2fa/qr')
def setup_qr(req:Request):
    require(req)
    with m.db() as c: a=account.get(c)
    if not setup_valid(req,a): raise HTTPException(404)
    out=io.BytesIO(); qrcode.make(account.uri(account.decrypt(a['pending']),a['username'])).save(out,format='PNG'); return Response(out.getvalue(),media_type='image/png')

@app.post('/settings/2fa/enable')
async def enable_2fa(req:Request):
    require(req); f=await checked(req)
    with m.db() as c:
        c.execute('BEGIN IMMEDIATE'); a=account.get(c)
        if not setup_valid(req,a): return redirect('/settings')
        step=account.match(account.decrypt(a['pending']),str(f.get('code','')))
        if not verify_current(c,req,str(f.get('current','')),second=lambda: step is not None): flash(req,'Verificación incorrecta o demasiados intentos.','Verification failed or too many attempts.'); return redirect('/settings/2fa')
        c.execute("UPDATE account SET totp=pending,pending='',pending_until=0,last_step=? WHERE id=1",(step,)); codes=account.recovery(c); account.revoke(c); audit(c,'2fa_enabled')
    req.session.clear(); return render(req,'recovery.html',codes=codes)

@app.post('/settings/2fa/disable')
async def disable_2fa(req:Request):
    require(req); f=await checked(req)
    with m.db() as c:
        c.execute('BEGIN IMMEDIATE')
        if not verify_current(c,req,str(f.get('current','')),second=lambda: account.verify_second(c,str(f.get('code','')))):
            flash(req,'Verificación incorrecta.','Verification failed.'); return redirect('/settings')
        c.execute("UPDATE account SET totp='',last_step=-1,pending='',pending_until=0 WHERE id=1"); c.execute('DELETE FROM recovery_codes'); account.revoke(c); audit(c,'2fa_disabled')
    req.session.clear(); return redirect('/login')

@app.post('/settings/sessions/revoke')
async def revoke_sessions(req:Request):
    require(req); f=await checked(req)
    with m.db() as c:
        c.execute('BEGIN IMMEDIATE')
        if not verify_current(c,req,str(f.get('current',''))): flash(req,'Verificación incorrecta.','Verification failed.'); return redirect('/settings')
        account.revoke(c); audit(c,'sessions_revoked')
    req.session.clear(); return redirect('/login')

@app.post('/settings/password')
async def change_password(req:Request):
    require(req); f=await checked(req); current=str(f.get('current','')); new=str(f.get('new','')); confirm=str(f.get('confirm',''))
    if not 14<=len(new)<=1024 or new!=confirm or len(current)>1024:
        flash(req,'Contraseña nueva no válida o no coincide.','Invalid new password or confirmation.'); return redirect('/settings')
    async with lock:
        with m.db() as c:
            c.execute('BEGIN IMMEDIATE'); r=c.execute('SELECT password FROM admin WHERE id=1').fetchone()
            if not r or not hmac.compare_digest(req.session.get('stamp',''),stamp(r[0])): raise HTTPException(401,'Authentication required')
            if not verify_current(c,req,current):
                flash(req,'Contraseña incorrecta o demasiados intentos.','Invalid password or too many attempts.'); return redirect('/settings')
            c.execute('UPDATE admin SET password=? WHERE id=1',(PH.hash(new),)); account.revoke(c); audit(c,'password_change')
    req.session.clear(); return redirect('/login')

def policy_form(f):
    out={}
    for k in ('up','down','total'):
        v=decimal.Decimal(str(f.get(k,'0') or '0'))*1048576
        if not v.is_finite() or v<0 or v>10**15 or v!=v.to_integral_value(): raise ValueError('invalid MiB')
        out[k]=int(v)
    period=str(f.get('period','none')); zone=str(f.get('zone',zone_name())); tz=ZoneInfo(zone)
    if period not in ('none','daily','weekly','monthly','custom'): raise ValueError('period')
    custom=0
    if period=='custom':
        custom=int(datetime.strptime(str(f.get('custom','')),'%Y-%m-%dT%H:%M').replace(tzinfo=tz).timestamp())
        if not time.time()<custom<=time.time()+3660*86400: raise ValueError('date')
    return dict(out,period=period,zone=zone,custom=custom)

def profiles():
    with m.db() as c: return [dict(r) for r in c.execute('SELECT * FROM quota_profiles ORDER BY name')]

@app.get('/quotas')
async def quota_page(req:Request,status:str=""):
    require(req)
    with m.db() as c: rows=[dict(r) for r in c.execute('SELECT p.id,p.name,p.enabled,p.expires,q.name AS profile_name FROM peers p LEFT JOIN quota_profiles q ON q.id=p.profile_id ORDER BY p.name')]
    try: data=await asyncio.to_thread(call,'quotas'); policies=data['policies']; events=data['events']; available=True
    except (OSError,ValueError,RuntimeError,KeyError): policies={}; events=[]; available=False
    thresholds=m.quota_thresholds()
    for r in rows:
        r['q']=policies.get(str(r['id']),{}); r['expired']=bool(r['expires'] and r['expires']<=time.time())
        r['quota_view']=quota_display(r['q'],available,thresholds)
    if status in ('normal','warning','critical','exhausted','unlimited','unknown','assigned','near'):
        wanted={'normal','warning','critical','exhausted'} if status=='assigned' else {'warning','critical'} if status=='near' else {status}
        rows=[r for r in rows if r['quota_view']['status'] in wanted]
    return render(req,'quotas.html',thresholds=thresholds,all_peers=rows,rows=rows,status=status,profiles=profiles(),events=events,available=available,human=human,zone=zone_name(),fmt=format_time,message=req.session.pop('message',''))

@app.get('/quotas/{pid}/edit')
async def quota_edit(req:Request,pid:int):
    require(req); p=peer(pid)
    try: q=(await asyncio.to_thread(call,'quotas'))['policies'].get(str(pid),{})
    except (OSError,ValueError,RuntimeError,KeyError): raise HTTPException(503,'Agent unavailable')
    q=dict(q); q.update(q.get('base_limits',{}))
    return render(req,'quota_edit.html',p=p,q=q,profiles=profiles(),zone=zone_name(),custom_date=datetime.fromtimestamp(q['custom'],ZoneInfo(q['zone'])).strftime('%Y-%m-%dT%H:%M') if q.get('custom') else '',message=req.session.pop('message',''))

@app.post('/quotas/{pid}/save')
async def quota_save(req:Request,pid:int):
    require(req); f=await checked(req); peer(pid)
    try:
        if f.get('profile'):
            with m.db() as c: r=c.execute('SELECT policy FROM quota_profiles WHERE id=?',(int(f['profile']),)).fetchone()
            if not r: raise ValueError('profile')
            policy=json.loads(r[0])
        else: policy=policy_form(f)
        async with lock:
            with m.db() as c:
                c.execute('UPDATE peers SET profile_id=? WHERE id=?',(int(f['profile']) if f.get('profile') else None,pid)); audit(c,'quota_policy',pid)
            await asyncio.to_thread(sync)
            if not f.get('profile'): await asyncio.to_thread(call,'quota_set',pid=pid,policy=policy)
        flash(req,'Cuota aplicada.','Quota applied.')
    except (ValueError,decimal.InvalidOperation,ZoneInfoNotFoundError,OSError,RuntimeError,KeyError): flash(req,'No se confirmó el cambio; revisa datos y agente.','Change not confirmed; check values and agent.')
    return redirect('/quotas')

@app.post('/quotas/{pid}/reset')
async def quota_reset(req:Request,pid:int):
    require(req); f=await checked(req); peer(pid)
    if f.get('confirm')!='yes': raise HTTPException(400,'Confirmation required')
    try:
        async with lock:
            await asyncio.to_thread(call,'quota_reset',pid=pid)
            with m.db() as c: audit(c,'quota_reset',pid)
        flash(req,'Consumo del período restablecido.','Period usage reset.')
    except (OSError,ValueError,RuntimeError): flash(req,'No se confirmó el cambio.','Change not confirmed.')
    return redirect('/quotas')

@app.post('/quotas/{pid}/extra')
async def quota_extra(req:Request,pid:int):
    require(req); f=await checked(req); peer(pid)
    if f.get('confirm')!='yes': raise HTTPException(400,'Confirmation required')
    op=f.get('action')
    try:
        async with lock:
            if op=='bonus':
                kind=str(f.get('kind','')); amount=decimal.Decimal(str(f.get('amount','')))*1048576
                if kind not in ('up','down','total') or not amount.is_finite() or not 0<amount<=10**15 or amount!=amount.to_integral_value(): raise ValueError()
                await asyncio.to_thread(call,'quota_bonus',pid=pid,kind=kind,amount=int(amount)); detail=f'{kind}: +{int(amount)} B'
            elif op=='renew':
                await asyncio.to_thread(call,'quota_renew',pid=pid); detail=''
            else: raise ValueError()
            with m.db() as c: audit(c,'quota_bonus' if op=='bonus' else 'quota_renew_early',pid,detail=detail)
        flash(req,'Operación confirmada.','Operation confirmed.')
    except (ValueError,decimal.InvalidOperation,OSError,RuntimeError,KeyError): flash(req,'No se confirmó la operación; comprueba el estado antes de repetir.','Operation not confirmed; check state before retrying.')
    return redirect('/quotas')

@app.post('/profiles/bulk')
async def bulk_profile(req:Request):
    require(req); f=await checked(req)
    if f.get('confirm')!='yes': raise HTTPException(400,'Confirmation required')
    try:
        ids=set(int(x) for x in f.getlist('peer_ids')); profile=int(f.get('profile',''))
        if not 1<=len(ids)<=100: raise ValueError()
    except (ValueError,TypeError): raise HTTPException(400,'Invalid selection')
    async with lock:
        with m.db() as c:
            c.execute('BEGIN IMMEDIATE')
            if not c.execute('SELECT 1 FROM quota_profiles WHERE id=?',(profile,)).fetchone(): raise HTTPException(400,'Unknown profile')
            existing={r[0] for r in c.execute('SELECT id FROM peers')}
            if not ids<=existing: raise HTTPException(400,'Unknown peer')
            for pid in sorted(ids):
                c.execute('UPDATE peers SET profile_id=? WHERE id=?',(profile,pid)); audit(c,'quota_policy',pid,detail=f'profile #{profile} (bulk)')
        try: await asyncio.to_thread(sync); flash(req,'Perfil aplicado a la selección.','Profile applied to selection.')
        except (OSError,ValueError,RuntimeError,KeyError): flash(req,'Asignaciones guardadas; sincronización pendiente.','Assignments saved; synchronization pending.')
    return redirect('/quotas')

@app.post('/profiles/save')
async def profile_save(req:Request):
    require(req); f=await checked(req)
    try:
        name=str(f.get('name','')).strip(); policy=policy_form(f)
        if not 1<=len(name)<=80 or policy['period']=='custom': raise ValueError('profile')
        with m.db() as c:
            c.execute('INSERT INTO quota_profiles(name,policy) VALUES(?,?) ON CONFLICT(name) DO UPDATE SET policy=excluded.policy',(name,json.dumps(policy))); audit(c,'profile_save')
        flash(req,'Perfil guardado.','Profile saved.')
    except (ValueError,decimal.InvalidOperation,ZoneInfoNotFoundError): flash(req,'Datos del perfil no válidos.','Invalid profile data.')
    return redirect('/quotas')

@app.post('/profiles/{pid}/delete')
async def profile_delete(req:Request,pid:int):
    require(req); f=await checked(req)
    if f.get('confirm')!='yes': raise HTTPException(400,'Confirmation required')
    with m.db() as c:
        if c.execute('SELECT 1 FROM peers WHERE profile_id=?',(pid,)).fetchone(): flash(req,'Desvincula los peers antes de eliminar el perfil.','Unlink peers before deleting the profile.'); return redirect('/quotas')
        c.execute('DELETE FROM quota_profiles WHERE id=?',(pid,)); audit(c,'profile_delete')
    return redirect('/quotas')

@app.get('/notifications')
def notices_page(req:Request):
    require(req)
    with m.db() as c:
        rows=c.execute('SELECT * FROM notices ORDER BY id DESC LIMIT 200').fetchall(); prefs=c.execute('SELECT * FROM notice_config ORDER BY kind').fetchall(); cfg=notifications.config(c)
    cfg.pop('password',None)
    return render(req,'notifications.html',rows=rows,prefs=prefs,cfg=cfg,kinds=notifications.KINDS,fmt=format_time,zone=zone_name(),message=req.session.pop('message',''))

@app.post('/notifications/preferences')
async def notice_prefs(req:Request):
    require(req); f=await checked(req)
    with m.db() as c:
        for k in notifications.KINDS: c.execute('UPDATE notice_config SET panel=?,email=? WHERE kind=?',(int(f.get('panel_'+k)=='yes'),int(f.get('email_'+k)=='yes'),k))
        audit(c,'notice_preferences')
    return redirect('/notifications')

@app.post('/notifications/read')
async def notice_read(req:Request):
    require(req); await checked(req)
    with m.db() as c: c.execute('UPDATE notices SET seen=1')
    return redirect('/notifications')

@app.post('/notifications/smtp')
async def smtp_save(req:Request):
    require(req); f=await checked(req)
    try:
        with m.db() as c:
            c.execute('BEGIN IMMEDIATE')
            if not verify_current(c,req,str(f.get('current',''))): flash(req,'Verificación incorrecta.','Verification failed.'); return redirect('/notifications')
            cfg=notifications.validate(f,notifications.config(c)); c.execute('INSERT OR REPLACE INTO smtp_config VALUES(1,?)',(json.dumps(cfg),)); audit(c,'smtp_settings')
        flash(req,'SMTP guardado.','SMTP saved.')
    except (ValueError,TypeError): flash(req,'Configuración o contraseña no válida.','Invalid configuration or password.')
    return redirect('/notifications')

@app.post('/notifications/test')
async def smtp_test(req:Request):
    require(req); f=await checked(req)
    with m.db() as c:
        c.execute('BEGIN IMMEDIATE')
        if not verify_current(c,req,str(f.get('current',''))): flash(req,'Verificación incorrecta.','Verification failed.'); return redirect('/notifications')
        cfg=notifications.config(c)
    try: await asyncio.to_thread(notifications.mail,cfg,'NETWORLD VPN — Test','Prueba SMTP / SMTP test'); flash(req,'Mensaje aceptado por SMTP.','Message accepted by SMTP.')
    except Exception: flash(req,'No se pudo entregar al SMTP; revisa TLS, red y credenciales.','Could not deliver to SMTP; check TLS, network and credentials.')
    return redirect('/notifications')

def backup_files():
    import re
    root=Path('/exports')
    return sorted([p for p in root.glob('networld-vpn-*.tar.gz.gpg') if re.fullmatch(r'networld-vpn-[0-9]{8}T[0-9]{6}Z\.tar\.gz\.gpg',p.name) and p.is_file() and not p.is_symlink()],reverse=True)

@app.get('/backups')
def backups(req:Request):
    require(req); status=None
    try: status=json.loads(Path('/exports/status.json').read_text())
    except (OSError,ValueError): pass
    return render(req,'backups.html',files=[(p.name,human(p.stat().st_size)) for p in backup_files()],status=status)

@app.get('/backups/{name}')
def backup_download(req:Request,name:str):
    require(req)
    path=next((p for p in backup_files() if p.name==name),None)
    if path is None: raise HTTPException(404)
    return FileResponse(path,media_type='application/octet-stream',filename=path.name)

if __name__=='__main__':
    if sys.argv[1:]==['create-admin']: create_admin()
    elif sys.argv[1:]==['create-initial-admin-stdin']: create_initial_admin_stdin()
    elif sys.argv[1:]==['first-pihole-admin']:
        try: pid=first_pihole_admin()
        except (ValueError,OSError,RuntimeError): sys.exit('Admin peer not confirmed; inspect Peers / Peer administrativo no confirmado')
        print(f'Peer administrativo / Admin peer: /peers/{pid}/config')
    elif sys.argv[1:]==['reset-2fa']:
        if input('Type RESET-2FA to revoke all sessions and remove TOTP: ')!='RESET-2FA': sys.exit('Cancelled')
        with m.db() as c:
            c.execute("UPDATE account SET totp='',pending='',pending_until=0,last_step=-1 WHERE id=1"); c.execute('DELETE FROM recovery_codes'); rate_limit.clear_admin(c); c.execute('DELETE FROM attempts'); account.revoke(c); audit(c,'2fa_console_reset')
        print('2FA reset; all sessions revoked')
    elif sys.argv[1:]==['clear-auth-limits']:
        if input('Type CLEAR-AUTH-LIMITS to clear temporary administrator rate limits: ')!='CLEAR-AUTH-LIMITS': sys.exit('Cancelled')
        with m.db() as c:
            rate_limit.clear_admin(c); audit(c,'auth_limits_console_reset')
        print('Administrator rate limits cleared; passwords, 2FA and sessions unchanged')
    else: sys.exit('Usage: python app.py create-admin | reset-2fa | clear-auth-limits')
