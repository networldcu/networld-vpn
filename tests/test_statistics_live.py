from unittest.mock import patch
from test_panel import client, login, token, app


def test_statistics_live_auth_filters_and_no_cookie(client):
    assert client.get('/statistics/live').status_code == 401
    login(client)
    data={'totals':[], 'selected':[], 'days':[], 'last_sample':None}
    with patch.object(app,'call',return_value=data) as call:
        response=client.get('/statistics/live?period=custom&start=2026-01-01&end=2026-01-02&peer_id=42&page=2')
        assert response.status_code == 200
        assert 'data-history-online="1"' in response.text
        assert '<html' not in response.text and '<form' not in response.text
        assert 'set-cookie' not in response.headers and response.headers['cache-control']=='no-store'
        assert call.call_args.kwargs['keys']==[]
        assert call.call_args.kwargs['end']-call.call_args.kwargs['start']==172800
        assert client.get('/statistics/live?period=invalid').status_code==400
    client.post('/logout',data={'csrf':token(client.get('/'))})
    assert client.get('/statistics/live').status_code==401


def test_statistics_live_data_changes_and_unavailable(client):
    login(client)
    data={'totals':[['key',1024,2048]],'selected':[['key',1024,2048]],'days':[],'last_sample':None}
    with patch.object(app,'call',return_value=data):
        result=client.get('/statistics/live?period=7')
        assert '1.0 KiB' in result.text and '2.0 KiB' in result.text
        data['selected']=[['key',4096,8192]]
        result=client.get('/statistics/live?period=7')
        assert '4.0 KiB' in result.text and '8.0 KiB' in result.text
    with patch.object(app,'call',side_effect=OSError):
        assert 'data-history-online="0"' in client.get('/statistics/live').text
    html=client.get('/statistics').text
    assert 'statistics-live.js' in html and '/static/refresh.js' not in html and 'statistics-toggle' in html
    assert html.index('statistics-data')>html.rindex('</form>')
