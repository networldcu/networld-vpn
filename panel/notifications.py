"""Deduplicated administrative alerts. No traffic content or secrets in messages."""
import json, time, smtplib, ssl, re, os
from email.message import EmailMessage
import model as m
import account

KINDS={'quota_warning':('Cuota próxima a agotarse','Quota near limit'),'quota_blocked':('Cuota agotada','Quota exhausted'),'quota_renewed':('Cuota renovada','Quota renewed'),'expiry_soon':('Peer próximo a vencer','Peer expiring soon'),'expired':('Peer vencido','Peer expired'),'agent_down':('Agente sin respuesta','Agent unavailable'),'certificate':('Certificado próximo a vencer o sin verificar','Certificate expiring or unverified'),'backup_failed':('Copia de seguridad fallida','Backup failed'),'pihole_dns':('Pi-hole: resolución DNS no confirmada','Pi-hole: DNS resolution unconfirmed'),'pihole_certificate':('Pi-hole: certificado próximo a vencer o sin verificar','Pi-hole: certificate expiring or unverified')}

def init():
    with m.db() as c:
        c.executescript('''CREATE TABLE IF NOT EXISTS notices(id INTEGER PRIMARY KEY AUTOINCREMENT, ts INTEGER NOT NULL, kind TEXT NOT NULL, subject TEXT NOT NULL, seen INTEGER DEFAULT 0, delivery TEXT DEFAULT 'none');
        CREATE TABLE IF NOT EXISTS notice_state(key TEXT PRIMARY KEY, active INTEGER NOT NULL);
        CREATE TABLE IF NOT EXISTS notice_config(kind TEXT PRIMARY KEY, panel INTEGER NOT NULL, email INTEGER NOT NULL);
        CREATE TABLE IF NOT EXISTS smtp_config(id INTEGER PRIMARY KEY CHECK(id=1), config TEXT NOT NULL);''')
        c.executemany('INSERT OR IGNORE INTO notice_config VALUES(?,1,0)',[(k,) for k in KINDS])

def config(c):
    row=c.execute('SELECT config FROM smtp_config WHERE id=1').fetchone()
    return json.loads(row[0]) if row else {'host':'','port':587,'mode':'starttls','username':'','password':'','sender':'','recipient':''}

def valid_email(s): return len(s)<=254 and bool(re.fullmatch(r'[^\s@<>]+@[^\s@<>]+\.[^\s@<>]+',s))

def validate(f,old):
    d={k:str(f.get(k,'')).strip() for k in ('host','mode','username','sender','recipient')}; d['port']=int(f.get('port','587'))
    if d['mode'] not in ('starttls','tls') or not 1<=d['port']<=65535 or len(d['username'])>254 or len(d['host'])>253 or not re.fullmatch(r'[A-Za-z0-9.-]*',d['host']): raise ValueError('SMTP config')
    if d['host'] and (not valid_email(d['sender']) or not valid_email(d['recipient'])): raise ValueError('SMTP addresses')
    pwd=str(f.get('smtp_password',''))
    if len(pwd)>1024: raise ValueError('SMTP password')
    d['password']=account.encrypt(pwd) if pwd else ('' if f.get('clear_password')=='yes' else old.get('password',''))
    return d

def mail(cfg,subject,body):
    if not cfg['host']: raise ValueError('SMTP not configured')
    msg=EmailMessage(); msg['From']=cfg['sender']; msg['To']=cfg['recipient']; msg['Subject']=subject; msg.set_content(body)
    ctx=ssl.create_default_context()
    cls=smtplib.SMTP_SSL if cfg['mode']=='tls' else smtplib.SMTP
    kw={'context':ctx} if cfg['mode']=='tls' else {}
    with cls(cfg['host'],cfg['port'],timeout=8,**kw) as client:
        if cfg['mode']=='starttls': client.ehlo(); client.starttls(context=ctx); client.ehlo()
        if cfg['username']: client.login(cfg['username'],account.decrypt(cfg['password']) if cfg['password'] else '')
        client.send_message(msg)

def emit(c,kind,subject):
    pref=c.execute('SELECT panel,email FROM notice_config WHERE kind=?',(kind,)).fetchone()
    if not pref or not any(pref): return
    c.execute('INSERT INTO notices(ts,kind,subject,seen,delivery) VALUES(?,?,?,?,?)',(int(time.time()),kind,str(subject)[:160],int(not pref[0]),'pending' if pref[1] else 'none'))

def observe(agent,cert,backup=None,dns=None,pihole_cert=None):
    now=int(time.time()); current={}
    with m.db() as c:
        c.execute('BEGIN IMMEDIATE')
        current['agent_down:0']=('agent_down','Agente / Agent',agent is None)
        warning,_=m.quota_thresholds(c)
        for p in c.execute('SELECT id,name,expires FROM peers'):
            pid=str(p['id']); name=p['name']; e=p['expires']
            current['expiry_soon:'+pid]=('expiry_soon',name,bool(e and now<e<=now+7*86400)); current['expired:'+pid]=('expired',name,bool(e and e<=now))
            if agent is not None:
                q=agent.get('policies',{}).get(pid,{})
                current['quota_warning:'+pid]=('quota_warning',name,bool((any(q.get(k,0)>0 and used*100>=q[k]*warning for k,used in [('up',q.get('used_up',0)),('down',q.get('used_down',0)),('total',q.get('used_up',0)+q.get('used_down',0))]) if 'used_up' in q and 'used_down' in q else q.get('warning')) and not q.get('blocked'))); current['quota_blocked:'+pid]=('quota_blocked',name,bool(q.get('blocked')))
        manual=bool(cert and cert.get('ok') and (os.getenv('TLS_PROXY')=='manual' or (os.getenv('TLS_PROXY')=='local' and "let's encrypt" in cert.get('issuer','').lower())))
        if cert is not None: current['certificate:0']=('certificate','HTTPS',not cert.get('ok') or (not manual and cert.get('days',0)<=14))
        if manual:
            days=cert.get('days',0); threshold=max(15,int(cert.get('lifetime_days',90)/3))
            for key,limit in ((1,threshold),(2,15),(3,7),(4,3),(5,2),(6,1)):
                # Do not duplicate 15-day notification when one third is already 15.
                current['certificate_manual:'+str(key)]=('certificate',f'HTTPS DNS-01: {limit} d',days<=limit and (key!=2 or threshold!=15))
        elif cert is not None and cert.get('ok'):
            c.execute("DELETE FROM notice_state WHERE key LIKE 'certificate_manual:%'")
        if pihole_cert is not None: current['pihole_certificate:0']=('pihole_certificate','Pi-hole HTTPS',not pihole_cert.get('ok') or pihole_cert.get('days',0)<=30)
        if dns is not None: current['pihole_dns:0']=('pihole_dns','Pi-hole UDP/TCP',not dns)
        if backup is not None: current['backup_failed:0']=('backup_failed','Backup',backup.get('status')=='failed')
        for key,(kind,subject,active) in current.items():
            old=c.execute('SELECT active FROM notice_state WHERE key=?',(key,)).fetchone()
            if active and (not old or not old[0]):
                emit(c,kind,subject)
                if kind not in ('quota_blocked',):
                    pid=None if key.startswith('certificate_manual:') else int(key.split(':')[-1]) or None
                    c.execute('INSERT INTO audit(action,peer_id,peer_name,actor) VALUES(?,?,?,?)',('alert_'+kind,pid,subject if pid else '', 'system'))
            if kind=='agent_down' and old and old[0] and not active:
                c.execute("INSERT INTO audit(action,actor) VALUES('alert_agent_down_clear','system')")
            c.execute('INSERT INTO notice_state VALUES(?,?) ON CONFLICT(key) DO UPDATE SET active=excluded.active',(key,int(active)))
        # Event rows lack unique IDs in legacy protocol. Use full tuple digest and only new events after baseline.
        if agent is not None:
            events=agent.get('events',[])
            seeded=c.execute("SELECT 1 FROM notice_state WHERE key='quota_events_seeded'").fetchone()
            for e in events:
                if len(e)!=5 or e[2] not in ('renew','renew_early'): continue
                key='renew:'+account.digest(json.dumps(e)); seen=c.execute('SELECT 1 FROM notice_state WHERE key=?',(key,)).fetchone()
                if not seen:
                    if seeded: emit(c,'quota_renewed',f'Peer #{e[0]}')
                    c.execute('INSERT INTO notice_state VALUES(?,1)',(key,))
            c.execute("INSERT OR IGNORE INTO notice_state VALUES('quota_events_seeded',1)")

def deliver_one():
    with m.db() as c:
        c.execute('BEGIN IMMEDIATE'); row=c.execute("SELECT * FROM notices WHERE delivery='pending' ORDER BY id LIMIT 1").fetchone()
        if not row: return
        cfg=config(c); pref=c.execute('SELECT email FROM notice_config WHERE kind=?',(row['kind'],)).fetchone()
        # At-most-once automatic attempts; don't silently retry after disabling a channel.
        c.execute("UPDATE notices SET delivery='sending' WHERE id=?",(row['id'],))
    try:
        if not pref or not pref[0]: status='cancelled'
        else:
            mail(cfg,'NETWORLD VPN: '+KINDS[row['kind']][0],KINDS[row['kind']][0]+' / '+KINDS[row['kind']][1]+'\n'+row['subject']); status='sent'
    except Exception: status='failed'
    with m.db() as c: c.execute('UPDATE notices SET delivery=? WHERE id=?',(status,row['id']))
