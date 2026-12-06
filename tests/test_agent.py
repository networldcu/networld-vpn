import sys
import importlib.util,pathlib,base64
from unittest.mock import patch
import pytest
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]/"agent"))
spec=importlib.util.spec_from_file_location('nwv_agent',pathlib.Path(__file__).resolve().parents[1]/'agent'/'agent.py')
a=importlib.util.module_from_spec(spec); spec.loader.exec_module(a)
KEY=base64.b64encode(b'x'*32).decode()
def test_validation():
    p={'public':KEY,'ip':'10.66.66.2'}
    assert a.validate([p])==[p]
    for invalid in [[p,p],[{**p,'ip':'10.66.66.1'}],[{**p,'ip':'8.8.8.8'}],[{**p,'public':'x\nPostUp = evil'}],[{**p,'command':'arbitrary'}]]:
        with pytest.raises(ValueError): a.validate(invalid)
def test_stats_direction_and_privacy():
    dump=f'server-private\tserver-public\t51820\toff\n{KEY}\tpeer-secret\tendpoint\t10.66.66.2/32\t123\t100\t200\t0'
    with patch.object(a,'run',side_effect=[dump,'server-public']):
        s=a.stats()
    assert s['peers'][KEY]['upload']==100 and s['peers'][KEY]['download']==200
    assert 'server-private' not in str(s) and 'peer-secret' not in str(s) and 'endpoint' not in str(s)

def test_effective_quota_and_manual_suspension(tmp_path):
    from ledger import Ledger
    from quota import Quotas
    from types import SimpleNamespace
    l=Ledger(tmp_path/'db'); q=Quotas(l); ids={1:[KEY]}; policy=dict(up=1,down=0,total=0,period='none',zone='UTC',custom=0)
    q.set(1,policy,ids); current={KEY:{'allowed':'10.66.66.2/32','upload':1,'download':0}}; applied=[]
    def fake_apply(peers):
        applied.append(peers); current.clear()
        for p in peers: current[p['public']]={'allowed':p['ip']+'/32','upload':0,'download':0}
    state={'peers':[{'public':KEY,'ip':'10.66.66.2'}],'identities':{'1':[KEY]}}
    with patch.object(a,'ledger',l,create=True),patch.object(a,'quotas',q,create=True),patch.object(a,'desired',state,create=True),patch.object(a,'stats',side_effect=lambda:{'peers':current}),patch.object(a,'apply',side_effect=fake_apply):
        assert a.enforce()[1]['blocked']; assert applied[-1]==[]
        q.reset(1,ids); state['peers']=[]; a.enforce(); assert current=={}
        state['peers']=[{'public':KEY,'ip':'10.66.66.2'}]; a.enforce(); assert KEY in current

def test_expiry_and_linked_policy_persist(tmp_path):
    from ledger import Ledger
    from quota import Quotas
    import time
    l=Ledger(tmp_path/'db'); q=Quotas(l); ids={1:[KEY]}; now=int(time.time())
    p=dict(up=100,down=0,total=0,period='none',zone='UTC',custom=0)
    state={'peers':[{'public':KEY,'ip':'10.66.66.2'}],'identities':{'1':[KEY]},'expiry':{'1':now-1},'linked':{'1':p}}
    assert a.desired_state(state)==state
    current={KEY:{'allowed':'10.66.66.2/32','upload':1,'download':0}}
    def fake_apply(peers):
        current.clear()
        for p in peers: current[p['public']]={'allowed':p['ip']+'/32','upload':0,'download':0}
    with patch.object(a,'ledger',l,create=True),patch.object(a,'quotas',q,create=True),patch.object(a,'desired',state,create=True),patch.object(a,'stats',side_effect=lambda:{'peers':current}),patch.object(a,'apply',side_effect=fake_apply):
        a.apply_linked(state); a.apply_linked(state); assert len(q.events())==1
        a.enforce(); assert not current
        state['expiry']['1']=now+600; a.enforce(); assert KEY in current
        state['linked']['1']={**p,'up':200}; a.apply_linked(state); assert q.evaluate(ids)[1]['up']==200
