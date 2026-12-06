"""R4 regressions for both GitHub failures; real OCI validation remains in CI."""
from pathlib import Path
import os
import subprocess
import pytest
from test_security067_r2 import module

ROOT=Path(__file__).resolve().parents[1]
PACKAGES={'busybox':'1.37.0-r32','busybox-binsh':'1.37.0-r32','ssl_client':'1.37.0-r32','libcrypto3':'3.5.10-r0','libssl3':'3.5.10-r0'}

def test_caddy_runtime_package_policy():
    docker=(ROOT/'caddy/Dockerfile').read_text()
    verify=(ROOT/'caddy/verify-packages.sh').read_text()
    for package,version in PACKAGES.items():
        assert f'{package}>={version}' in docker
        assert f'{package}:{version}' in verify
    assert 'sh /usr/local/bin/nwv-check-caddy-packages' in docker
    assert 'apk add --no-cache' in docker
    assert 'Verify Caddy arm64 packages' in (ROOT/'.github/workflows/release.yml').read_text()

@pytest.mark.parametrize('mode',['good','old','missing','wrong-branch'])
def test_caddy_inventory_verifier(tmp_path,mode):
    version=tmp_path/'alpine-release';version.write_text('3.23.4\n' if mode=='wrong-branch' else '3.24.4\n')
    script=tmp_path/'verify.sh';script.write_text((ROOT/'caddy/verify-packages.sh').read_text().replace('/etc/alpine-release',str(version)))
    mock=tmp_path/'apk';mock.write_text('''#!/usr/bin/env python3
import os,sys
args=sys.argv[1:]; packages={"busybox":"1.37.0-r32","busybox-binsh":"1.37.0-r32","ssl_client":"1.37.0-r32","libcrypto3":"3.5.10-r0","libssl3":"3.5.10-r0"}
mode=os.environ["FIXTURE"]
if "list" in args:
    pkg=args[-1]
    if mode=="missing" and pkg=="libssl3": sys.exit(0)
    ver="3.5.9-r2" if mode=="old" and pkg=="libssl3" else packages[pkg]
    print(f"{pkg}-{ver} x86_64 {{}} (installed)")
else:
    assert "version" in args and "-t" in args
    print("=" if args[-2]==args[-1] else "<")
''');mock.chmod(0o755)
    r=subprocess.run(['sh',str(script)],env={**os.environ,'PATH':str(tmp_path)+':'+os.environ['PATH'],'FIXTURE':mode},capture_output=True,text=True,timeout=10)
    assert (r.returncode==0)==(mode=='good'), r.stdout+r.stderr

def test_r4_transition_and_independent_ci():
    m=module('upgrade-path');path=ROOT/'tests/fixtures/upgrade-075.json';v='0.7.0-beta.5'
    for rev in ('initial','R1','R2','R3'):m.validate(path,v,v,'R4',rev)
    for rev in ('R4','R5',None):
        with pytest.raises(ValueError):m.validate(path,v,v,'R4',rev)
    workflow=(ROOT/'.github/workflows/test.yml').read_text()
    assert '\n  docker:\n' in workflow and '\n  browser:\n' in workflow
    assert 'tests/docker-smoke.sh' in workflow and 'tests/browser-r2.py' in workflow
    assert 'test_live_database_owner_identity' in workflow
    assert 'needs:' not in workflow
