"""R2: identity rendering, revision transition and isolated uninstaller regression."""
import importlib.util, os, subprocess
from pathlib import Path
import pytest
from unittest.mock import patch
from test_panel import app, client, login
ROOT = Path(__file__).resolve().parents[1]

def test_identity_views(client):
    v, r = [(ROOT / n).read_text().strip() for n in ('VERSION', 'REVISION')]
    assert (app.VERSION, app.REVISION) == (v, r)
    for url in ('/login','/portal'):
        assert f'{v} · {r}' in client.get(url).text
    login(client)
    for url in ('/', '/updates'):
        assert f'{v} · {r}' in client.get(url).text
    with patch.object(app, 'call', return_value={}), patch.object(app.monitor, 'certificate', return_value={'ok':False}):
        assert f'{v} · {r}' in client.get('/diagnostics').text

def test_identity_image_and_ci_contract():
    assert 'COPY VERSION REVISION ./' in (ROOT/'panel/Dockerfile').read_text()
    ignore = (ROOT/'panel/Dockerfile.dockerignore').read_text()
    assert ignore.startswith('**\n') and '!VERSION\n!REVISION\n' in ignore and '!.env' not in ignore
    assert 'dockerfile: panel/Dockerfile' in (ROOT/'docker-compose.yml').read_text()
    assert '-f panel/Dockerfile .' in (ROOT/'.github/workflows/security.yml').read_text()
    assert 'app.VERSION,app.REVISION' in (ROOT/'scripts/verify.sh').read_text()

def test_revision_upgrade_path():
    spec=importlib.util.spec_from_file_location('upgrade075r2',ROOT/'scripts/upgrade-path.py'); m=importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    v='0.7.0-beta.5';p=ROOT/'tests/fixtures/upgrade-075.json'
    for source in ('R1','initial'): m.validate(p,v,v,'R2',source)
    for source in ('R2','R4','garbage',None):
        with pytest.raises(ValueError): m.validate(p,v,v,'R2',source)

@pytest.mark.parametrize('mode',['empty','socket','timer','failure'])
def test_uninstall_empty_lists_and_scope(tmp_path,mode):
    bin=tmp_path/'bin';bin.mkdir(); sysdir=tmp_path/'systemd';sysdir.mkdir(); home=tmp_path/'home';home.mkdir()
    dest=tmp_path/'opt'; dest.mkdir(); var=tmp_path/'var'; var.mkdir(); etc=tmp_path/'etc';etc.mkdir()
    trace=tmp_path/'trace'; trace.touch(); state=tmp_path/'resources';state.write_text('container\nvolume\nnetwork\n')
    s=(ROOT/'scripts/uninstall.sh').read_text()
    for a,b in {'[[ $EUID == 0 ]]':'true','/run/lock/networld-vpn-install.lock':str(tmp_path/'install.lock'),'/run/lock/networld-vpn-maintenance.lock':str(tmp_path/'maint.lock'),'/root/networld-vpn-retired-XXXXXXXX':str(home/'retired-XXXXXXXX'),'/etc/systemd/system':str(sysdir),'cd /root':f'cd {home}','/opt/networld-vpn /var/lib/networld-vpn /etc/networld-vpn':f'{dest} {var} {etc}'}.items(): s=s.replace(a,b)
    script=tmp_path/'uninstall.sh';script.write_text(s)
    for n,body in {'systemctl':'''echo "systemctl:$*" >> "$TRACE"
case "$1" in
list-unit-files) [[ $MODE != failure ]] || exit 7
  if [[ $* == *--type=socket* && $MODE == socket ]]; then echo 'networld-vpn-control.socket enabled'; fi
  if [[ $* == *--type=timer* && $MODE == timer ]]; then echo 'networld-vpn-backup.timer enabled'; fi
  echo 'unrelated.service enabled';;
list-units) echo 'unrelated.service loaded active running';;
esac
exit 0''','docker':'''echo "docker:$*" >> "$TRACE"
case "$1 $2" in
'container ls'|'volume ls'|'network ls') if [[ $* == *-q* || $* == *-aq* ]]; then grep -x "$1" "$STATE" || true; fi;;
'container rm'|'volume rm'|'network rm') sed -i "/^$1$/d" "$STATE";;
esac
exit 0'''}.items():
        p=bin/n;p.write_text('#!/bin/bash\n'+body+'\n');p.chmod(0o755)
    env={**os.environ,'PATH':str(bin)+':'+os.environ['PATH'],'TRACE':str(trace),'STATE':str(state),'MODE':mode}
    result=subprocess.run(['bash',str(script)],input='REMOVE-NETWORLD-VPN\n',env=env,text=True,capture_output=True,timeout=15)
    log=trace.read_text()
    assert 'disable --now unrelated' not in log and 'stop unrelated' not in log
    if mode=='failure':
        assert result.returncode!=0 and dest.exists() and 'container rm' not in log
    else:
        assert result.returncode==0,result.stdout+result.stderr
        assert 'Uninstallation complete' in result.stdout and not dest.exists() and not state.read_text()
        assert 'docker:container rm -f container' in log
        if mode in ('socket','timer'): assert 'disable --now networld-vpn-' in log

def test_confirmation_contexts_and_tokens():
    s=(ROOT/'scripts/pihole.sh').read_text(); h=(ROOT/'scripts/pihole-https.sh').read_text()
    assert 'La imagen de la distribución oficial ha superado las comprobaciones locales.' in s and 'type ENABLE:' in s
    assert 'No Docker socket mount or public port' in s and 'type CONTROL:' in s
    assert '"$domain" "$server"' in h and 'No public port is opened' in h and 'type HTTPS:' in h
