from pathlib import Path
from unittest.mock import patch
import time
from test_panel import client, login, app
from test_portal064 import add_peer


def policy(u=0,d=0,ul=0,dl=0,tl=0,next_at=None,blocked=False):
    return {'used_up':u,'used_down':d,'up':ul,'down':dl,'total':tl,'next':next_at,'blocked':blocked,'warning':False,'zone':'UTC'}


def test_classification_respects_independent_limits():
    v=app.quota_display(policy(10,40,20,100,60),True)
    assert v['status']=='warning' and v['worst']['kind']=='total' and round(v['percent'],1)==83.3
    assert app.quota_display(policy(d=90,dl=100),True)['status']=='critical'
    assert app.quota_display(policy(u=101,ul=100),True)['status']=='exhausted'
    assert app.quota_display(policy(d=20,dl=100,blocked=True),True)['status']=='exhausted'
    assert app.quota_display({},True)['status']=='unlimited'
    assert app.quota_display({},False)['status']=='unknown'


def test_snapshot_summary_ranking_and_stale():
    rows=[{'id':i,'name':str(i)} for i in range(1,5)]
    policies={'1':policy(d=30,dl=100,next_at=300),'2':policy(d=95,dl=100,next_at=200),'3':policy(d=120,dl=100)}
    s=app.quota_overview(rows,policies,True,100)
    assert s['assigned']==3 and s['counts']['unlimited']==1
    assert [p['id'] for p in s['ranked']]==[3,2,1]
    assert [p['id'] for p in s['renewals']]==[2,1]
    s=app.quota_overview(rows,policies,False,100)
    assert s['counts']['unknown']==4 and not s['ranked'] and not s['confirmed']


def test_live_quota_cards_and_filters(client):
    t=login(client); a=add_peer(client,t,'Quota-normal'); b=add_peer(client,t,'Quota-critical'); c=add_peer(client,t,'Quota-exhausted')
    now=int(time.time()); policies={str(a['id']):policy(d=20,dl=100),str(b['id']):policy(d=95,dl=100),str(c['id']):policy(d=120,dl=100)}
    state={'peers':{},'quota_snapshot':policies,'telemetry':{'ts':now,'totals':[0,0],'rates':{},'series':[]}}
    hist={'totals':[],'selected':[],'days':[],'last_sample':now}
    ops=[]
    def fake(op,**kw):
        ops.append(op)
        return state if op=='stats' else {'policies':policies,'events':[]} if op=='quotas' else hist
    with patch.object(app,'call',side_effect=fake):
        r=client.get('/dashboard/live'); assert r.status_code==200 and 'data-quota-fresh="1"' in r.text
        assert '120.0%' in r.text and '95.0%' in r.text and 'data-live-region="quota-summary"' in r.text
        assert r.text.index('Estado de las cuotas')<r.text.index('Tráfico instantáneo')
        assert 'quotas' not in ops
        r=client.get('/quotas?status=critical'); assert 'Quota-critical' in r.text and 'Quota-normal' not in r.text and 'Quota-exhausted' not in r.text
        state['telemetry']['ts']=now-100
        r=client.get('/dashboard/live'); assert 'data-quota-fresh="0"' in r.text and 'Cuotas sin confirmar' in r.text and '120.0%' not in r.text


def test_brand_and_caddy_paths(client):
    for url in ('/login','/portal'):
        r=client.get(url); assert f'mark.png?v={app.VERSION}' in r.text and f'favicon.ico?v={app.VERSION}' in r.text
    assert client.get('/static/mark.png').content.startswith(b'\x89PNG')
    assert client.get('/static/favicon.ico').content[:4]==b'\x00\x00\x01\x00'
    root=Path(__file__).resolve().parents[1]
    for p in ('Caddyfile','Caddyfile.local','Caddyfile.custom'):
        s=(root/p).read_text(); assert '/static/mark.png /static/favicon.ico' in s
