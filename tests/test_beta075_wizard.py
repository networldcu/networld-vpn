"""Wizard tests with synthetic host inventory; never starts Docker or changes host."""
import importlib.util
import json
import os
import pathlib
import re
import subprocess
import sys
from unittest.mock import patch
import pytest
from test_panel import client,login,app

ROOT=pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
spec=importlib.util.spec_from_file_location('wizard075',ROOT/'scripts/install-wizard.py')
w=importlib.util.module_from_spec(spec); spec.loader.exec_module(w)


def test_suggestion_checks_sockets_and_docker():
    containers=[{'NetworkSettings':{'Ports':{'443/tcp':[{'HostPort':'8444'}]}}}]
    with patch('preflight.output',side_effect=lambda *a:'LISTEN' if a[-1]=='sport = :8443' else ''):
        assert w.choose_port('tcp',8443,containers)==8445
    for bad in ('0','65536','08443','8443;evil'):
        with pytest.raises(ValueError): w.valid_port(bad)


def fake_host(tmp, occupied='', published='', manifest=False, version='28.5.1'):
    bin=tmp/'bin'; bin.mkdir(); project=tmp/'source'; project.mkdir()
    (project/'VERSION').write_text((ROOT/'VERSION').read_text()); (project/'REVISION').write_text((ROOT/'REVISION').read_text())
    import shutil
    shutil.copytree(ROOT/'pihole',project/'pihole')
    (project/'scripts').symlink_to(ROOT/'scripts',target_is_directory=True)
    if manifest:
        from test_security067_r2 import module
        ref=module('pihole-ref')
        (project/'release-images.json').write_text(json.dumps({'version':(ROOT/'VERSION').read_text().strip(),'repository':'networldcu/networld-vpn','images':{'pihole':ref.PROD+'@sha256:'+'a'*64}}))
    # pihole-ref.py resolves its own real path; copy its source into a real scripts directory for fixtures.
    (project/'scripts').unlink(); (project/'scripts').mkdir()
    for name in ('install-wizard.py','install-wizard.sh','preflight.py','pihole-ref.py'):
        (project/'scripts'/name).write_text((ROOT/'scripts'/name).read_text())
    scripts={
        'ss':'''for p in $OCCUPIED; do [[ "$*" == *"sport = :$p" ]] && { echo LISTEN; exit 0; }; done; exit 0''',
        'ip':'''echo '[]' ''',
        'docker':'''case "$*" in
'ps -q') [[ -z "$PUBLISHED" ]] || echo container; exit 0;;
'container inspect container') printf '[{"NetworkSettings":{"Ports":{"443/tcp":[{"HostPort":"%s"}]}}}]\\n' "$PUBLISHED";;
'network ls -q') exit 0;;
'compose version --short') echo 2.35.1;;
"version --format {{.Server.Version}}") echo "$ENGINE";;
*) echo "Unexpected Docker invocation: $*" >&2; exit 99;; esac''',
    }
    for name,body in scripts.items():
        p=bin/name;p.write_text('#!/bin/bash\n'+body+'\n');p.chmod(0o755)
    env={**os.environ,'PATH':str(bin)+':'+os.environ['PATH'],'OCCUPIED':occupied,'PUBLISHED':published,'ENGINE':version,'SRC':str(project)}
    return env


def wizard(tmp, lines, **kwargs):
    env=fake_host(tmp,**kwargs)
    cmd='set -Eeuo pipefail; source "$SRC/scripts/install-wizard.sh"; collect_install_settings; printf "RESULT=%s|%s|%s|%s|%s|%s\\n" "$PROXY" "$PANEL_HTTPS_PORT" "$VPN_PORT" "$VPN_DNS" "$INSTALL_PIHOLE" "$PANEL_ALLOWED_CIDRS"'
    return subprocess.run(['bash','-c',cmd],input='\n'.join(lines)+'\n',text=True,capture_output=True,env=env,timeout=20)


IDENTITY=['vpn.example.org','','','',''] # domain, endpoint, language, network, UDP


def test_occupied_acme_reprompts_and_suggests_free_port(tmp_path):
    r=wizard(tmp_path,IDENTITY+['n','','caddy','local','8444','','INSTALL'],occupied='80 443 8443',published='8444')
    assert r.returncode==0,r.stdout+r.stderr
    assert 'TCP 80, 443' in r.stdout and 'Caddy ACME requiere' in r.stdout
    assert 'TCP 8444 occupied' in r.stderr
    assert 'RESULT=local|8445|51820|1.1.1.1|no|0.0.0.0/0 ::/0' in r.stdout


def test_public_acme_and_external_dns(tmp_path):
    r=wizard(tmp_path,IDENTITY+['no','9.9.9.9','','INSTALL'])
    assert r.returncode==0,r.stdout+r.stderr
    assert 'RESULT=caddy|443|51820|9.9.9.9|no|' in r.stdout


def test_pihole_selected_before_dns_no_extra_dns_input(tmp_path):
    r=wizard(tmp_path,IDENTITY+['yes','','','local','','INSTALL'],manifest=True)
    assert r.returncode==0,r.stdout+r.stderr
    assert 'Pi-hole: yes | private HTTPS: yes | password control: yes' in r.stdout
    assert 'RESULT=local|8443|51820|1.1.1.1|yes|' in r.stdout


def test_missing_manifest_allows_dns_choice_without_install(tmp_path):
    r=wizard(tmp_path,IDENTITY+['yes','no','9.9.9.9','','INSTALL'])
    assert r.returncode==0,r.stdout+r.stderr
    assert 'No valid Pi-hole manifest' in r.stdout
    assert 'RESULT=caddy|443|51820|9.9.9.9|no|' in r.stdout


def test_summary_edit_network_dns_and_external_proxy(tmp_path):
    r=wizard(tmp_path,IDENTITY+['no','','external','','','3','no','9.9.9.9','2','10.88.88.0/24','51823','INSTALL'],occupied='80 443 18080')
    assert r.returncode==0,r.stdout+r.stderr
    assert 'Proxy backend: 127.0.0.1:18081' in r.stdout
    assert 'VPN: 10.88.88.0/24' in r.stdout
    assert 'RESULT=external|443|51823|9.9.9.9|no|' in r.stdout


def test_cancel_and_eof_fail_without_configuration(tmp_path):
    r=wizard(tmp_path,IDENTITY+['no','','','CANCEL'])
    assert r.returncode!=0 and 'RESULT=' not in r.stdout


def test_new_peer_dns_default_depends_on_addon_without_migration(client,monkeypatch):
    login(client)
    monkeypatch.delenv('NWV_PIHOLE_ENABLED',raising=False)
    assert re.search(r'<option value="default"\s+selected',client.get('/peers/new').text)
    monkeypatch.setenv('NWV_PIHOLE_ENABLED','1')
    assert re.search(r'<option value="pihole"\s+selected',client.get('/peers/new').text)


def test_versions_and_upgrade_manifest():
    v=(ROOT/'VERSION').read_text().strip()
    assert app.VERSION==v
    assert 'NWV_VERSION=$(cat "$SRC/VERSION")' in (ROOT/'install.sh').read_text()
    m=json.loads((ROOT/'upgrade-compatibility.json').read_text())
    assert m['target']==v and '0.7.0-beta.4' in m['sources'] and m['revision_transitions']=={'R2':['R1']} and '0.7.0-beta.5' in m['sources']
