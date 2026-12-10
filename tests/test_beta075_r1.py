"""Regression tests; mocked input, no actual host changes or image scans."""
import io, json, os, pathlib, subprocess, sys
from types import SimpleNamespace
from unittest.mock import patch
import pytest
from test_panel import app, m, client
ROOT=pathlib.Path(__file__).resolve().parents[1]

def prompt(lines):
    cmd='set -Eeuo pipefail; source scripts/install-credentials.sh; collect_admin_password; [[ $ADMIN_PASSWORD == "  sample-TEST-123!  " ]]; echo accepted'
    return subprocess.run(['bash','-c',cmd],cwd=ROOT,input='\n'.join(lines)+'\n',text=True,capture_output=True,timeout=5)

def test_password_retry_length_mismatch_and_preserves_spaces():
    r=prompt(['short','sample-TEST-123!','wrong-confirmation','  sample-TEST-123!  ','  sample-TEST-123!  '])
    assert r.returncode==0 and 'accepted' in r.stdout
    assert 'Invalid length' in r.stderr and 'Passwords do not match' in r.stderr
    assert 'sample-TEST' not in r.stdout+r.stderr

def test_password_eof_does_not_continue():
    r=prompt(['short'])
    assert r.returncode!=0 and 'accepted' not in r.stdout

def test_initial_password_does_not_reset_existing_admin(client):
    with m.db() as c: old=c.execute('SELECT password FROM admin').fetchone()[0]
    app.store_admin_password('different-test-password',initial_only=True)
    with m.db() as c: assert c.execute('SELECT password FROM admin').fetchone()[0]==old

def test_initial_pipe_password_and_repeat(client,monkeypatch):
    with m.db() as c: c.execute('DELETE FROM admin')
    monkeypatch.setattr(sys,'stdin',SimpleNamespace(buffer=io.BytesIO(b'  sample-TEST-123!  \n')))
    app.create_initial_admin_stdin()
    with m.db() as c: assert app.PH.verify(c.execute('SELECT password FROM admin').fetchone()[0],'  sample-TEST-123!  ')

@pytest.mark.parametrize('raw',[b'short\n',b'valid-password-123\nextra',b'valid-password-123',b'\xff'*14+b'\n',b'x'*1025+b'\n'])
def test_invalid_pipe_rejected(client,monkeypatch,raw):
    monkeypatch.setattr(sys,'stdin',SimpleNamespace(buffer=io.BytesIO(raw)))
    with pytest.raises(SystemExit): app.create_initial_admin_stdin()

def test_interactive_cli_retries(client):
    with patch.object(app.getpass,'getpass',side_effect=['short','valid-test-password','wrong','valid-test-password','valid-test-password']): app.create_admin()
    with m.db() as c: assert app.PH.verify(c.execute('SELECT password FROM admin').fetchone()[0],'valid-test-password')

def test_state_and_scope_guards():
    s=(ROOT/'install.sh').read_text()
    assert s.index('collect_admin_password\n# Use') < s.index('install -d -m 0700 "$DEST"') < s.index('docker compose up -d --wait agent')
    assert 'create-initial-admin-stdin' in s and 'write_state addon' in s and 'write_state complete' in s
    assert '[[ $SRC == "$DEST"' in s and 'No resumable installation' in s
    assert 'rm -f -- "$STATE"' in s
    assert 'systemctl is-failed --quiet "$unit"' in (ROOT/'scripts/pihole.sh').read_text()
    un=(ROOT/'scripts/uninstall.sh').read_text()
    assert 'REMOVE-NETWORLD-VPN' in un and 'label=com.docker.compose.project=networld-vpn' in un
    assert 'system prune' not in un
    assert json.loads((ROOT/'upgrade-compatibility.json').read_text())['revision_transitions']=={'R2':['R1']}

def audit_fixture(tmp_path, fail_gate=False, fail_always=False):
    scripts=tmp_path/'scripts'; scripts.mkdir(); bin=tmp_path/'bin'; bin.mkdir()
    (scripts/'pihole-audit.sh').write_text((ROOT/'scripts/pihole-audit.sh').read_text())
    ref='ghcr.io/networldcu/networld-vpn-pihole@sha256:'+'a'*64
    (scripts/'pihole-manifests.py').write_text(f'print("amd64={ref}\\narm64={ref}")')
    (scripts/'pihole-ref.py').write_text(f'print("{ref}")')
    (scripts/'pihole-evidence.py').write_text('pass')
    (scripts/'security-gate.py').write_text('import sys; sys.exit('+str(int(fail_gate))+')')
    for name,body in {'sleep':'exit 0','trivy':'''n=$(cat "$COUNT" 2>/dev/null || echo 0); n=$((n+1)); echo "$n" > "$COUNT"
while [[ $# -gt 0 ]]; do if [[ $1 == --output ]]; then out=$2; shift; fi; shift; done
if [[ $FAIL_ALWAYS == yes || $n == 1 ]]; then exit 1; fi
printf '{}\\n' > "$out"'''}.items():
        p=bin/name;p.write_text('#!/bin/bash\n'+body+'\n');p.chmod(0o755)
    count=tmp_path/'count'; env={**os.environ,'PATH':str(bin)+':'+os.environ['PATH'],'COUNT':str(count),'FAIL_ALWAYS':'yes' if fail_always else 'no'}
    r=subprocess.run(['bash',str(scripts/'pihole-audit.sh'),str(tmp_path/'report')],env=env,capture_output=True,text=True,timeout=20)
    return r,int(count.read_text())

def test_scan_retries_then_both_architectures(tmp_path):
    r,n=audit_fixture(tmp_path)
    assert r.returncode==0 and n==5 and 'Pi-hole image audit passed' in r.stdout

def test_gate_failure_never_retried_or_bypassed(tmp_path):
    r,n=audit_fixture(tmp_path,fail_gate=True)
    assert r.returncode!=0 and n==2 and 'Pi-hole image audit passed' not in r.stdout

def test_scanner_exhausted_fails_closed(tmp_path):
    r,n=audit_fixture(tmp_path,fail_always=True)
    assert r.returncode!=0 and n==3 and 'Pi-hole image audit passed' not in r.stdout


def installer_fixture(tmp_path, addon='yes'):
    # Redirect *only* the fixed host paths and root prerequisite of the tested copy.
    # The rest of the installer, including phase transitions, executes unchanged.
    src=tmp_path/'kit'; src.mkdir(); scripts=src/'scripts'; scripts.mkdir()
    dest=tmp_path/'deployment'; bin=tmp_path/'bin'; bin.mkdir()
    fakeos=tmp_path/'os-release'; fakeos.write_text('ID=ubuntu\nVERSION_ID=24.04\n')
    s=(ROOT/'install.sh').read_text().replace('DEST=/opt/networld-vpn',f'DEST={dest}').replace('. /etc/os-release',f'. {fakeos}').replace('[[ $EUID == 0 ]]','true').replace('== 0:600',f'== {os.getuid()}:600').replace('/run/lock/networld-vpn-install.lock',str(tmp_path/'install.lock')).replace('install -d -m 0750 -o root -g 10001 /var/lib/networld-vpn/exports',f'install -d -m 0750 {tmp_path}/exports')
    (src/'install.sh').write_text(s); (src/'VERSION').write_text('0.7.0-beta.5\n'); (src/'REVISION').write_text('R1\n'); (src/'docker-compose.yml').write_text('mock')
    (scripts/'normalize-host-code.py').write_text('import sys; print("normalize host code fixture")')
    (scripts/'install-credentials.sh').write_text((ROOT/'scripts/install-credentials.sh').read_text())
    (scripts/'install-wizard.sh').write_text('''collect_install_settings() {
PANEL_DOMAIN=vpn.example.org; VPN_ENDPOINT=$PANEL_DOMAIN; VPN_PORT=51820; VPN_NETWORK=10.66.66.0/24; VPN_DNS=1.1.1.1; DEFAULT_LANG=es; PANEL_LOCAL_PORT=18080; PANEL_HTTPS_PORT=8443; PROXY=local; PANEL_ALLOWED_CIDRS='0.0.0.0/0 ::/0'; INSTALL_PIHOLE='''+addon+'''; PIHOLE_PRIVATE=no; PIHOLE_CONTROL=no;
}''')
    for name,body in {'ensure-compose.sh':':','host-zone.sh':'echo UTC','prepare-images.sh':'echo prepare >> "$TRACE"; [[ ! -e $FAIL_CORE ]]','export-ca.sh':':','verify.sh':':','pihole.sh':'''echo "pihole:$1" >> "$TRACE"
if [[ $1 == enable ]]; then
  [[ ! -e $FAIL_ADDON ]] || exit 1
  sed -i 's/^COMPOSE_FILE=.*/&:compose.pihole.yml/' .env
fi'''
    }.items():
        (scripts/name).write_text(body)
    # commands that cannot be used on the test host are replaced with stubs.
    for name,body in {'modprobe':':','ss':':','ip':':','curl':':','gpg':':','openssl':':','docker':'''echo "docker:$*" >> "$TRACE"
case "$*" in *create-initial-admin-stdin*) IFS= read -r p; [[ $p == 'valid-test-password' ]] || exit 1; echo admin >> "$TRACE";; esac'''}.items():
        f=bin/name;f.write_text('#!/bin/bash\n'+body+'\n');f.chmod(0o755)
    env={**os.environ,'PATH':str(bin)+':'+os.environ['PATH'],'TRACE':str(tmp_path/'trace'),'FAIL_CORE':str(tmp_path/'fail-core'),'FAIL_ADDON':str(tmp_path/'fail-addon')}
    def run(path, lines, resume=False):
        return subprocess.run(['bash',str(path/'install.sh')]+(['--resume'] if resume else []),env=env,input='\n'.join(lines)+'\n',text=True,capture_output=True,timeout=15)
    return src,dest,env,run


def test_install_password_eof_prevents_deployment(tmp_path):
    src,dest,env,run=installer_fixture(tmp_path)
    r=run(src,['valid-test-password','wrong'])
    assert r.returncode!=0 and not dest.exists()
    assert 'prepare' not in pathlib.Path(env['TRACE']).read_text()


def test_resume_core_and_addon_without_recreating_admin(tmp_path):
    src,dest,env,run=installer_fixture(tmp_path)
    pathlib.Path(env['FAIL_CORE']).touch(); pathlib.Path(env['FAIL_ADDON']).touch()
    r=run(src,['valid-test-password','valid-test-password'])
    assert r.returncode!=0,r.stdout+r.stderr
    assert (dest/'.install-pending').read_text().splitlines()[0]=='core'
    pathlib.Path(env['FAIL_CORE']).unlink()
    r=run(dest,['RESUME','valid-test-password','valid-test-password'],True)
    assert r.returncode!=0,r.stdout+r.stderr
    assert (dest/'.install-pending').read_text().splitlines()[0]=='addon'
    pathlib.Path(env['FAIL_ADDON']).unlink()
    r=run(dest,['RESUME'],True)
    assert r.returncode==0,r.stdout+r.stderr
    assert not (dest/'.install-pending').exists()
    trace=pathlib.Path(env['TRACE']).read_text(); assert trace.splitlines().count('admin')==1
    assert trace.splitlines().count('pihole:enable')==2
    assert 'valid-test-password' not in trace+r.stdout+r.stderr
    assert run(dest,['RESUME'],True).returncode!=0
