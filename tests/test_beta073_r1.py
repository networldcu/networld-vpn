import importlib.util, json
from pathlib import Path
from unittest.mock import patch
import pytest
from test_panel import client,login,app,m
from test_beta072 import create
from test_agent import a,KEY
ROOT=Path(__file__).resolve().parents[1]
PASSWORD='test-only-password-123'

def load(name):
    spec=importlib.util.spec_from_file_location(name,ROOT/'scripts'/name)
    mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod);return mod

def test_theme_icon_cycle_and_internal_return(client):
    t=login(client)
    page=client.get('/peers');assert 'theme-select' not in page.text and 'theme-button' in page.text and '#moon' in page.text
    for theme,icon in [('auto','monitor'),('light','sun'),('dark','moon')]:
        page=client.post('/theme',data={'csrf':t,'theme':theme,'return_to':'/peers'})
        assert str(page.url).endswith('/peers') and f'data-theme="{theme}"' in page.text and f'#{icon}' in page.text
    r=client.post('/theme',data={'csrf':t,'theme':'light','return_to':'//evil.example'},follow_redirects=False)
    assert r.headers['location']=='/'

def test_compact_peer_ui(client):
    t=login(client);create(client,t)
    r=client.get('/peers');assert 'peer-view-toolbar' in r.text and '#gauge' in r.text and '#chart' in r.text
    css=(ROOT/'panel/static/style.css').read_text();assert '.icon-button svg{width:16px;height:16px' in css and '@media(pointer:coarse)' in css

def test_admin_https_rules_fail_closed(monkeypatch):
    monkeypatch.setenv('NWV_PIHOLE_ENABLED','1');monkeypatch.setenv('NWV_PIHOLE_TARGET','172.31.254.2');monkeypatch.setenv('NWV_PIHOLE_HTTPS_DOMAIN','dns.example.org')
    p={'public':KEY,'ip':'10.66.66.2'}
    denied=a.acl_rules([p]);assert '--dport 443 -j DROP' in denied and '--ctorigdstport 443' not in denied
    allowed=a.acl_rules([{**p,'pihole_admin':True,'acl':['10.20.0.0/24']}]);assert allowed.index('--ctorigdstport 443 -j RETURN')<allowed.index('--dport 443 -j DROP')
    assert '--dport 443 -j DROP' in a.acl_rules([])
    with pytest.raises(ValueError): a.validate([{**p,'pihole_admin':'true'}])
    monkeypatch.delenv('NWV_PIHOLE_HTTPS_DOMAIN');assert '--dport 443' not in a.acl_rules([{**p,'pihole_admin':True}])

def test_private_admin_authorization_by_key_and_split_route(client,monkeypatch):
    monkeypatch.setenv('NWV_PIHOLE_ENABLED','1');monkeypatch.setenv('NWV_PIHOLE_HTTPS_DOMAIN','dns.example.org')
    t=login(client);_,p=create(client,t,'default','Admin','10.20.0.0/24');_,q=create(client,t,'default','Other','10.20.0.0/24')
    with m.db() as c: c.execute("DELETE FROM settings WHERE key='pihole_admin_keys'")
    try:
        form={'csrf':t,'admin_keys':p['public'],'current':PASSWORD,'confirm':'yes'}
        assert client.post('/services/pihole/access',data={**form,'admin_keys':'invalid'}).status_code==400
        with patch.object(app,'call',side_effect=lambda op,**data: {'udp':True,'tcp':True} if op=='pihole_status' else {'public':'test-public','peers':{}} if op=='stats' else {'applied':len(data['peers'])}):
            assert client.post('/services/pihole/access',data=form).status_code==200
            assert 'https://dns.example.org/admin/' in client.get('/services/pihole').text
            d=app.desired();assert next(x for x in d if x['public']==p['public'])['pihole_admin'] is True and 'pihole_admin' not in next(x for x in d if x['public']==q['public'])
            assert '10.20.0.0/24, 10.66.66.1/32' in client.get(f'/peers/{p["id"]}/download').text
            assert '10.20.0.0/24, 10.66.66.1/32' not in client.get(f'/peers/{q["id"]}/download').text
            client.post(f'/peers/{p["id"]}/action',data={'csrf':t,'action':'rotate','confirm':'yes'})
            assert len([x for x in app.desired() if x.get('pihole_admin')])==1
            assert all(x['public']!=p['public'] for x in app.desired())
    finally:
        with m.db() as c: c.execute("DELETE FROM settings WHERE key='pihole_admin_keys'")

def test_password_control_reauth_and_bounded_message(client,monkeypatch):
    monkeypatch.setenv('NWV_PIHOLE_ENABLED','1');t=login(client)
    form={'csrf':t,'current':PASSWORD,'new':'new-pihole-password-1234','repeat':'new-pihole-password-1234','confirm':'yes'}
    with patch.object(app,'pihole_password_request',return_value=True) as change, patch.object(app,'call',side_effect=lambda op,**data: {'udp':True,'tcp':True} if op=='pihole_status' else {'public':'test-public','peers':{}} if op=='stats' else {'applied':len(data['peers'])}):
        assert client.post('/services/pihole/password',data={**form,'csrf':'bad'}).status_code==403
        assert '12 a 128' in client.post('/services/pihole/password',data={**form,'new':'short'}).text
        client.post('/services/pihole/password',data={**form,'current':'wrong'});change.assert_not_called()
        page=client.post('/services/pihole/password',data=form);change.assert_called_once_with(form['new']);assert 'Contraseña de Pi-hole actualizada' in page.text
        with m.db() as c: assert form['new'] not in str(c.execute('SELECT * FROM audit').fetchall())
    broker=load('pihole-control.py')
    assert broker.parse(json.dumps({'op':'password','password':form['new']}).encode()+b'\n')==form['new']
    for raw in (b'{"op":"shell","password":"foo"}\n',b'{"op":"password","password":"short"}\n',b'x'*513,b'{"op":"password","password":"new-pihole-password-1234","cmd":"id"}\n'):
        with pytest.raises(ValueError):broker.parse(raw)

def test_explicit_revision_only():
    mod=load('upgrade-path.py');path=ROOT/'tests/fixtures/upgrade-073.json';v='0.7.0-beta.3'
    mod.validate(path,v,v,'R1')
    with pytest.raises(ValueError):mod.validate(path,v,v)
    with pytest.raises(ValueError):mod.validate(path,v,v,'R2')
    with pytest.raises(ValueError):mod.validate(path,'0.7.0-beta.2',v,'R1')

def test_broker_invokes_only_password_script(tmp_path,monkeypatch):
    import os, types
    if os.getuid()!=0: pytest.skip('Root ownership check requires root fixture')
    broker=load('pihole-control.py');monkeypatch.setattr(broker,'ROOT',tmp_path)
    (tmp_path/'scripts').mkdir();(tmp_path/'scripts/pihole.sh').write_text('# fixture\n');(tmp_path/'REVISION').write_text('R1\n');(tmp_path/'.env').write_text('fixture\n');
    for x in (tmp_path,tmp_path/'scripts',tmp_path/'scripts/pihole.sh',tmp_path/'.env'): x.chmod(0o700 if x.is_dir() else 0o600)
    with patch.object(broker.subprocess,'run',return_value=types.SimpleNamespace(returncode=0)) as run:
        password='test-password-1234567890';assert broker.change(password)
        args,kwargs=run.call_args;assert args[0]==['/bin/bash',str(tmp_path/'scripts/pihole.sh'),'password'] and password not in str(args) and kwargs['input']==f'{password}\n{password}\nPASSWORD\n'
        (tmp_path/'scripts/pihole.sh').chmod(0o666);assert not broker.change(password);assert run.call_count==1
