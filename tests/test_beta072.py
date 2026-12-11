import importlib.util, json, sqlite3, os, re
from pathlib import Path
from unittest.mock import patch
import pytest
from test_panel import client, login, app, m
from test_agent import a
from test_security067_r2 import G,POLICY,report
import datetime as dt
ROOT=Path(__file__).resolve().parents[1]

def create(client,csrf,mode='custom',name='Peer test',routes='10.20.0.0/24',dns='9.9.9.9'):
    r=client.post('/peers/save',data={'csrf':csrf,'name':name,'description':'','ip':'','routes':routes,'dns':dns,'dns_mode':mode,'mtu':'','keepalive':'25'})
    with m.db() as c: p=c.execute('SELECT * FROM peers WHERE name=?',(name,)).fetchone()
    return r,p

def test_automatic_token_export_qr_and_revocation(client):
    t=login(client); _,p=create(client,t); pid=p['id']
    with m.db() as c:
        key=app.portal.recover(c,pid); row=c.execute('SELECT * FROM portal_keys WHERE pid=?',(pid,)).fetchone()
        assert key and key not in row['encrypted'] and key not in row['digest']
        assert row['digest']==app.portal.digest(key)
    response=client.get(f'/peers/{pid}/download'); assert response.status_code==200 and response.headers['cache-control']=='no-store'
    assert '# Portal key: '+key in response.text and '# Portal: https://vpn.example.org/portal' in response.text
    assert key in client.get(f'/peers/{pid}/config').text
    with patch.object(app.qrcode,'make',wraps=app.qrcode.make) as make:
        assert client.get(f'/peers/{pid}/qr').content.startswith(b'\x89PNG')
        assert make.call_args.args[0]==response.text
    client.post(f'/peers/{pid}/portal',data={'csrf':t,'action':'revoke','confirm':'yes'})
    assert key not in client.get(f'/peers/{pid}/download').text
    with m.db() as c: assert app.portal.recover(c,pid) is None

def test_legacy_hash_unchanged(client):
    t=login(client);_,p=create(client,t); pid=p['id']; old='A'*43
    with m.db() as c: c.execute('UPDATE portal_keys SET digest=?,encrypted=NULL WHERE pid=?',(app.portal.digest(old),pid))
    app.portal.init()
    with m.db() as c:
        assert app.portal.recover(c,pid) is None
        assert app.portal.login(c,old)[1]==pid
    assert old not in client.get(f'/peers/{pid}/download').text
    assert 'antigua no recuperable' in client.get(f'/peers/{pid}/config').text

def test_modes_and_split_routes(client,monkeypatch):
    t=login(client)
    _,p=create(client,t,'pihole','Unavailable'); assert p is None
    monkeypatch.setenv('NWV_PIHOLE_ENABLED','1')
    _,p=create(client,t,'pihole','Split'); pid=p['id']; assert p['routes']=='10.20.0.0/24'
    config=client.get(f'/peers/{pid}/download').text
    assert f'DNS = {m.SERVER}' in config and f'AllowedIPs = 10.20.0.0/24, {m.SERVER}/32' in config
    _,full=create(client,t,'pihole','Full','0.0.0.0/0'); assert 'AllowedIPs = 0.0.0.0/0\n' in client.get(f"/peers/{full['id']}/download").text
    _,default=create(client,t,'default','Default'); assert 'DNS = '+m.DNS in client.get(f"/peers/{default['id']}/download").text
    _,custom=create(client,t,'custom','Custom'); assert 'DNS = 9.9.9.9' in client.get(f"/peers/{custom['id']}/download").text
    with patch.object(app,'call',return_value={'udp':True,'tcp':True}):
        page=client.get('/services/pihole'); assert page.status_code==200 and 'UDP: OK' in page.text and '2 / 4' in page.text
    client.post('/peers/save',data={'csrf':t,'id':pid,'name':'Split','description':'','ip':p['ip'],'routes':p['routes'],'dns_mode':'custom','dns':'9.9.9.9','mtu':'','keepalive':'25'})
    assert f'{m.SERVER}/32' not in client.get(f'/peers/{pid}/download').text
    monkeypatch.delenv('NWV_PIHOLE_ENABLED'); assert client.get(f"/peers/{full['id']}/download").status_code==409

def test_comments_are_bounded_and_cannot_inject(client):
    t=login(client);_,p=create(client,t,name='Name\nPostUp = fake'); pid=p['id']
    data=client.get(f'/peers/{pid}/download').text
    assert '\nPostUp =' not in data and '# Peer: Name PostUp = fake' in data
    try:
        assert client.post('/settings/config-files',data={'csrf':t,'brand':'x\nPostUp = fake'}).status_code==400
        assert client.post('/settings/config-files',data={'csrf':t,'brand':'Company','website':'https://example.org','name':'1','portal':'1'}).status_code==200
        assert '# Company' in client.get(f'/peers/{pid}/download').text
        with patch.object(app.qrcode,'make',wraps=app.qrcode.make) as make:
            assert client.get(f'/peers/{pid}/qr').status_code==200; assert make.call_args.args[0].startswith('[Interface]')
    finally:
        with m.db() as c: c.execute("DELETE FROM settings WHERE key LIKE 'conf_%'")

def test_firewall_scoped_rules_and_default_route(monkeypatch):
    monkeypatch.setenv('NWV_PIHOLE_ENABLED','1');monkeypatch.setenv('NWV_PIHOLE_TARGET','172.31.254.2');monkeypatch.setenv('NWV_PIHOLE_SUBNET','172.31.254.0/29')
    calls=[]
    def run(*args,**kw):
        calls.append(args)
        if args==('ip','-j','route','show','default'): return '[{"dev":"eth1"}]'
        if args[:4]==('ip','-j','route','get'): return '[{"dev":"eth0"}]'
        if args[:5]==('ip','-j','-4','route','show'): return '[]'
        return ''
    with patch.object(a,'run',side_effect=run): a.configure_firewall()
    assert sum('DNAT' in c for c in calls)==2
    assert any('eth1' in c and 'MASQUERADE' in c for c in calls)
    assert any('172.31.254.0/29' in c and 'DROP' in c for c in calls)
    assert all('--ctorigdst' in c for c in calls if '172.31.254.2' in c and 'ACCEPT' in c)
    monkeypatch.delenv('NWV_PIHOLE_ENABLED');calls.clear()
    with patch.object(a,'run',side_effect=run): a.configure_firewall()
    assert not any('DNAT' in c for c in calls)

def test_network_overlap_and_strict_pihole_policy():
    import sys
    sys.path.insert(0,str(ROOT/'scripts'))
    spec=importlib.util.spec_from_file_location('pihole_network',ROOT/'scripts/pihole-network.py'); mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)
    assert mod.choose('172.31.254.0/29','10.66.66.0/24',[],[])==('172.31.254.0/29','172.31.254.2')
    for net in ('10.66.66.0/29','8.8.8.0/29','172.31.254.0/30'):
        with pytest.raises(ValueError): mod.choose(net,'10.66.66.0/24',[],[])
    with pytest.raises(ValueError): mod.choose('172.31.254.0/29','10.66.66.0/24',[],[{'dst':'172.31.0.0/16'}])
    assert G.evaluate(report(),POLICY,'pihole','amd64','0.7.0-beta.1',dt.date(2026,11,27))['blocked']
    today=dt.date(2026,12,11)
    old=G.evaluate(report(),POLICY,'agent','amd64','0.7.0-beta.2',today)
    assert old['blocked'] and not old['temporary_exceptions']
    current=G.evaluate(report(),POLICY,'agent','amd64','0.7.0-beta.10',today)
    assert current['temporary_exceptions'] and not current['blocked']
    pihole=G.evaluate(report(),POLICY,'pihole','amd64','0.7.0-beta.10',today)
    assert pihole['blocked'] and not pihole['temporary_exceptions']
    assert (ROOT/'security/pihole-image.txt').read_text().strip() in (ROOT/'pihole/Dockerfile').read_text()
    assert 'NWV_PIHOLE_IMAGE:?' in (ROOT/'compose.pihole.yml').read_text()
