import sys,pathlib
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]/'agent'))
from ledger import Ledger

def peer(u,d): return {'upload':u,'download':d}
def test_reset_and_remove(tmp_path):
    p=tmp_path/'ledger.sqlite3'; l=Ledger(p)
    l.record({'a':peer(100,200)},3601); l.record({'a':peer(120,250)},3602)
    assert l.summary(0,7200)['totals']==[['a',120,250]]
    l.record({},3603); l.record({'a':peer(5,10)},3604)
    l=Ledger(p); l.reset_epoch(); l.record({'a':peer(1000,2000)},7201)
    assert l.summary(0,10800)['totals']==[['a',1125,2260]]
    assert l.summary(7200,10800)['selected']==[['a',1000,2000]]

def test_seed_is_idempotent(tmp_path):
    l=Ledger(tmp_path/'traffic.db'); l.record({'a':peer(100,200)},3600,seed=True)
    l.reset_epoch(); l.record({'a':peer(100,200)},3600,seed=True)
    l.record({'a':peer(3,5)},7200)
    assert l.summary(0,10800)['totals']==[['a',103,205]]

def test_counter_decrease(tmp_path):
    l=Ledger(tmp_path/'traffic.db'); l.record({'a':peer(10,20)},3600); l.record({'a':peer(2,3)},3601)
    assert l.summary(0,7200)['totals']==[['a',12,23]]

def test_daily_aggregation(tmp_path):
    l=Ledger(tmp_path/'traffic.db'); l.record({'a':peer(100,200)},86399); l.record({'a':peer(200,400),'b':peer(5,7)},86401)
    assert l.summary(0,172800)['days']==[[0,100,200],[86400,105,207]]
