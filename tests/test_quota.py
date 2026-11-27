from quota import Quotas,next_boundary
from ledger import Ledger
from datetime import datetime,timezone

def p(up=0,down=0,total=0,period='none',zone='UTC',custom=0):
    return dict(up=up,down=down,total=total,period=period,zone=zone,custom=custom)
def sample(l,k,u,d,ts): l.record({k:{'upload':u,'download':d}},ts)

def test_limits_and_restart(tmp_path):
    path=tmp_path/'traffic.db'; l=Ledger(path); q=Quotas(l); ids={1:['old']}
    sample(l,'old',100,200,1000); q.set(1,p(total=50),ids,1000)
    sample(l,'old',120,229,1001); assert not q.evaluate(ids,1001)[1]['blocked']
    sample(l,'old',120,230,1002); assert q.evaluate(ids,1002)[1]['blocked']
    l=Ledger(path); q=Quotas(l); l.reset_epoch(); assert q.evaluate(ids,1003)[1]['blocked']
    q.set(1,p(total=100),ids,1004); assert not q.evaluate(ids,1004)[1]['blocked']
    sample(l,'new',30,20,1005); ids[1].append('new'); assert q.evaluate(ids,1005)[1]['blocked']
    q.reset(1,ids,1006); assert not q.evaluate(ids,1006)[1]['blocked']
    assert sum(r[1]+r[2] for r in l.summary(0,7200)['totals'])==400

def test_renewal_and_custom(tmp_path):
    l=Ledger(tmp_path/'traffic.db'); q=Quotas(l); ids={1:['a']}
    q.set(1,p(up=10,period='daily'),ids,86390); sample(l,'a',10,0,86391)
    assert q.evaluate(ids,86391)[1]['blocked']; assert not q.evaluate(ids,86400)[1]['blocked']
    assert q.evaluate(ids,86400)[1]['next']==172800
    q.set(1,p(down=10,period='custom',custom=86500),ids,86401); sample(l,'a',10,12,86402)
    assert q.evaluate(ids,86402)[1]['blocked']; v=q.evaluate(ids,86500)[1]; assert not v['blocked'] and v['period']=='none' and v['next']==0
    assert next_boundary('monthly','America/Havana',int(datetime(2026,11,27,tzinfo=timezone.utc).timestamp()))==int(datetime(2026,12,1,5,tzinfo=timezone.utc).timestamp())

def test_history_filter_zone(tmp_path):
    l=Ledger(tmp_path/'traffic.db'); l.record({'a':{'upload':10,'download':20},'b':{'upload':1,'download':2}},86401)
    h=l.summary(0,172800,'America/Havana',['a']); assert h['selected']==[['a',10,20]] and h['days']==[['1970-01-01',10,20]]
