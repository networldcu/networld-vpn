import base64, io, re, tarfile, importlib.util
from pathlib import Path
import pytest
from unittest.mock import patch
from test_panel import client,login,app,m
from test_beta072 import create
from test_agent import a,KEY
ROOT=Path(__file__).resolve().parents[1]

def test_psk_and_acl_encrypted_export(client):
    t=login(client)
    fields=dict(csrf=t,name='Secure',description='demo',ip='',routes='0.0.0.0/0',dns_mode='default',dns='',mtu='',keepalive='25',psk_mode='generate',acl_mode='allow',acl='10.20.0.0/24')
    assert client.post('/peers/save',data=fields).status_code==200
    with m.db() as c: p=c.execute('SELECT * FROM peers WHERE name=?',('Secure',)).fetchone()
    key=m.cipher().decrypt(p['psk'].encode()).decode()
    assert len(base64.b64decode(key))==32 and key!=p['psk'] and p['acl']=='10.20.0.0/24'
    assert 'PresharedKey = '+key in client.get(f'/peers/{p["id"]}/download').text
    fields.update(id=p['id'],ip=p['ip'],psk_mode='disable',acl_mode='off')
    client.post('/peers/save',data=fields)
    assert 'PresharedKey =' not in client.get(f'/peers/{p["id"]}/download').text

def test_acl_rules_are_scoped_and_default_drop(monkeypatch):
    monkeypatch.setenv('NWV_PIHOLE_ENABLED','1');monkeypatch.setenv('NWV_PIHOLE_TARGET','172.31.254.2')
    p={'public':KEY,'ip':'10.66.66.2','acl':['10.20.0.0/24']}
    rules=a.acl_rules([p]);assert '-s 10.66.66.2/32 -d 10.20.0.0/24 -j RETURN' in rules
    assert rules.count('--ctorigdst')==2 and '-A NWV_PEER_ACL -j DROP' in rules
    assert '--ctorigdst' not in a.acl_rules([])
    with pytest.raises(ValueError): a.validate([{**p,'acl':['0.0.0.0/0\n-A INPUT -j ACCEPT']}])
    with pytest.raises(ValueError): a.validate([{**p,'psk':base64.b64encode(bytes(32)).decode()}])

def test_acl_apply_order_and_psk_clear(tmp_path,monkeypatch):
    (tmp_path/'server.key').write_text(KEY);monkeypatch.setattr(a,'DATA',tmp_path)
    p={'public':KEY,'ip':'10.66.66.2'}; calls=[]
    def run(*args,**kw):
        assert args[:3]==('wg','syncconf','wg0');calls.append(Path(args[3]).read_text())
    with patch.object(a,'apply_acl',side_effect=lambda p:calls.append(p)),patch.object(a,'run',side_effect=run): a.apply([p])
    assert calls[0]==[] and calls[2]==[p] and 'PresharedKey = '+base64.b64encode(bytes(32)).decode() in calls[1]

def test_delivery_one_use_and_revoke(client):
    t=login(client);_,p=create(client,t);pid=p['id']
    r=client.post(f'/peers/{pid}/delivery',data={'csrf':t,'action':'issue','minutes':'5'})
    assert r.status_code==200
    key=re.search(r'/delivery#([A-Za-z0-9_-]{43})',r.text)[1]
    with m.db() as c: row=c.execute('SELECT * FROM delivery_links').fetchone();assert row['digest']==app.portal.digest(key) and key not in str(tuple(row))
    assert client.get('/delivery').status_code==200
    assert client.post('/delivery',data={'token':key}).status_code==200
    assert client.post('/delivery',data={'token':key}).status_code==404
    r=client.post(f'/peers/{pid}/delivery',data={'csrf':t,'action':'issue','minutes':'5'});key=re.search(r'/delivery#([A-Za-z0-9_-]{43})',r.text)[1]
    client.post(f'/peers/{pid}/delivery',data={'csrf':t,'action':'revoke'});assert client.post('/delivery',data={'token':key}).status_code==404
    assert client.post(f'/peers/{pid}/delivery',data={'csrf':t,'action':'issue','minutes':'0'}).status_code==400

def test_filter_bulk_and_confirmation(client):
    t=login(client);_,p=create(client,t,name='Alpha');_,q=create(client,t,name='Bravo')
    r=client.get('/peers?qtext=Alpha');assert 'Alpha' in r.text and 'Bravo' not in r.text
    payload=dict(csrf=t,peer_ids=[str(p['id']),str(q['id'])],action='disable')
    assert client.post('/peers/bulk',data=payload).status_code==400
    assert client.post('/peers/bulk',data={**payload,'confirm':'yes'}).status_code==200
    with m.db() as c: assert c.execute('SELECT count(*) FROM peers WHERE enabled=0').fetchone()[0]==2

def test_pihole_backup_archive_validation(tmp_path):
    spec=importlib.util.spec_from_file_location('backup_validator',ROOT/'scripts/validate-backup.py');b=importlib.util.module_from_spec(spec);spec.loader.exec_module(b)
    p=tmp_path/'test.tar.gz'
    def make(name):
        with tarfile.open(p,'w:gz') as t:
            data=b'config';m=tarfile.TarInfo(name);m.size=len(data);t.addfile(m,io.BytesIO(data))
    make('./pihole.toml');b.pihole(p)
    make('../pihole.toml')
    with pytest.raises(ValueError): b.pihole(p)
