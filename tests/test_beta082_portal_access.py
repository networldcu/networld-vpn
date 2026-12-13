from pathlib import Path
from starlette.requests import Request
from fastapi.testclient import TestClient
import pytest
from test_panel import client, login, token, app, m
from test_beta072 import create
import portal_access as p
import rate_limit as r

ROOT=Path(__file__).resolve().parents[1]

@pytest.fixture(autouse=True)
def clear_policy():
    with m.db() as c: c.execute('DELETE FROM settings WHERE key=?',(p.KEY,))
    yield
    with m.db() as c: c.execute('DELETE FROM settings WHERE key=?',(p.KEY,))

@pytest.mark.parametrize('raw',['','0.0.0.0/0','::/0','192.0.2.3/24','example.org','192.0.2.1','::ffff:192.0.2.0/120','192.0.2.0/24\nrespond 200'])
def test_invalid_policy(raw):
    with pytest.raises(ValueError): p.normalize('restricted',raw)


def test_normalization():
    assert p.normalize('public','192.0.2.0/24')==''
    assert p.normalize('restricted','192.0.2.0/24, 2001:db8::/48 192.0.2.0/24')=='192.0.2.0/24 2001:db8::/48'
    with pytest.raises(ValueError): p.normalize('bogus','')
    with pytest.raises(ValueError): p.normalize('restricted',' '.join(f'192.0.2.{i}/32' for i in range(65)))


def request(peer,*headers):
    return Request({'type':'http','client':(peer,12345),'headers':[(k.encode(),v.encode()) for k,v in headers]})


def test_exact_verified_source(monkeypatch):
    monkeypatch.setenv('TLS_PROXY','caddy'); monkeypatch.setattr(r,'_caddy_ips',lambda:{r._ip('172.18.0.2')})
    allow='192.0.2.0/24 2001:db8::1/128'
    for ip,expected in [('192.0.2.5',True),('198.51.100.7',False),('2001:db8::1',True),('2001:db8::2',False)]:
        assert p.allowed(request('172.18.0.2',('x-nwv-client-ip',ip)),allow)==expected
    assert not p.allowed(request('172.18.0.3',('x-nwv-client-ip','192.0.2.1')),allow)
    assert not p.allowed(request('172.18.0.2'), '172.18.0.0/16')
    assert not p.allowed(request('172.18.0.2',('x-nwv-client-ip','192.0.2.1'),('x-nwv-client-ip','192.0.2.2')),allow)
    monkeypatch.setenv('TLS_PROXY','external');monkeypatch.delenv('NWV_EXTERNAL_PROXY_IPS',raising=False)
    assert not p.allowed(request('172.18.0.1',('x-nwv-client-ip','192.0.2.1')),allow)
    monkeypatch.setenv('NWV_EXTERNAL_PROXY_IPS','172.18.0.1')
    assert p.allowed(request('172.18.0.1',('x-nwv-client-ip','192.0.2.1')),allow)


def test_public_suspended_peer_and_admin_settings(client,monkeypatch):
    monkeypatch.setenv('TLS_PROXY','external');monkeypatch.setenv('NWV_EXTERNAL_PROXY_IPS','172.18.0.1')
    assert client.get('/portal').status_code==200
    assert client.post('/settings/portal-access',data={'mode':'restricted','cidrs':'192.0.2.0/24'}).status_code==401
    t=login(client); _,peer=create(client,t)
    with m.db() as c:
        key=app.portal.recover(c,peer['id']); c.execute('UPDATE peers SET enabled=0 WHERE id=?',(peer['id'],))
    form={'csrf':t,'mode':'restricted','cidrs':'192.0.2.0/24','current':'test-only-password-123'}
    assert client.post('/settings/portal-access',data={**form,'csrf':'bad'}).status_code==403
    assert client.post('/settings/portal-access',data={**form,'cidrs':'bad'}).status_code==400
    client.post('/settings/portal-access',data={**form,'current':'wrong'})
    with m.db() as c: assert p.read(c)==''
    with TestClient(app.app,base_url='https://vpn.example.org',client=('172.18.0.1',12345)) as remote:
        def header(ip): return {'X-NWV-Client-IP':ip}
        h=header('198.51.100.5')
        csrf=token(remote.get('/portal',headers=h))
        assert remote.post('/portal/login',data={'csrf':csrf,'key':key},headers=h).status_code==200
        assert remote.cookies.get(app.portal.COOKIE)
        assert client.post('/settings/portal-access',data=form).status_code==200
        with m.db() as c: assert p.read(c)=='192.0.2.0/24'
        for route in ('/portal','/portal/login','/portal/logout','/portal/language'):
            assert remote.get(route,headers=h).status_code==403
        assert remote.post('/portal/logout',data={},headers=h).status_code==403
        assert remote.get('/portal',headers=header('192.0.2.1')).status_code==200
        assert remote.get('/login',headers=h).status_code==200
        assert client.get('/settings').status_code==200
        assert client.post('/settings/portal-access',data={**form,'mode':'public'}).status_code==200
        assert remote.get('/portal',headers=h).status_code==200
    with m.db() as c: assert c.execute("SELECT count(*) FROM audit WHERE action='portal_access_change'").fetchone()[0]==2


def test_defaults_and_container_copy():
    for name in ('Caddyfile','Caddyfile.local','Caddyfile.manual','Caddyfile.custom'):
        s=(ROOT/name).read_text()
        assert 'PANEL_PORTAL_ALLOWED_CIDRS:0.0.0.0/0 ::/0' in s
        assert s.index('handle @portal_only {')<s.index('handle @allowed {')
    assert 'PANEL_PORTAL_ALLOWED_CIDRS=0.0.0.0/0 ::/0' in (ROOT/'install.sh').read_text()
    assert 'PANEL_PORTAL_ALLOWED_CIDRS=0.0.0.0/0 ::/0' in (ROOT/'.env.example').read_text()
    assert 'PANEL_PORTAL_ALLOWED_CIDRS:-0.0.0.0/0 ::/0' in (ROOT/'docker-compose.yml').read_text()
    assert 'panel/portal_access.py' in (ROOT/'panel/Dockerfile').read_text()
