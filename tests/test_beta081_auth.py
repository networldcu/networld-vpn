from types import SimpleNamespace
from starlette.requests import Request
from fastapi.testclient import TestClient
from test_panel import client, login, token, app, m
import rate_limit as r
import sqlite3
from pathlib import Path


def source(peer, *headers):
    req=Request({'type':'http','client':(peer,12345),'headers':[(k.encode(),v.encode()) for k,v in headers]})
    return r.source(req)


def test_proxy_trust(monkeypatch):
    monkeypatch.setenv('TLS_PROXY','caddy')
    monkeypatch.setattr(r,'_caddy_ips',lambda:{r._ip('172.18.0.2')})
    assert source('172.18.0.3',('x-nwv-client-ip','198.51.100.1'))=='172.18.0.3'
    assert source('172.18.0.2',('x-nwv-client-ip','198.51.100.1'),('x-forwarded-for','1.2.3.4'))=='198.51.100.1'
    assert source('172.18.0.2',('x-nwv-client-ip','198.51.100.1'),('x-nwv-client-ip','198.51.100.2'))=='172.18.0.2'
    assert source('172.18.0.2',('x-nwv-client-ip','198.51.100.1, 198.51.100.2'))=='172.18.0.2'
    assert source('172.18.0.2',('x-forwarded-for','198.51.100.1'))=='172.18.0.2'
    assert source('::ffff:192.0.2.1')=='192.0.2.1'
    assert source('2001:db8:1::abc')==source('2001:db8:1::def')=='2001:db8:1::/64'
    monkeypatch.setattr(r,'_caddy_ips',lambda:set())
    assert source('172.18.0.2',('x-nwv-client-ip','198.51.100.1'))=='172.18.0.2'
    monkeypatch.setenv('TLS_PROXY','external')
    monkeypatch.delenv('NWV_EXTERNAL_PROXY_IPS',raising=False)
    assert source('172.18.0.1',('x-nwv-client-ip','198.51.100.1'))=='172.18.0.1'
    monkeypatch.setenv('NWV_EXTERNAL_PROXY_IPS','172.18.0.1 10.0.0.0/8')
    assert source('172.18.0.1',('x-nwv-client-ip','198.51.100.1'))=='198.51.100.1'
    assert source('10.1.1.1',('x-nwv-client-ip','198.51.100.1'))=='10.1.1.1'


def test_buckets_expire_and_do_not_share():
    with sqlite3.connect(':memory:') as c:
        r.init(c)
        for _ in range(10): assert r.login(c,'A',1000)
        assert not r.login(c,'A',1299)
        assert r.login(c,'B',1299)
        assert r.login(c,'A',1300)
        for _ in range(5): assert r.second(c,'A','challenge',1300)
        assert not r.second(c,'B','challenge',1300)
        assert r.second(c,'A','other',1300)
        for _ in range(5): assert r.reauth(c,'session-A',1300)
        assert not r.reauth(c,'session-A',1300)
        assert r.reauth(c,'session-B',1300)
        r.reauth_success(c,'session-B')
        assert c.execute("SELECT count FROM auth_rate_buckets WHERE scope='reauth' AND bucket=?",(r._key('session-B'),)).fetchone()[0]==0
        for _ in range(60): assert r.portal(c,'A',1300)
        assert not r.portal(c,'A',1300)
        assert r.portal(c,'B',1300)
        r.clear_admin(c)
        assert not r.portal(c,'A',1300)
        assert r.login(c,'A',1300) and r.reauth(c,'session-A',1300)


def test_global_overload_not_shared_with_sessions():
    with sqlite3.connect(':memory:') as c:
        r.init(c)
        for i in range(300): assert r.login(c,str(i),1000)
        assert not r.login(c,'new',1001)
        assert r.reauth(c,'active',1001)
        assert r.second(c,'new','challenge',1001)
        assert r.portal(c,'new',1001)
        assert r.login(c,'new',1060)


def test_http_attacker_cannot_block_other_origin_or_active_session(client,monkeypatch):
    monkeypatch.setenv('TLS_PROXY','external'); monkeypatch.delenv('NWV_EXTERNAL_PROXY_IPS',raising=False)
    admin_csrf=login(client)
    with TestClient(app.app,base_url='https://vpn.example.org',client=('192.0.2.11',12345)) as attacker:
        csrf=token(attacker.get('/login'))
        for i in range(10):
            response=attacker.post('/login',data={'csrf':csrf,'identity':'admin','password':'invalid'},headers={'X-NWV-Client-IP':f'198.51.100.{i+1}'})
            assert 'Credenciales incorrectas' in response.text
        response=attacker.post('/login',data={'csrf':csrf,'identity':'admin','password':'invalid'})
        assert 'Demasiados intentos' in response.text
    with TestClient(app.app,base_url='https://vpn.example.org',client=('192.0.2.12',12345)) as admin:
        login(admin)
    # Active session still permits password change even during public login attack.
    response=client.post('/settings/password',data={'csrf':admin_csrf,'current':'test-only-password-123','new':'new-password-1234567','confirm':'new-password-1234567'})
    assert '/login' in str(response.url)
    with m.db() as c: assert app.PH.verify(c.execute('SELECT password FROM admin').fetchone()[0],'new-password-1234567')


def test_reauth_combined_factor_counts_once_and_success_refunds(client):
    login(client)
    with m.db() as c:
        sid=app.account.issue(c)
        req=SimpleNamespace(session={'sid':sid})
        assert not app.verify_current(c,req,'wrong',second=lambda: True)
        assert not app.verify_current(c,req,'test-only-password-123',second=lambda: False)
        assert app.verify_current(c,req,'test-only-password-123',second=lambda: True)
        assert c.execute("SELECT count FROM auth_rate_buckets WHERE scope='reauth' AND bucket=?",(r._key(sid),)).fetchone()[0]==2
        for _ in range(3): assert not app.verify_current(c,req,'wrong')
        assert not app.verify_current(c,req,'test-only-password-123')
        assert app.verify_current(c,SimpleNamespace(session={'sid':app.account.issue(c)}),'test-only-password-123')


def test_all_caddy_modes_overwrite_client_identity():
    root=Path(__file__).resolve().parents[1]
    for name in ('Caddyfile','Caddyfile.local','Caddyfile.manual','Caddyfile.custom'):
        s=(root/name).read_text()
        assert s.count('reverse_proxy panel:8080 {')==s.count('header_up X-NWV-Client-IP {http.request.remote.host}')==2
    assert '--no-proxy-headers' in (root/'panel/Dockerfile').read_text()
