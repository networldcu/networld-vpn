from pathlib import Path
from unittest.mock import patch
from test_panel import client, login, token, app, m
ROOT=Path(__file__).resolve().parents[1]

def test_dashboard_live_auth_and_cookie(client):
    assert client.get('/dashboard/live').status_code==401
    login(client)
    r=client.get('/dashboard/live')
    assert r.status_code==200 and 'data-live-region="metrics"' in r.text
    assert '<html' not in r.text and 'set-cookie' not in r.headers
    assert r.headers['cache-control']=='no-store'
    assert 'data-agent-online="1"' in r.text
    assert 'data-history-online="0"' in r.text
    client.post('/logout',data={'csrf':token(client.get('/'))})
    assert client.get('/dashboard/live').status_code==401

def test_live_data_changes_and_offline(client):
    login(client)
    fake={'totals':[['key',1024,2048]],'selected':[['key',1024,2048]],'days':[],'last_sample':None}
    with patch.object(app,'call',side_effect=lambda op,**kw: {'peers':{}} if op=='stats' else fake):
        r=client.get('/dashboard/live')
        assert '1.0 KiB' in r.text and '2.0 KiB' in r.text and 'data-history-online="1"' in r.text
    with patch.object(app,'call',side_effect=OSError):
        r=client.get('/dashboard/live')
        assert 'data-agent-online="0"' in r.text and 'data-history-online="0"' in r.text

def test_dashboard_script_and_favicon(client):
    r=client.get('/login'); assert 'rel="icon"' in r.text and f'favicon.ico?v={app.VERSION}' in r.text
    assert client.get('/static/mark.svg').status_code==200
    login(client); r=client.get('/')
    assert f'dashboard-live.js?v={app.VERSION}' in r.text and '/static/refresh.js' not in r.text
    assert 'live-toggle' in r.text and 'live-status' in r.text
    assert '/static/statistics-live.js' in client.get('/statistics').text
    assert '/static/peers.js' in client.get('/peers').text

def test_bootstrap_no_pager_or_unzip():
    s=(ROOT/'bootstrap.sh').read_text()
    assert 'less ' not in s and 'unzip' not in s and 'z.extractall()' in s
    assert s.index('sha256sum -c')<s.index('Type PROCEED')<s.index('bash "$ACTION.sh"')
