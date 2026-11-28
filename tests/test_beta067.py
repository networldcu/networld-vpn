from pathlib import Path
import sqlite3,json,importlib.util,time,asyncio
from unittest.mock import patch
from ledger import Ledger
from quota import Quotas
from test_panel import client, login, app, m, token
from test_portal064 import add_peer, issue
from fastapi.testclient import TestClient
ROOT=Path(__file__).resolve().parents[1]

def test_legacy_totals_and_accounting(tmp_path):
    path=tmp_path/'traffic.db'
    with sqlite3.connect(path) as c:
        c.execute('CREATE TABLE hourly(public TEXT NOT NULL,hour INTEGER NOT NULL,up INTEGER NOT NULL,down INTEGER NOT NULL,PRIMARY KEY(public,hour))')
        c.executemany('INSERT INTO hourly VALUES(?,?,?,?)',[('a',0,100,200),('a',3600,10,20),('b',0,4,8)])
    l=Ledger(path); q=Quotas(l)
    with l.connect() as c: assert q.totals(c,{1:['a'],2:['b']})=={1:(110,220),2:(4,8)}
    l.record({'a':{'upload':5,'download':10}},3601)
    l.record({'a':{'upload':9,'download':20}},3602)
    l.reset_epoch(); l.record({'a':{'upload':2,'download':3}},7200)
    with l.connect() as c:
        assert c.execute('SELECT * FROM lifetime_totals ORDER BY public').fetchall()==c.execute('SELECT public,SUM(up),SUM(down) FROM hourly GROUP BY public ORDER BY public').fetchall()
    l=Ledger(path)
    assert l.summary(0,10800)['totals']==[['a',121,243],['b',4,8]]

def test_scoped_history_and_empty_filter(tmp_path):
    l=Ledger(tmp_path/'db'); l.record({'a':{'upload':5,'download':10},'b':{'upload':7,'download':9}},3601)
    v=l.summary(0,7200,'UTC',['a']); assert v['totals']==v['selected']==[['a',5,10]] and v['days']==[['1970-01-01',5,10]]
    v=l.summary(0,7200,'UTC',[]); assert v['totals']==v['selected']==v['days']==[]

def test_maintenance_access_and_safe_export(client,tmp_path):
    from monitor import maintenance,upgrade_history
    (tmp_path/'upgrade-history.json').write_text(json.dumps([{'stamp':'20261127T000000Z','source':'0.6.0-beta.6','target':'0.6.0-beta.7','secret':'never-export'}, {'stamp':'bad','source':'x','target':'y'}]))
    (tmp_path/'maintenance.json').write_text(json.dumps({'utc':'2026-11-27T00:00:00Z','panel':{'integrity':True,'bytes':123,'private':'never-export'},'agent':{'permissions':True,'totals_match':True}}))
    report=maintenance(m.DATA,tmp_path); assert len(report['history'])==1 and 'never-export' not in json.dumps(report)
    assert client.get('/maintenance').status_code==401 and client.get('/maintenance.json').status_code==401
    login(client)
    with patch.object(app.monitor,'maintenance',return_value=report):
        assert 'Centro de mantenimiento' in client.get('/maintenance').text
        assert client.get('/maintenance.json').json()==report
    with patch.object(app.monitor,'upgrade_history',return_value=report['history']): assert '20261127T000000Z' in client.get('/updates').text

def test_pagination_preserves_filters(client):
    rows,pager=app.paginate(list(range(103)),2,{'category':'A & B'})
    assert rows==list(range(50,100)) and pager['total']==103 and 'category=A+%26+B' in pager['next']
    assert app.paginate([],100,{})[1]['page']==1
    login(client)
    with m.db() as c:
        for i in range(55): app.audit(c,'login',detail=f'event {i:03}')
    first=client.get('/audit?page=1'); second=client.get('/audit?page=2')
    assert 'Página 1 / 2' in first.text and 'Página 2 / 2' in second.text
    assert 'event 054' in first.text and 'event 054' not in second.text and 'event 000' in second.text
    assert 'event 054' in client.get('/audit.csv').text and 'event 000' in client.get('/audit.csv').text

def test_body_limit(client):
    assert client.post('/login',data={'password':'x'*70000}).status_code==413
    # Simulate chunked ASGI messages without Content-Length.
    async def run():
        msgs=iter([{'type':'http.request','body':b'x'*40000,'more_body':True},{'type':'http.request','body':b'x'*40000,'more_body':False}]); sent=[]
        async def recv(): return next(msgs)
        async def send(msg): sent.append(msg)
        async def downstream(*args): raise AssertionError('oversized body reached app')
        await app.BoundedFormBody(downstream)({'type':'http','method':'POST','headers':[]},recv,send)
        assert sent[0]['status']==413
    asyncio.run(run()); login(client)

def test_integrity_probe(tmp_path):
    spec=importlib.util.spec_from_file_location('probe',ROOT/'scripts/maintenance-probe.py'); mod=importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
    l=Ledger(tmp_path/'traffic.sqlite3'); l.record({'a':{'upload':1,'download':2}},1)
    p=tmp_path/'server.key'; p.write_text('dummy'); p.chmod(0o600)
    assert mod.check(tmp_path,'agent')['totals_match'] is True
    with l.connect() as c: c.execute('UPDATE lifetime_totals SET up=0')
    assert mod.check(tmp_path,'agent')['totals_match'] is False
    p.chmod(0o644); assert mod.check(tmp_path,'agent')['permissions'] is False
