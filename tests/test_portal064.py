import re,time
from unittest.mock import patch
from fastapi.testclient import TestClient
from test_panel import client, login, token, app, m
from app import portal


def add_peer(c,csrf,name):
    c.post('/peers/save',data={'csrf':csrf,'name':name,'description':'','ip':'','routes':'10.66.66.0/24','dns':'','mtu':'','keepalive':'25'})
    with m.db() as db: return dict(db.execute('SELECT * FROM peers WHERE name=?',(name,)).fetchone())

def issue(c,csrf,p):
    r=c.post(f"/peers/{p['id']}/portal",data={'csrf':csrf,'confirm':'yes','action':'issue'})
    assert r.status_code==200
    return re.search(r'<code class="secret-code">([^<]+)</code>',r.text)[1]

def test_portal_scope_rotation_and_delete(client):
    t=login(client); a=add_peer(client,t,'Only-A'); b=add_peer(client,t,'Only-B'); ka=issue(client,t,a); kb=issue(client,t,b)
    assert ka!=kb and ka not in client.get(f"/peers/{a['id']}/portal").text
    with m.db() as c: assert c.execute('SELECT digest FROM portal_keys WHERE pid=?',(a['id'],)).fetchone()[0]==portal.digest(ka)
    def fake(op,**kw):
        if op=='history':
            assert kw['keys'] is None or kw['keys'] in ([a['public']],[b['public']])
            pub=kw['keys'][0] if kw['keys'] else a['public']
            # Include another key deliberately in totals; panel must filter it as well.
            return {'totals':[[a['public'],111,222],[b['public'],333,444]],'selected':[[pub,0,0]],'days':[],'last_sample':int(time.time())}
        if op=='peer_view':
            assert kw['pid'] in (a['id'],b['id'])
            return {'quota':None,'activity':[int(time.time())-1],'events':[],'sample':int(time.time())}
        return {'public':'test-public','peers':{}}
    with patch.object(app,'call',side_effect=fake):
        c=TestClient(app.app,base_url='https://vpn.example.org'); d=TestClient(app.app,base_url='https://vpn.example.org')
        assert c.post('/portal/login',data={'key':ka}).status_code==403
        r=c.post('/portal/login',data={'csrf':token(c.get('/portal')),'key':ka}); assert 'Only-A' in r.text and 'Only-B' not in r.text and '222 B' in r.text and '444 B' not in r.text
        assert a['public'] not in r.text and a['private'] not in r.text and ka not in r.text
        assert c.get(f"/peers/{b['id']}/config").status_code==401 and c.get('/audit').status_code==401
        assert c.get('/portal?peer_id='+str(b['id'])).text.find('Only-B')==-1
        assert 'Only-B' in d.post('/portal/login',data={'csrf':token(d.get('/portal')),'key':kb}).text
        old=c.cookies.get(portal.COOKIE); assert old and 'nwv_session' not in c.cookies
        # Revocation by rotation invalidates an issued session, old token and only that peer.
        new=issue(client,t,a); assert new!=ka
        assert 'Clave de acceso al portal' in c.get('/portal').text
        assert 'Clave de acceso no válida' in c.post('/portal/login',data={'csrf':token(c.get('/portal')),'key':ka}).text
        assert 'Only-A' in c.post('/portal/login',data={'csrf':token(c.get('/portal')),'key':new}).text
        assert 'Only-B' in d.get('/portal').text
        assert client.get('/settings').status_code==200
        client.post(f"/peers/{a['id']}/portal",data={'csrf':t,'confirm':'yes','action':'revoke'})
        assert 'Clave de acceso al portal' in c.get('/portal').text
        client.post(f"/peers/{b['id']}/action",data={'csrf':t,'confirm':'yes','action':'delete'})
        assert 'Clave de acceso al portal' in d.get('/portal').text

def test_portal_cookie_attributes_logout_and_limit(client):
    t=login(client); a=add_peer(client,t,'Portal-test'); k=issue(client,t,a)
    c=TestClient(app.app,base_url='https://vpn.example.org'); r=c.get('/portal'); assert 'Secure' in r.headers['set-cookie'] and 'HttpOnly' in r.headers['set-cookie']
    r=c.post('/portal/login',data={'csrf':token(r),'key':k},follow_redirects=False)
    cookie=r.headers['set-cookie']; assert 'Secure' in cookie and 'HttpOnly' in cookie and 'SameSite=strict' in cookie and '__Host-nwv_portal=' in cookie
    sid=c.cookies.get(portal.COOKIE); assert sid
    # use the already issued independent CSRF cookie (portal page agent may be unavailable in mock)
    assert c.post('/portal/logout',data={'csrf':c.cookies.get(portal.CSRF)},follow_redirects=False).status_code==303
    with m.db() as db: assert portal.current(db,sid) is None
    now=int(time.time());
    for _ in range(60):
        with m.db() as db: assert portal.login(db,'invalid',now,origin='192.0.2.1')==('invalid',None)
    with m.db() as db: assert portal.login(db,k,now,origin='192.0.2.1')==('limited',None)
    with m.db() as db: assert portal.login(db,k,now,origin='192.0.2.2')[1]==a['id']


def test_live_separates_counters_and_history(client):
    t=login(client); a=add_peer(client,t,'Live-test'); now=int(time.time())
    state={'peers':{a['public']:{'upload':123456,'download':234567,'handshake':now,'allowed':a['ip']+'/32'}},'telemetry':{'ts':now,'totals':[1.234,5.678],'rates':{a['public']:[1.234,5.678]},'series':[[now,1.234,5.678]]}}
    hist={'totals':[[a['public'],1024,2048]],'selected':[],'days':[],'last_sample':now}
    with patch.object(app,'call',side_effect=lambda op,**kw: state if op=='stats' else hist):
        r=client.get('/dashboard/live'); assert '5.678 Mbps' in r.text and '234567' in r.text and '2.0 KiB' in r.text and 'data-sample-fresh="1"' in r.text
        state['peers'][a['public']]['download']+=12
        assert '234579' in client.get('/dashboard/live').text
        state['telemetry']['ts']=now-100; hist['last_sample']=now-100
        r=client.get('/dashboard/live'); assert '5.678 Mbps' not in r.text and 'data-sample-fresh="0"' in r.text and 'data-history-fresh="0"' in r.text

def test_audit_local_and_agent_details(client):
    t=login(client); a=add_peer(client,t,'Audit-peer'); now=int(time.time())
    with m.db() as c: app.audit(c,'quota_reset',a['id'])
    with patch.object(app,'call',return_value={'events':[[a['id'],now,'reset',4096,8192]]}):
        r=client.get('/audit?category=quota&q=Audit-peer'); assert r.status_code==200 and 'Consumo de cuota restablecido' in r.text and '8.0 KiB' in r.text and 'Audit-peer' in r.text
        r=client.get('/audit.csv?category=quota'); assert 'quota_event_reset' in r.text and '4096,8192' in r.text
        assert 'Inicio de sesión administrativo' not in client.get('/audit?category=quota').text
    with m.db() as c: c.execute("INSERT INTO audit(ts,action) VALUES('2000-01-01 00:00:00','legacy')")
    assert client.post('/audit/retention',data={'csrf':t,'confirm':'yes','days':'30'}).status_code==200
    with m.db() as c:
        assert not c.execute("SELECT 1 FROM audit WHERE action='legacy'").fetchone()
        c.execute("DELETE FROM settings WHERE key='audit_retention'")
