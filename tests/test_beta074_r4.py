import importlib.util,json,time,re
from pathlib import Path
from unittest.mock import patch
import pytest
from fastapi.testclient import TestClient
from test_panel import client,login,token,app
from test_portal064 import add_peer,issue
ROOT=Path(__file__).resolve().parents[1]

def load(name):
    spec=importlib.util.spec_from_file_location(name,ROOT/'scripts'/name);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);return m

@pytest.mark.parametrize('password,valid',[('Test@#123456',True),('Abcd!%+=.,:?-123',True),('short',False),('bad dollar$123456',False),('bad"quote123456',False),('bad\nline123456',False)])
def test_password_policy(password,valid):
    broker=load('pihole-control.py');raw=json.dumps({'op':'password','password':password}).encode()+b'\n'
    if valid: assert broker.parse(raw)==password
    else:
        with pytest.raises(ValueError):broker.parse(raw)
    import subprocess
    script=(ROOT/'scripts/pihole.sh').read_text();pattern=re.search(r"password_pattern='([^']+)'",script)[1]
    assert (subprocess.run(['bash','-c','[[ $1 =~ $2 ]]','_',password,pattern]).returncode==0)==valid

def test_password_errors_redirect_without_secret(client,monkeypatch):
    monkeypatch.setenv('NWV_PIHOLE_ENABLED','1'); t=login(client);pw='Test@#123456'
    f={'csrf':t,'new':pw,'repeat':pw,'current':'test-only-password-123','confirm':'yes'}
    with patch.object(app,'pihole_password_request',return_value=True) as request, patch.object(app,'call',return_value={'udp':True,'tcp':True}):
        r=client.post('/services/pihole/password',data={**f,'repeat':'other'});assert 'no coinciden' in r.text and pw not in r.text
        r=client.post('/services/pihole/password',data={**f,'confirm':''});assert 'Confirma la breve' in r.text
        request.assert_not_called();r=client.post('/services/pihole/password',data=f);request.assert_called_once_with(pw);assert 'Contraseña de Pi-hole actualizada' in r.text

def test_portal_sections_and_page_boundaries(client):
    t=login(client);p=add_peer(client,t,'R4 fixture');key=issue(client,t,p);now=int(time.time())
    def fake(op,**kw):
        if op=='peer_view':return {'quota':None,'activity':[now-i*60 for i in range(45)],'events':[[p['id'],now-i*60,'renew' if i%2 else 'block',1,2] for i in range(45)],'sample':now}
        if op=='history':return {'totals':[[p['public'],1,2]],'selected':[],'days':[],'last_sample':now}
        raise ValueError(op)
    with patch.object(app,'call',side_effect=fake) as call:
        c=TestClient(app.app,base_url='https://vpn.example.org');r=c.post('/portal/login',data={'csrf':token(c.get('/portal')),'key':key});assert 'portal-quota' in r.text and 'role="listitem"' not in r.text
        call.reset_mock();r=c.get('/portal?section=activity&page=2');assert r.text.count('role="listitem"')==20 and '21–40 / 45' in r.text and 'portal-live.js' not in r.text and 'id="portal-quota"' not in r.text
        assert all(x.args[0]!='history' for x in call.call_args_list)
        r=c.get('/portal?section=activity&page=999');assert r.text.count('role="listitem"')==5 and '41–45 / 45' in r.text
        r=c.get('/portal?section=renewals&page=2');assert r.text.count('role="listitem"')==2 and '21–22 / 22' in r.text
        r=c.get('/portal?section=events&page=bad');assert r.text.count('role="listitem"')==20 and '1–20 / 45' in r.text
        r=c.get('/portal?section=usage');assert 'portal-usage-view' in r.text and 'portal-live.js' in r.text
        r=c.post('/portal/language',data={'csrf':c.cookies.get(app.portal.CSRF),'lang':'en','section':'events','page':'2'});assert 'Quota events' in r.text and '21–40 / 45' in r.text

def test_revision_and_socket_guard():
    m=load('upgrade-path.py');p=ROOT/'tests/fixtures/upgrade-074.json';v='0.7.0-beta.4';m.validate(p,v,v,'R4','R3')
    s=(ROOT/'scripts/pihole.sh').read_text();assert 'groupadd --gid 10001 networld-vpn-panel || exit 1' in s and 'systemctl is-active --quiet' in s and 'Socket active on host, but panel access not confirmed' in s

def test_summary_accepts_quoted_password(tmp_path):
    mod=load('pihole-summary.py');exports=tmp_path/'exports';exports.mkdir();pw='Test@#123456'
    for text in (pw, "'"+pw+"'"):
        (tmp_path/'.env').write_text('NWV_PIHOLE_HTTPS_DOMAIN=dns.example.org\nNWV_PIHOLE_TARGET=172.31.254.2\nNWV_PIHOLE_PASSWORD='+text+'\n')
        with patch.object(mod,'query',return_value={'total':10,'blocked':1,'domains':2}) as query, patch.object(mod.os,'chown'):
            assert mod.run(tmp_path,exports)==0
            assert query.call_args.args[-1]==pw
            assert pw not in (exports/'pihole-summary.json').read_text()
