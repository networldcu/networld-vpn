import os,sys,tempfile, pathlib,re
from unittest.mock import patch
import pytest
from fastapi.testclient import TestClient
root=pathlib.Path(__file__).resolve().parents[1]
TMP=tempfile.TemporaryDirectory()
os.environ['NWV_DATA']=TMP.name
os.environ['PANEL_DOMAIN']='vpn.example.org'
sys.path.insert(0,str(root/'panel'))
import app,model as m

@pytest.fixture
def client():
    with m.db() as c:
        for t in ('delivery_links','peer_history','peers','admin','attempts','audit','admin_sessions','login_challenges','recovery_codes','account','notices','notice_state','smtp_config','portal_keys','portal_sessions','portal_attempts','auth_rate_buckets'): c.execute(f'DELETE FROM {t}')
        c.execute('INSERT INTO account(id) VALUES(1)'); c.execute('UPDATE notice_config SET panel=1,email=0'); c.execute('INSERT INTO admin VALUES(1,?)',(app.PH.hash('test-only-password-123'),))
    with patch.object(app,'call',side_effect=lambda op,**data: {'public':'test-public','peers':{}} if op=='stats' else {'applied':len(data['peers'])}):
        with TestClient(app.app,base_url='https://vpn.example.org') as c: yield c

def token(r): return re.search(r'name="csrf" value="([^"]+)"',r.text)[1]
def login(c):
    r=c.post('/login',data={'csrf':token(c.get('/login')),'identity':'admin','password':'test-only-password-123'}); assert r.status_code==200; assert 'Panel de control' in r.text; return token(r)

def test_auth_and_csrf(client):
    assert '/login' in str(client.get('/').url)
    assert client.get('/peers/1/download').status_code==401
    assert client.post('/login',data={'identity':'admin','password':'test-only-password-123'}).status_code==403
    t=login(client)
    assert client.post('/peers/save',data={'csrf':'wrong'}).status_code==403
    assert client.post('/logout',data={'csrf':t}).status_code==200
    assert '/login' in str(client.get('/').url)

def test_lifecycle(client):
    t=login(client)
    fields={'csrf':t,'name':'Laptop','description':'Test','ip':'','routes':'0.0.0.0/0','dns':'1.1.1.1','mtu':'','keepalive':'25'}
    assert 'Laptop' in client.post('/peers/save',data=fields).text
    with m.db() as c: p=c.execute('SELECT * FROM peers').fetchone()
    pid=p['id']; assert p['ip']=='10.66.66.2'; cfg=client.get(f'/peers/{pid}/download')
    assert cfg.status_code==200 and 'PrivateKey =' in cfg.text and p['private'] not in cfg.text
    assert client.get(f'/peers/{pid}/qr').content.startswith(b'\x89PNG')
    assert client.post('/peers/save',data={**fields,'ip':p['ip']}).status_code==200
    with m.db() as c: assert c.execute('SELECT count(*) FROM peers').fetchone()[0]==1
    for op,enabled in [('disable',0),('enable',1)]:
        client.post(f'/peers/{pid}/action',data={'csrf':t,'action':op})
        with m.db() as c: assert c.execute('SELECT enabled FROM peers').fetchone()[0]==enabled
    assert client.post(f'/peers/{pid}/action',data={'csrf':t,'action':'delete'}).status_code==400
    client.post(f'/peers/{pid}/action',data={'csrf':t,'action':'rotate','confirm':'yes'})
    assert client.get(f'/peers/{pid}/download').text!=cfg.text
    client.post(f'/peers/{pid}/action',data={'csrf':t,'action':'delete','confirm':'yes'})
    assert client.get(f'/peers/{pid}/download').status_code==404

def test_bad_routes_and_keys():
    with pytest.raises(ValueError): m.ipv4_list('0.0.0.0/0\nPostUp = evil',True)
    with pytest.raises(ValueError): m.ipv4_list('::/0',True)
    enc,pub=m.keys(); import base64
    assert len(base64.b64decode(pub))==32 and len(base64.b64decode(m.cipher().decrypt(enc.encode())))==32

def test_language(client):
    t=token(client.get('/login')); assert 'Sign in as administrator' in client.post('/language',data={'csrf':t,'lang':'en'}).text

def test_new_pages_and_history(client):
    t=login(client)
    assert client.get('/peers').status_code==200
    assert client.get('/statistics').status_code==200
    assert client.get('/statistics?period=custom&start=2026-01-01&end=2028-01-01').status_code==400
    with patch.object(app.monitor,'certificate',return_value={'ok':False,'target':'caddy'}):
        assert client.get('/server').status_code==200
    assert 'data-theme="light"' in client.post('/theme',data={'csrf':t,'theme':'light'}).text

def test_history_survives_rotation_deletion(client):
    t=login(client)
    fields={'csrf':t,'name':'Archive','description':'','ip':'','routes':'10.66.66.0/24','dns':'','mtu':'','keepalive':'25'}
    client.post('/peers/save',data=fields)
    with m.db() as c: p=c.execute('SELECT * FROM peers').fetchone()
    pid=p['id']; pub=p['public']
    client.post(f'/peers/{pid}/action',data={'csrf':t,'action':'rotate','confirm':'yes'})
    with m.db() as c: new=c.execute('SELECT public FROM peers WHERE id=?',(pid,)).fetchone()[0]
    client.post(f'/peers/{pid}/action',data={'csrf':t,'action':'delete','confirm':'yes'})
    fake={'totals':[[pub,100,200],[new,300,400]],'selected':[[pub,100,200],[new,300,400]],'days':[],'last_sample':None}
    with patch.object(app,'call',return_value=fake):
        import asyncio
        h=asyncio.run(app.history_data(7))
        assert h['by_id'][pid]==(400,600) and h['rows'][0]['deleted'] and h['rows'][0]['name']=='Archive'

def test_password_change_and_revocation(client):
    t=login(client); old=client.cookies.get('nwv_session'); assert client.get('/settings').status_code==200
    assert client.post('/settings/password',data={'csrf':t,'current':'wrong','new':'another-test-password','confirm':'another-test-password'}).status_code==200
    r=client.post('/settings/password',data={'csrf':t,'current':'test-only-password-123','new':'another-test-password','confirm':'another-test-password'}); assert '/login' in str(r.url)
    client.cookies.clear(); client.cookies.set('nwv_session',old); assert client.get('/settings').status_code==401
    client.cookies.clear(); assert 'Panel de control' in client.post('/login',data={'csrf':token(client.get('/login')),'identity':'admin','password':'another-test-password'}).text

def test_quota_pages_and_timezone(client):
    t=login(client); assert client.get('/quotas').status_code==200
    client.post('/peers/save',data={'csrf':t,'name':'Quota test','description':'','ip':'','routes':'10.66.66.0/24','dns':'','mtu':'','keepalive':'25'})
    with m.db() as c: pid=c.execute('SELECT id FROM peers').fetchone()[0]
    assert client.post('/settings/zone',data={'csrf':t,'zone':'America/Havana'}).status_code==200
    with patch.object(app,'call',return_value={'policies':{},'events':[]}):
        assert client.get(f'/quotas/{pid}/edit').status_code==200
        r=client.post(f'/quotas/{pid}/save',data={'csrf':t,'up':'1','down':'2','total':'3','period':'daily','zone':'America/Havana'}); assert r.status_code==200
        assert client.post('/profiles/save',data={'csrf':t,'name':'Test','up':'1','down':'2','total':'3','period':'daily','zone':'UTC'}).status_code==200
    with m.db() as c: c.execute('DELETE FROM settings'); c.execute('DELETE FROM quota_profiles')

def test_csv_and_filter(client):
    login(client); data={'totals':[],'selected':[],'days':[],'last_sample':None}
    with patch.object(app,'call',return_value=data):
        r=client.get('/statistics.csv?peer_id='); assert r.status_code==200 and 'total_bytes' in r.text
        r=client.get('/statistics?peer_id='); assert r.status_code==200 and 'statistics-live.js' in r.text
