"""Local tests for beta.13. Temporary test keys only, no network."""
import base64, os, pathlib, shutil, subprocess
from unittest.mock import patch
import pytest
from test_panel import client, login, app, m
from test_agent import a
from cryptography.hazmat.primitives.asymmetric.x25519 import X25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat
ROOT=pathlib.Path(__file__).resolve().parents[1]

def pub():
    return base64.b64encode(X25519PrivateKey.generate().public_key().public_bytes(Encoding.Raw,PublicFormat.Raw)).decode()

@pytest.mark.parametrize('value',['', 'bad',base64.b64encode(bytes(32)).decode(),base64.b64encode(b'\x01'+bytes(31)).decode()])
def test_bad_public_key(value):
    with pytest.raises(ValueError): m.client_public_key(value)

def test_external_peer_lifecycle(client):
    t=login(client); old=pub(); new=pub()
    f=dict(csrf=t,name='Client owned',description='',ip='',routes='0.0.0.0/0',dns='1.1.1.1',keepalive='25',client_public=old)
    with patch.object(m,'keys',side_effect=AssertionError('server key generation forbidden')):
        assert client.post('/peers/save',data=f).status_code==200
    with m.db() as c:
        p=c.execute('SELECT * FROM peers').fetchone(); pid=p['id']; assert p['public']==old and p['private']==''
        token=app.portal.recover(c,pid); sid,_=app.portal.login(c,token,origin='192.0.2.3')
    r=client.get(f'/peers/{pid}/download'); assert r.status_code==200 and '.conf.template' in r.headers['content-disposition'] and 'PrivateKey = <CLIENT_PRIVATE_KEY>' in r.text and token not in r.text
    assert client.get(f'/peers/{pid}/qr').status_code==409
    assert client.post(f'/peers/{pid}/delivery',data=dict(csrf=t,action='issue',minutes=15)).status_code==409
    assert client.post(f'/peers/{pid}/action',data=dict(csrf=t,action='rotate',confirm='yes')).status_code==409
    assert '/qr' not in client.get(f'/peers/{pid}/config').text
    assert client.post('/peers/save',data={**f,'id':pid,'ip':p['ip'],'client_public':new}).status_code==200
    with m.db() as c:
        q=c.execute('SELECT * FROM peers').fetchone(); assert q['public']==new and q['private']=='' and q['ip']==p['ip']
        assert app.portal.recover(c,pid)!=token and app.portal.current(c,sid) is None
    client.post('/peers/save',data={**f,'id':pid,'ip':p['ip'],'client_public':old})
    with m.db() as c: assert c.execute('SELECT public FROM peers').fetchone()[0]==new

def test_accounting_failure_and_recovery(monkeypatch):
    from types import SimpleNamespace
    server=SimpleNamespace(next_sample=0)
    monkeypatch.setattr(a,'accounting_state',{'status':'unknown','since':None})
    with patch.object(a,'enforce',side_effect=RuntimeError('fixture')),patch.object(a,'apply') as apply:
        a.AccountingServer.service_actions(server); apply.assert_called_once_with([])
        assert a.accounting_state['status']=='failed' and a.accounting_state['since']
    server.next_sample=0
    with patch.object(a,'enforce',side_effect=RuntimeError('fixture')),patch.object(a,'apply',side_effect=RuntimeError('fixture')):
        a.AccountingServer.service_actions(server); assert a.accounting_state['status']=='fail_closed_error'
    server.next_sample=0
    with patch.object(a,'enforce'),patch.object(a,'stats',return_value={'peers':{}}),patch.object(a.telemetry,'sample'):
        a.AccountingServer.service_actions(server); assert a.accounting_state=={'status':'ok','since':None}

def test_accounting_alert_visible(client):
    login(client)
    with patch.object(app,'call',side_effect=lambda op,**kw: {'public':'test','peers':{},'accounting':{'status':'fail_closed_error'}} if op=='stats' else {}):
        r=client.get('/'); assert r.status_code==200 and 'Fallo crítico de contabilidad' in r.text and 'No se pudo confirmar el bloqueo' in r.text

def test_caddy_capabilities_and_hsts():
    assert 'cap_add: [NET_BIND_SERVICE]' in (ROOT/'docker-compose.yml').read_text()
    for n in ('Caddyfile','Caddyfile.custom','Caddyfile.manual'): assert 'Strict-Transport-Security' in (ROOT/n).read_text()
    assert 'Strict-Transport-Security' not in (ROOT/'Caddyfile.local').read_text()

@pytest.fixture
def gpg_home(tmp_path):
    if not shutil.which('gpg') or not shutil.which('gpgv'): pytest.skip('GnuPG unavailable')
    home=tmp_path/'offline';home.mkdir(mode=0o700)
    env={**os.environ,'GNUPGHOME':str(home)}
    def gpg(*args): return subprocess.check_output(['gpg','--batch','--pinentry-mode','loopback','--passphrase','',*args],env=env,stderr=subprocess.PIPE)
    try:
        gpg('--quick-generate-key','NWV test only','rsa2048','sign,encrypt','1d')
        fp=next(line.split(':')[9] for line in gpg('--with-colons','--list-keys').decode().splitlines() if line.startswith('fpr:'))
        yield env,gpg,fp
    finally:
        subprocess.run(['gpgconf','--kill','all'],env=env,capture_output=True)

def test_signed_release_rejects_tampering(tmp_path,gpg_home):
    env,gpg,fp=gpg_home; keyring=tmp_path/'public.gpg';keyring.write_bytes(gpg('--export',fp)); version='0.7.0-beta.13';name='networld-vpn-'+version
    for ext in ('zip','zip.sha256','bootstrap.sh','security-report.zip'): (tmp_path/(name+'.'+ext)).write_text('fixture '+ext)
    script=ROOT/'scripts/release-signature.sh'
    subprocess.run(['bash',str(script),'sign',version,str(tmp_path),fp],env=env,check=True,timeout=20)
    verify=['bash',str(script),'verify',version,str(tmp_path),str(keyring)]
    subprocess.run(verify,check=True,timeout=20)
    (tmp_path/(name+'.zip')).write_text('tampered'); assert subprocess.run(verify,capture_output=True,timeout=20).returncode!=0

def test_public_backup_no_private_on_host(tmp_path,gpg_home):
    if os.geteuid()!=0: pytest.skip('root-only permission validation')
    env,gpg,fp=gpg_home; public=tmp_path/'public.gpg';public.write_bytes(gpg('--export',fp)); secret=tmp_path/'secret.gpg';secret.write_bytes(gpg('--export-secret-keys',fp));base=tmp_path/'server';base.mkdir(mode=0o700)
    helper=ROOT/'scripts/backup-public-key.sh'
    def configure(path,fingerprint):
        return subprocess.run(['bash','-c','set -eu; umask 077; BASE=$1; source "$2"; nwv_public_configure "$3" "$4"','_',str(base),str(helper),str(path),fingerprint],capture_output=True,timeout=20)
    assert configure(secret,fp).returncode!=0 and not (base/'backup.recipient').exists()
    assert configure(public,'A'*40).returncode!=0 and not (base/'backup.recipient').exists()
    result=configure(public,fp); assert result.returncode==0,result.stderr.decode()
    plain=tmp_path/'plain';plain.write_bytes(b'test backup contents'); out=tmp_path/'encrypted';home=base/'temporary'
    subprocess.run(['bash','-c','set -eu; umask 077; BASE=$1; source "$2"; nwv_public_encrypt "$3" "$4" "$5"','_',str(base),str(helper),str(plain),str(out),str(home)],check=True,timeout=20)
    assert gpg('--decrypt',str(out))==plain.read_bytes()
    assert subprocess.check_output(['gpg','--homedir',str(home),'--batch','--with-colons','--list-secret-keys']).strip()==b''
    assert not (base/'backup.passphrase').exists()
    assert subprocess.run(['gpg','--homedir',str(home),'--batch','--decrypt',str(out)],capture_output=True,timeout=20).returncode!=0
    subprocess.run(['gpgconf','--homedir',str(home),'--kill','all'],capture_output=True)
