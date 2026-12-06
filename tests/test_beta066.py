from pathlib import Path
import importlib.util, json, sqlite3, tarfile, time
from unittest.mock import patch
import pytest
from quota import Quotas
from ledger import Ledger
from test_quota import p, sample
from test_panel import client,login,app,m,token
from test_portal064 import add_peer,issue
from fastapi.testclient import TestClient
ROOT=Path(__file__).resolve().parents[1]

def load(file):
    spec=importlib.util.spec_from_file_location(file.stem,file)
    mod=importlib.util.module_from_spec(spec); spec.loader.exec_module(mod); return mod

def test_cumulative_manifest():
    mod=load(ROOT/'scripts/upgrade-path.py'); path=ROOT/'upgrade-compatibility.json'; data=json.loads(path.read_text())
    assert data['target']==app.VERSION
    for v in ['0.4.0-beta.1','0.5.0-beta.1']+[f'0.6.0-beta.{i}' for i in range(1,7)]:
        mod.validate(path,v,app.VERSION)
    for v in ['0.3.0-beta.1',app.VERSION,'0.6.0-beta.8','garbage']:
        with pytest.raises(ValueError): mod.validate(path,v,app.VERSION)
    notes='NWV_UPGRADE_COMPATIBILITY: '+json.dumps(data)
    assert app.releases.compatibility(notes,app.VERSION,'0.6.0-beta.1') is True
    assert app.releases.compatibility(notes,app.VERSION,'0.3.0-beta.1') is False
    assert app.releases.compatibility('',app.VERSION,'0.6.0-beta.1') is None

def test_bonus_and_early_renewal(tmp_path):
    l=Ledger(tmp_path/'traffic.db'); q=Quotas(l); ids={1:['a']}; policy=p(total=100,period='daily')
    q.set(1,policy,ids,1000); sample(l,'a',20,80,1001); assert q.evaluate(ids,1001)[1]['blocked']
    q.bonus(1,'total',50,ids,1002); q.ensure(1,policy,ids); v=q.evaluate(ids,1002)[1]
    assert v['total']==150 and v['base_limits']['total']==100 and v['used_down']==80 and not v['blocked']
    q=Quotas(Ledger(tmp_path/'traffic.db')); assert q.evaluate(ids,1003)[1]['bonuses']=={'total':50}
    with pytest.raises(ValueError): q.bonus(1,'up',1,ids,1003)
    q.set(1,p(total=110,period='daily'),ids,1003); assert q.evaluate(ids,1003)[1]['total']==160
    q.renew(1,ids,1004); v=q.evaluate(ids,1004)[1]; assert v['total']==110 and not v['bonuses'] and v['used_up']==v['used_down']==0 and v['next']==86400
    q.bonus(1,'total',20,ids,1005); assert q.evaluate(ids,86400)[1]['total']==110
    assert 'bonus_total' in [r[2] for r in q.events(1)] and 'renew_early' in [r[2] for r in q.events(1)]

def test_backup_validator(tmp_path):
    mod=load(ROOT/'scripts/validate-backup.py')
    d=tmp_path/'data'; d.mkdir()
    for f,table,keys in [('vpn.sqlite3','peers',['peer.key','session.key']),('traffic.sqlite3','hourly',['server.key','peers.json'])]:
        with sqlite3.connect(d/f) as c: c.execute(f'CREATE TABLE {table}(id INTEGER)')
        for k in keys: (d/k).write_text('test')
        with tarfile.open(tmp_path/(f+'.tar.gz'),'w:gz') as t:
            for name in [f]+keys: t.add(d/name,arcname='./'+name)
    mod.main(tmp_path/'vpn.sqlite3.tar.gz',tmp_path/'traffic.sqlite3.tar.gz')
    with tarfile.open(tmp_path/'unsafe.tar.gz','w:gz') as t: t.add(d/'peer.key',arcname='../bad')
    with pytest.raises(ValueError): mod.validate(tmp_path/'unsafe.tar.gz','vpn.sqlite3',('vpn.sqlite3',))
    (d/'vpn.sqlite3').write_text('corrupt')
    with tarfile.open(tmp_path/'corrupt.tar.gz','w:gz') as t:
        for f in ('vpn.sqlite3','peer.key','session.key'): t.add(d/f,arcname=f)
    with pytest.raises(sqlite3.Error): mod.validate(tmp_path/'corrupt.tar.gz','vpn.sqlite3',('vpn.sqlite3','peer.key','session.key'))

def test_service_settings_and_portal(client):
    t=login(client); a=add_peer(client,t,'Portal-066'); key=issue(client,t,a)
    try:
        assert client.post('/settings/service',data={'csrf':t,'warning':'60','critical':'85','name':'Example VPN','message':'Mensaje de prueba','support':'javascript:alert(1)'}).status_code==400
        assert client.post('/settings/service',data={'csrf':t,'warning':'60','critical':'85','name':'Example VPN','message':'Mensaje de prueba','support':'https://support.example.org'}).status_code==200
        assert m.quota_thresholds()==(60,85)
        assert app.quota_display({'used_up':0,'used_down':70,'down':100},True)['status']=='warning'
        hist={'totals':[],'selected':[],'days':[],'last_sample':int(time.time())}
        view={'quota':None,'activity':[],'events':[],'sample':int(time.time())}
        with patch.object(app,'call',side_effect=lambda op,**kw: view if op=='peer_view' else hist):
            c=TestClient(app.app,base_url='https://vpn.example.org'); r=c.post('/portal/login',data={'csrf':token(c.get('/portal')),'key':key})
            assert 'Example VPN' in r.text and 'Mensaje de prueba' in r.text and 'https://support.example.org' in r.text and 'portal-live.js' in r.text
            assert c.post('/settings/service',data={'csrf':t}).status_code==401
    finally:
        with m.db() as db: db.execute("DELETE FROM settings WHERE key IN ('quota_warning','quota_critical','portal_name','portal_message','portal_support')")

def test_admin_quota_operations(client):
    t=login(client); a=add_peer(client,t,'A066'); b=add_peer(client,t,'B066')
    with patch.object(app,'call',return_value={'policies':{},'events':[]}) as call:
        assert client.post(f"/quotas/{a['id']}/extra",data={'csrf':t,'action':'bonus','kind':'total','amount':'10'}).status_code==400
        client.post(f"/quotas/{a['id']}/extra",data={'csrf':t,'action':'bonus','kind':'total','amount':'10','confirm':'yes'})
        assert any(c.args==('quota_bonus',) and c.kwargs['amount']==10485760 for c in call.call_args_list)
        client.post(f"/quotas/{a['id']}/extra",data={'csrf':t,'action':'renew','confirm':'yes'})
        assert any(c.args==('quota_renew',) for c in call.call_args_list)
        client.post('/profiles/save',data={'csrf':t,'name':'066-test','up':'0','down':'0','total':'100','period':'daily','zone':'UTC'})
        with m.db() as db: profile=db.execute("SELECT id FROM quota_profiles WHERE name='066-test'").fetchone()[0]
        r=client.post('/profiles/bulk',data={'csrf':t,'profile':str(profile),'peer_ids':[str(a['id']),str(b['id'])],'confirm':'yes'})
        assert r.status_code==200
        with m.db() as db: assert db.execute('SELECT count(*) FROM peers WHERE profile_id=?',(profile,)).fetchone()[0]==2
