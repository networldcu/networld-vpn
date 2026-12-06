import base64, time, re
from unittest.mock import patch
from test_panel import client, login, token, app, m
from app import account, notifications

PASSWORD='test-only-password-123'

def test_rfc_totp_vector_and_replay():
    secret=base64.b32encode(b'12345678901234567890').decode()
    assert account.totp(secret,1)=='287082'
    assert account.match(secret,'287082',now=59)==1
    assert account.match(secret,'287082',last=1,now=59) is None

def test_account_identity_and_server_side_logout(client):
    assert 'Credenciales incorrectas' in client.post('/login',data={'csrf':token(client.get('/login')),'password':PASSWORD}).text
    t=login(client); old=client.cookies.get('nwv_session')
    assert '/login' in str(client.post('/settings/profile',data={'csrf':t,'current':PASSWORD,'username':'operator','email':'operator@example.org','fullname':'Lab admin'}).url)
    client.cookies.clear(); client.cookies.set('nwv_session',old); assert client.get('/settings').status_code==401
    client.cookies.clear(); r=client.post('/login',data={'csrf':token(client.get('/login')),'identity':'OPERATOR@example.org','password':PASSWORD}); assert 'Panel de control' in r.text
    old=client.cookies.get('nwv_session'); client.post('/logout',data={'csrf':token(r)})
    client.cookies.set('nwv_session',old); assert client.get('/settings').status_code==401

def test_totp_setup_login_recovery_and_disable(client):
    t=login(client)
    r=client.post('/settings/2fa/start',data={'csrf':t,'current':PASSWORD}); assert '/settings/2fa' in str(r.url)
    assert client.get('/settings/2fa/qr').content.startswith(b'\x89PNG')
    with m.db() as c: a=account.get(c); secret=account.decrypt(a['pending']); assert secret not in a['pending']
    now=int(time.time())+2
    # Keep the challenge and authenticator clocks deterministic.
    with patch.object(account.time,'time',return_value=now):
        r=client.post('/settings/2fa/enable',data={'csrf':token(r),'current':PASSWORD,'code':'notvalid'}); assert '/settings/2fa' in str(r.url)
        r=client.post('/settings/2fa/enable',data={'csrf':token(r),'current':PASSWORD,'code':account.totp(secret,now//30)})
        assert 'Códigos de recuperación' in r.text
        codes=re.findall(r'<code>([0-9a-f]{32})</code>',r.text); assert len(codes)==10
        with m.db() as c: assert c.execute('SELECT count(*) FROM recovery_codes').fetchone()[0]==10 and codes[0] not in str(c.execute('SELECT digest FROM recovery_codes').fetchall())
        assert client.get('/settings').status_code==401
        r=client.post('/login',data={'csrf':token(client.get('/login')),'identity':'admin','password':PASSWORD}); assert '/login/2fa' in str(r.url)
        assert client.get('/settings').status_code==401
        r=client.post('/login/2fa',data={'csrf':token(r),'code':account.totp(secret,now//30)}); assert 'Código incorrecto' in r.text
        r=client.post('/login/2fa',data={'csrf':token(r),'code':codes[0]}); assert 'Panel de control' in r.text
        client.post('/logout',data={'csrf':token(r)})
        r=client.post('/login',data={'csrf':token(client.get('/login')),'identity':'admin','password':PASSWORD})
        assert 'Código incorrecto' in client.post('/login/2fa',data={'csrf':token(r),'code':codes[0]}).text
    with patch.object(account.time,'time',return_value=now+30):
        r=client.post('/login/2fa',data={'csrf':token(client.get('/login/2fa')),'code':account.totp(secret,now//30+1)}); assert 'Panel de control' in r.text
        r=client.post('/settings/2fa/disable',data={'csrf':token(r),'current':PASSWORD,'code':codes[1]}); assert '/login' in str(r.url)
        with m.db() as c: assert not account.get(c)['totp']; assert c.execute('SELECT count(*) FROM recovery_codes').fetchone()[0]==0

def test_auto_zone_and_new_pages(client,monkeypatch):
    monkeypatch.setenv('NWV_HOST_ZONE','America/Havana'); t=login(client)
    r=client.post('/settings/zone',data={'csrf':t,'zone':'auto'}); assert 'America/Havana' in r.text and app.zone_name()=='America/Havana'
    assert 'Europe/Madrid' in client.post('/settings/zone',data={'csrf':t,'zone':'Europe/Madrid'}).text
    assert app.zone_name()=='Europe/Madrid'
    assert client.get('/notifications').status_code==200
    assert client.get('/backups').status_code==200
    assert client.get('/backups/not-an-archive').status_code==404
    with patch.object(app.monitor,'certificate',return_value={'ok':True,'days':90}), patch.object(app,'call',return_value={'forwarding':True,'port':51820}): assert client.get('/diagnostics').status_code==200
    assert 'login' in client.get('/audit.csv?q=login').text
    with m.db() as c: c.execute('DELETE FROM settings')

def test_notice_dedup_and_channel_preferences(client):
    t=login(client)
    notifications.observe(None,{'ok':True,'days':90}); notifications.observe(None,{'ok':True,'days':90})
    with m.db() as c: assert c.execute("SELECT count(*) FROM notices WHERE kind='agent_down'").fetchone()[0]==1
    client.post('/notifications/preferences',data={'csrf':t,'panel_agent_down':'yes','email_agent_down':'yes'})
    notifications.observe({'policies':{},'events':[]},None); notifications.observe(None,None)
    with patch.object(notifications,'mail') as sender:
        notifications.deliver_one(); sender.assert_called_once()
    with m.db() as c: assert c.execute("SELECT count(*) FROM notices WHERE delivery='sent'").fetchone()[0]==1

def test_category_expiry_profile_binding(client):
    t=login(client)
    f={'csrf':t,'name':'Device','description':'','ip':'','routes':'10.66.66.0/24','dns':'','mtu':'','keepalive':'25','category':'Lab','expiry_value':'2029-01-01T12:00'}
    r=client.post('/peers/save',data=f); assert 'Device' in r.text
    with m.db() as c: p=c.execute('SELECT * FROM peers').fetchone(); assert p['category']=='Lab' and p['expires']>0; pid=p['id']
    assert 'Device' in client.get('/peers?category=Lab').text and 'Device' not in client.get('/peers?category=Other').text
    client.post('/profiles/save',data={'csrf':t,'name':'Linked','up':'1','down':'2','total':'3','period':'daily','zone':'UTC'})
    with m.db() as c: profile=c.execute("SELECT id FROM quota_profiles WHERE name='Linked'").fetchone()[0]
    with patch.object(app,'call',return_value={'policies':{},'events':[]}) as call:
        client.post(f'/quotas/{pid}/save',data={'csrf':t,'profile':str(profile)})
        calls=[x.kwargs for x in call.call_args_list if x.args==('sync',)]; assert calls and calls[0]['linked'][str(pid)]['total']==3*1048576 and str(pid) in calls[0]['expiry']
        client.post(f'/profiles/{profile}/delete',data={'csrf':t,'confirm':'yes'})
    with m.db() as c: assert c.execute('SELECT profile_id FROM peers WHERE id=?',(pid,)).fetchone()[0]==profile

def test_migrate_existing_database(tmp_path,monkeypatch):
    import sqlite3
    monkeypatch.setattr(m,'DATA',tmp_path)
    old=sqlite3.connect(tmp_path/'vpn.sqlite3')
    old.executescript('''CREATE TABLE admin(id INTEGER PRIMARY KEY CHECK(id=1),password TEXT NOT NULL);
    INSERT INTO admin VALUES(1,'original-hash');
    CREATE TABLE peers(id INTEGER PRIMARY KEY AUTOINCREMENT,name TEXT NOT NULL,description TEXT NOT NULL,ip TEXT NOT NULL UNIQUE,public TEXT NOT NULL UNIQUE,private TEXT NOT NULL,routes TEXT NOT NULL,dns TEXT NOT NULL,mtu INTEGER,keepalive INTEGER NOT NULL,enabled INTEGER NOT NULL DEFAULT 1,created TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);
    INSERT INTO peers(name,description,ip,public,private,routes,dns,keepalive) VALUES('Legacy','','10.66.66.2','pub','encrypted','10.66.66.0/24','',25);
    CREATE TABLE settings(key TEXT PRIMARY KEY,value TEXT NOT NULL);
    INSERT INTO settings VALUES('zone','America/Havana');'''); old.close()
    m.init(); account.init(); notifications.init(); m.init(); account.init()
    with m.db() as c:
        assert c.execute('SELECT password FROM admin').fetchone()[0]=='original-hash'
        p=c.execute('SELECT * FROM peers').fetchone(); assert p['private']=='encrypted' and p['public']=='pub' and p['expires']==0 and p['profile_id'] is None
        assert account.get(c)['username']=='admin' and not account.get(c)['totp']
        assert c.execute("SELECT value FROM settings WHERE key='zone'").fetchone()[0]=='America/Havana'
