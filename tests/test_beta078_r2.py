"""R2 regression tests; no host services, DNS or real ACME issuance."""
import importlib.util, json, os, pathlib, stat, subprocess, time
from unittest.mock import patch
import pytest
from test_certificate_manual import ctl, host, env, JOB, VALUE, DOMAIN
from test_panel import app, client, login
from test_certificate_manual import PASSWORD
ROOT=pathlib.Path(__file__).resolve().parents[1]

def module(name):
    spec=importlib.util.spec_from_file_location(name, ROOT/'scripts'/f'{name}.py')
    obj=importlib.util.module_from_spec(spec); spec.loader.exec_module(obj); return obj

@pytest.mark.parametrize('mode',[0o775,0o777,0o755])
def test_normalize_copied_scripts(tmp_path,mode):
    helper=module('normalize-host-code'); root=tmp_path/'deployment'; root.mkdir(mode=0o775); scripts=root/'scripts'; scripts.mkdir(); scripts.chmod(mode)
    nested=scripts/'nested'; nested.mkdir(); nested.chmod(0o777)
    cmd=nested/'run.sh'; cmd.write_text('test');cmd.chmod(0o775)
    py=scripts/'plain.py';py.write_text('test');py.chmod(0o664)
    private=root/'.env';private.write_text('retained');private.chmod(0o600)
    if os.geteuid()==0: helper.normalize(root)
    else:
        with patch.object(helper.os,'chown') as chown:
            helper.normalize(root); assert chown.call_count==5
    assert [stat.S_IMODE(p.stat().st_mode) for p in (root,scripts,nested,cmd,py,private)]==[0o700,0o755,0o755,0o755,0o644,0o600]
    assert private.read_text()=='retained'

@pytest.mark.parametrize('kind',['symlink','hardlink','fifo'])
def test_normalize_refuses_unexpected_path_without_changing_target(tmp_path,kind):
    helper=module('normalize-host-code');root=tmp_path/'deployment';root.mkdir();scripts=root/'scripts';scripts.mkdir();scripts.chmod(0o775)
    outside=tmp_path/'outside';outside.write_text('unchanged');outside.chmod(0o666)
    p=scripts/'unexpected'
    if kind=='symlink': p.symlink_to(outside)
    elif kind=='hardlink': os.link(outside,p)
    else: os.mkfifo(p)
    with pytest.raises(ValueError): helper.normalize(root)
    assert stat.S_IMODE(scripts.stat().st_mode)==0o775 and outside.read_text()=='unchanged' and stat.S_IMODE(outside.stat().st_mode)==0o666

def test_permission_integration_and_revision():
    ins=(ROOT/'install.sh').read_text();up=(ROOT/'upgrade.sh').read_text();cert=(ROOT/'scripts/certificates.sh').read_text()
    assert ins.index('normalize-host-code.py') < ins.index('cat > .env')
    assert 'normalize-host-code.py" "$DEST"' in ins and ins.count('normalize-host-code.py')==2
    assert up.index('normalize-host-code.py') < up.index('bash scripts/pihole-audit.sh')
    assert cert.index('normalize-host-code.py') < cert.index('certificate-control.py preflight') < cert.index('systemctl enable --now')
    assert up.index('systemctl is-active --quiet networld-vpn-certificate-control.socket') < up.index('docker compose stop panel')
    path=ROOT/'upgrade-compatibility.json'; validator=module('upgrade-path');version=(ROOT/'VERSION').read_text().strip()
    validator.validate(path,version,version,'R2','R1')
    for old,new in [('R2','R2'),('R2','R1'),('initial','R2')]:
        with pytest.raises(ValueError): validator.validate(path,version,version,new,old)

@pytest.mark.parametrize('lines,success',[(['short','long-test-passphrase-1234','wrong','long-test-passphrase-1234','long-test-passphrase-1234'],True),(['short'],False),(['long-test-passphrase-1234'],False)])
def test_backup_configure_retry_and_eof(tmp_path,lines,success):
    # Redirect fixed paths and root-only ownership in the test copy, not production.
    script=(ROOT/'scripts/backup-encrypted.sh').read_text().replace('cd /opt/networld-vpn',f'cd {tmp_path}').replace('BASE=/var/lib/networld-vpn',f'BASE={tmp_path}/data').replace('[[ $EUID == 0 ]]','true').replace('-o root -g root','').replace('-o root -g 10001','')
    p=tmp_path/'backup.sh';p.write_text(script)
    result=subprocess.run(['bash',str(p),'--configure'],input='\n'.join(lines)+'\n',text=True,capture_output=True,timeout=8)
    key=tmp_path/'data/backup.passphrase'
    assert (result.returncode==0)==success
    assert key.exists()==success
    assert 'long-test-passphrase' not in result.stdout+result.stderr
    if success:
        assert key.read_text()=='long-test-passphrase-1234\n' and stat.S_IMODE(key.stat().st_mode)==0o600
        assert 'Passphrase too short' in result.stderr and 'Passphrases do not match' in result.stderr
        repeat=subprocess.run(['bash',str(p),'--configure'],input='another-long-passphrase\nanother-long-passphrase\n',text=True,capture_output=True,timeout=8)
        assert repeat.returncode!=0 and key.read_text()=='long-test-passphrase-1234\n'

def test_status_read_only_admin_and_deadline(client,monkeypatch):
    monkeypatch.setenv('TLS_PROXY','local');now=int(time.time())
    state={'phase':'waiting','job':JOB,'updated':now,'expires':now+900,'name':'_acme-challenge.'+DOMAIN,'value':VALUE,'private':'never-export'}
    with patch.object(app.monitor,'read_export',return_value=state),patch.object(app,'certificate_control_ready',return_value=True),patch.object(app.monitor,'certificate',return_value={'ok':False}),patch.object(app,'certificate_request') as request:
        assert client.get('/server/certificate/status').status_code==401
        login(client);r=client.get('/server/certificate/status');assert r.status_code==200 and r.headers['cache-control']=='no-store'
        assert r.json()['expires']==now+900 and r.json()['phase']=='waiting'
        assert VALUE not in r.text and 'never-export' not in r.text
        assert 'certificate-countdown' in client.get('/server').text and 'certificate-live.js' in client.get('/server').text
        request.assert_not_called()
        state['expires']=now+901
        assert 'expires' not in app.certificate_status()

@pytest.mark.parametrize('reason,word',[('host_permissions','Permisos'),('busy_or_stale','solicitud activa'),('unavailable','comunicar'),('host_error','journalctl')])
def test_safe_bilingual_rejection(client,monkeypatch,reason,word):
    monkeypatch.setenv('TLS_PROXY','local');token=login(client)
    with patch.object(app,'certificate_control_ready',return_value=True),patch.object(app,'certificate_request',return_value=reason),patch.object(app.monitor,'certificate',return_value={'ok':False}):
        r=client.post('/server/certificate',data={'csrf':token,'op':'start','current':PASSWORD});assert word in r.text
