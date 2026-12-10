"""Manual ACME controller tests: no public ACME requests or real Docker changes."""
import contextlib, importlib.util, json, os, subprocess, time
from pathlib import Path
from unittest.mock import Mock, patch
import pytest
from test_panel import app,client,login,m
from test_beta075_wizard import wizard,IDENTITY

ROOT=Path(__file__).resolve().parents[1]
SPEC=importlib.util.spec_from_file_location('certificate_control',ROOT/'scripts/certificate-control.py')
ctl=importlib.util.module_from_spec(SPEC); SPEC.loader.exec_module(ctl)
JOB='a'*32
VALUE='b'*43
DOMAIN='vpn.example.org'
PASSWORD='test-only-password-123'

@pytest.mark.parametrize('occupied',['80','443','80 443'])
def test_occupied_menu_dns01(tmp_path,occupied):
    r=wizard(tmp_path,IDENTITY+['no','','1','','INSTALL'],occupied=occupied)
    assert r.returncode==0,r.stdout+r.stderr
    assert 'validación TXT manual' in r.stdout and 'CA privada' in r.stdout
    assert 'public ACME (80/443)' not in r.stdout and 'own PEM' not in r.stdout
    assert 'Panel: https://vpn.example.org:8443 (manual)' in r.stdout
    assert 'RESULT=local|8443|' in r.stdout

@pytest.mark.parametrize('raw',[b'{"op":"exec"}\n',b'{"op":"start","domain":"other.example.org"}\n',b'{"op":"check","job":"../../etc/passwd"}\n',b'{"op":"cancel"}\n',b'{"op":"start"}',b'x'*257+b'\n'])
def test_broker_rejects_arbitrary_operations(raw):
    with pytest.raises(ValueError): ctl.parse(raw)

@pytest.mark.parametrize('op',['check','cancel'])
def test_broker_request_shape(op):
    assert ctl.parse((json.dumps({'op':op,'job':JOB})+'\n').encode())==(op,JOB)
    assert ctl.parse(b'{"op":"start"}\n')==('start','')

@pytest.mark.parametrize('answers,expected',[([f'"{VALUE}"\n',f'"{VALUE}"\n'],True),([f'"{VALUE}"\n','"unrelated"\n'],False),(['"wrong"\n',f'"{VALUE}"\n'],False),([f'"prefix{VALUE}"\n',f'"{VALUE}"\n'],False)])
def test_dns_propagation_requires_exact_value_at_both_resolvers(answers,expected):
    with patch.object(ctl,'run',side_effect=[Mock(stdout=a) for a in answers]) as run:
        assert ctl.dns_ready('_acme-challenge.'+DOMAIN,VALUE) is expected
        assert all(c.args[0]=='/usr/bin/dig' for c in run.call_args_list)

@pytest.fixture
def host(tmp_path,monkeypatch):
    for name in ('scripts','acme','exports','volume'): (tmp_path/name).mkdir()
    monkeypatch.setattr(ctl,'ROOT',tmp_path);monkeypatch.setattr(ctl,'DATA',tmp_path/'acme');monkeypatch.setattr(ctl,'EXPORT',tmp_path/'exports');monkeypatch.setattr(ctl,'STATE',tmp_path/'acme/state.json');monkeypatch.setattr(ctl,'SIGNAL',tmp_path/'acme/signal.json')
    # CI fixture does not require root: production implementation checks UID, mode and symlinks.
    monkeypatch.setattr(ctl,'trusted',lambda p:p.lstat())
    monkeypatch.setattr(ctl,'atomic',lambda p,data,*args:p.write_bytes(data))
    monkeypatch.setattr(ctl,'locked',lambda p:contextlib.nullcontext())
    monkeypatch.setattr(ctl,'volume_path',lambda:tmp_path/'volume')
    (tmp_path/'VERSION').write_text('0.7.0-beta.8\n');(tmp_path/'REVISION').write_text('R1\n')
    return tmp_path

def env(host,mode='local',suffix=''):
    p=host/'.env';p.write_text(f'PANEL_DOMAIN={DOMAIN}\nPANEL_HTTPS_PORT=8443\nNWV_TLS_MODE={mode}\nCOMPOSE_FILE=docker-compose.yml:compose.{mode}.yml{suffix}\nNWV_PIHOLE_PASSWORD=preserve-this\n')
    return p

@pytest.mark.parametrize('suffix',['',':compose.pihole.yml',':compose.pihole-https.yml:compose.pihole.yml'])
def test_migration_preserves_addon_and_only_recreates_caddy(host,suffix):
    p=env(host,suffix=suffix); old=p.read_text();expected=ctl.settings();identity=ctl.deployment_identity()
    with patch.object(ctl,'compose') as compose,patch.object(ctl,'probe') as probe:
        ctl.deploy(expected,b'new-pem',identity)
    assert p.read_text()==old.replace('NWV_TLS_MODE=local','NWV_TLS_MODE=manual').replace('compose.local.yml','compose.manual.yml')
    assert (host/'volume/nwv-manual.pem').read_bytes()==b'new-pem'
    assert [c.args for c in compose.call_args_list]==[('config','--quiet'),('up','-d','--no-deps','--no-build','--pull','never','caddy')]
    probe.assert_called_once_with(DOMAIN,8443,b'new-pem')

@pytest.mark.parametrize('mode',['local','manual'])
def test_failed_probe_restores_original_certificate_and_config(host,mode):
    p=env(host,mode,':compose.pihole-https.yml:compose.pihole.yml');old=p.read_bytes();target=host/'volume/nwv-manual.pem'
    if mode=='manual': target.write_bytes(b'old')
    with patch.object(ctl,'compose') as compose,patch.object(ctl,'probe',side_effect=ValueError('failed')):
        with pytest.raises(ValueError): ctl.deploy(ctl.settings(),b'new',ctl.deployment_identity())
    assert p.read_bytes()==old
    if mode=='manual':
        assert target.read_bytes()==b'old'
        assert compose.call_count==2 and all(c.args[:3]==('exec','-T','caddy') for c in compose.call_args_list)
    else:
        assert not target.exists()
        assert compose.call_count==3 and all('agent' not in c.args and 'panel' not in c.args for c in compose.call_args_list)

def test_renewal_reloads_caddy_without_recreating_services(host):
    p=env(host,'manual');old=p.read_bytes();target=host/'volume/nwv-manual.pem';target.write_bytes(b'old')
    with patch.object(ctl,'compose') as compose,patch.object(ctl,'probe'):
        ctl.deploy(ctl.settings(),b'new',ctl.deployment_identity())
    assert p.read_bytes()==old and target.read_bytes()==b'new'
    compose.assert_called_once_with('exec','-T','caddy','caddy','reload','--config','/etc/caddy/Caddyfile','--adapter','caddyfile','--force')

def test_changed_deployment_refuses_to_install(host):
    p=env(host);expected=ctl.settings();identity=ctl.deployment_identity();p.write_text(p.read_text().replace('preserve-this','new-value'))
    with patch.object(ctl,'compose') as compose,pytest.raises(ValueError): ctl.deploy(expected,b'new',identity)
    compose.assert_not_called();assert not (host/'volume/nwv-manual.pem').exists()

def test_settings_refuse_external_custom_and_unknown_overlays(host):
    for mode,suffix in [('custom',''),('external',''),('local',':untrusted.yml')]:
        env(host,mode,suffix)
        with pytest.raises(ValueError): ctl.settings()

def test_request_stale_job_and_cooldown(host):
    env(host);ctl.publish('waiting',JOB,started=int(time.time()),name='_acme-challenge.'+DOMAIN,value=VALUE)
    with patch.object(ctl,'active',return_value=True),patch.object(ctl,'run') as run:
        assert not ctl.request('start') and not ctl.request('check','f'*32)
        assert ctl.request('check',JOB);run.assert_not_called()
        assert ctl.read_json(ctl.SIGNAL)=={'op':'check','job':JOB}
    with patch.object(ctl,'active',return_value=False): assert not ctl.request('start')

def test_hook_cancellation_never_confirms_dns(host,monkeypatch):
    env(host);ctl.publish('starting',JOB,started=int(time.time()));ctl.SIGNAL.write_text(json.dumps({'op':'cancel','job':JOB}));monkeypatch.setenv('CERTBOT_DOMAIN',DOMAIN);monkeypatch.setenv('CERTBOT_VALIDATION',VALUE)
    with patch.object(ctl,'dns_ready') as dns,pytest.raises(ValueError): ctl.hook()
    dns.assert_not_called();assert ctl.read_json(ctl.STATE)['phase']=='cancelled'

def test_panel_protected_and_txt_not_exposed_to_portal(client,monkeypatch):
    monkeypatch.setenv('TLS_PROXY','local')
    state={'phase':'waiting','job':JOB,'updated':int(time.time()),'name':'_acme-challenge.'+DOMAIN,'value':VALUE}
    with patch.object(app,'certificate_control_ready',return_value=True),patch.object(app,'certificate_status',return_value=state),patch.object(app.monitor,'certificate',return_value={'ok':False}),patch.object(app,'certificate_request',return_value=True) as request:
        assert VALUE not in client.get('/portal').text
        assert client.post('/server/certificate',data={'op':'start'}).status_code==401
        token=login(client); page=client.get('/server');assert VALUE in page.text and 'Comprobar TXT' in page.text
        form={'csrf':token,'op':'check','job':JOB,'current':PASSWORD}
        assert client.post('/server/certificate',data={**form,'csrf':'invalid'}).status_code==403
        assert client.post('/server/certificate',data={**form,'op':'exec'}).status_code==400
        client.post('/server/certificate',data={**form,'current':'wrong'});request.assert_not_called()
        client.post('/server/certificate',data=form);request.assert_called_once_with('check',JOB)
        with m.db() as c: assert VALUE not in str(c.execute('SELECT * FROM audit').fetchall())

def test_panel_requires_totp_if_enabled(client,monkeypatch):
    monkeypatch.setenv('TLS_PROXY','manual');token=login(client)
    with m.db() as c: c.execute("UPDATE account SET totp='fixture' WHERE id=1")
    try:
        with patch.object(app,'certificate_control_ready',return_value=True),patch.object(app.account,'verify_second',return_value=False) as second,patch.object(app,'certificate_request') as request,patch.object(app.monitor,'certificate',return_value={'ok':False}):
            client.post('/server/certificate',data={'csrf':token,'op':'start','current':PASSWORD,'code':'123456'});second.assert_called_once();request.assert_not_called()
    finally:
        with m.db() as c: c.execute("UPDATE account SET totp='' WHERE id=1")

def test_manual_notification_thresholds_deduplicate(client,monkeypatch):
    monkeypatch.setenv('TLS_PROXY','manual');agent={'policies':{},'events':[]}
    for days in (31,30,30,15,7,3,2,1,1,90,30):
        app.notifications.observe(agent,{'ok':True,'days':days,'lifetime_days':90})
    with m.db() as c:
        rows=c.execute("SELECT subject FROM notices WHERE kind='certificate'").fetchall()
    assert [r[0] for r in rows].count('HTTPS DNS-01: 30 d')==2
    assert [r[0] for r in rows].count('HTTPS DNS-01: 1 d')==1
