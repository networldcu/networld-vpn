from test_panel import client, login, token, app, m
from app import account
PASSWORD='test-only-password-123'

def test_oracle_setup_and_replaced_enrollment(client):
    t=login(client)
    r=client.post('/settings/2fa/start',data={'csrf':t,'current':PASSWORD})
    assert 'Oracle Mobile Authenticator' in r.text and 'Google Authenticator' in r.text
    assert 'SHA-1' in r.text and '30 segundos' in r.text
    old=client.cookies.get('nwv_session')
    r=client.post('/settings/2fa/start',data={'csrf':token(r),'current':PASSWORD})
    assert client.get('/settings/2fa/qr').status_code==200
    client.cookies.clear(); client.cookies.set('nwv_session',old)
    assert client.get('/settings/2fa/qr').status_code==404
    assert str(client.get('/settings/2fa').url).endswith('/settings')

def test_help_and_asset_version(client):
    assert client.get('/help').status_code==401
    login(client); r=client.get('/help')
    assert r.status_code==200 and 'Ayuda' in r.text and f'networldcu/networld-vpn/tree/v{app.VERSION}/docs' in r.text
    assert f'/static/style.css?v={app.ASSET_VERSION}' in r.text
    assert r.headers['permissions-policy']=='camera=(), microphone=(), geolocation=()'
