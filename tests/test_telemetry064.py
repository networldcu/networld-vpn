import pathlib,sys
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]/"agent"))
from ledger import Ledger
from telemetry import Telemetry
from quota import Quotas


def test_rates_and_reset():
    t=Telemetry(); p=lambda u,d:{'a':{'upload':u,'download':d}}
    assert t.sample(p(0,0),100,10)['totals'] is None
    assert t.sample(p(625000,1250000),105,15)['totals']==[1.0,2.0]
    assert t.sample(p(0,0),110,20)['totals'] is None
    assert t.sample(p(0,0),115,25)['totals']==[0,0]
    assert t.sample(p(10,20),160,70)['totals'] is None
    for i in range(20): t.sample(p(10+i,20+i),165+5*i,75+5*i)
    assert len(t.snapshot['series'])==12

def test_activity_retention_and_isolation(tmp_path):
    l=Ledger(tmp_path/'ledger'); now=100*86400
    l.record({'a':{'upload':100,'download':200,'handshake':now-1},'b':{'upload':300,'download':400,'handshake':now-2}},now)
    l.record({'a':{'upload':100,'download':200,'handshake':now-1}},now+5)
    assert l.activity(['a'])==[now-1] and l.activity(['b'])==[now-2]
    assert l.summary(now-now%3600,now+3600,'UTC',['a'])['totals']==[['a',100,200]]
    l=Ledger(tmp_path/'ledger'); assert l.activity(['a'])==[now-1]
    l.record({},now+91*86400); assert l.activity(['a','b'])==[]

def test_quota_event_isolation(tmp_path):
    l=Ledger(tmp_path/'ledger'); q=Quotas(l); ids={1:['a'],2:['b']}; p={'up':1,'down':0,'total':0,'period':'none','zone':'UTC','custom':0}
    q.set(1,p,ids); q.set(2,p,ids); q.reset(2,ids)
    assert [r[0] for r in q.events(pid=1)]==[1]
    assert len(q.events(pid=2))==2

def test_official_namespace_and_portal_acl():
    root=pathlib.Path(__file__).resolve().parents[1]; forbidden='net'+'world/'
    for p in root.rglob('*'):
        if p.is_file() and not any(x.startswith('.') and x!='.github' for x in p.relative_to(root).parts) and '__pycache__' not in p.parts:
            assert forbidden not in p.read_text(errors='ignore'),str(p)
    for p in ['Caddyfile','Caddyfile.local','Caddyfile.custom']:
        s=(root/p).read_text(); assert 'path /portal /portal/login /portal/logout /portal/language /static/mark.svg /static/style.css' in s and 'PANEL_PORTAL_ALLOWED_CIDRS:127.0.0.1/32 ::1/128' in s and 'handle @allowed' in s
