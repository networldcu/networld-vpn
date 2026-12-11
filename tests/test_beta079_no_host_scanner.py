"""Official Pi-hole image consumption, with no host vulnerability scanner."""
import json, os, pathlib, shutil, subprocess
import pytest
ROOT=pathlib.Path(__file__).resolve().parents[1]
REF='ghcr.io/networldcu/networld-vpn-pihole@sha256:'+'a'*64

@pytest.mark.parametrize('mode,commands',[('ok',2),('missing',0),('wrong',0),('tag',0),('pull-fails',1),('floor-fails',2),('changed',2)])
def test_pihole_prepare(tmp_path,mode,commands):
    scripts=tmp_path/'scripts';scripts.mkdir();pihole=tmp_path/'pihole';pihole.mkdir();bin=tmp_path/'bin';bin.mkdir()
    for name in ['pihole-prepare.sh','pihole-ref.py']:shutil.copy(ROOT/'scripts'/name,scripts/name)
    shutil.copy(ROOT/'pihole/verify-packages.sh',pihole/'verify-packages.sh')
    version=(ROOT/'VERSION').read_text();(tmp_path/'VERSION').write_text(version)
    manifest={'repository':'networldcu/networld-vpn','version':version.strip(),'images':{'pihole':REF}}
    if mode=='wrong':manifest['repository']='wrong/repo'
    if mode=='tag':manifest['images']['pihole']=REF.split('@')[0]+':latest'
    if mode!='missing':(tmp_path/'release-images.json').write_text(json.dumps(manifest))
    trace=tmp_path/'trace';docker=bin/'docker';docker.write_text('''#!/bin/bash
printf '%s\\n' "$*" >> "$TRACE"
if [[ $1 == pull && $MODE == pull-fails ]]; then exit 1; fi
if [[ $1 == run ]]; then
  if [[ $MODE == floor-fails ]]; then exit 1; fi
  if [[ $MODE == changed ]]; then rm "$MANIFEST"; fi
  cat >/dev/null
fi
''');docker.chmod(0o755)
    for forbidden in ('trivy','apt-get','apt-cache','gpg'):
        f=bin/forbidden;f.write_text('#!/bin/bash\necho forbidden >> "$TRACE"; exit 99\n');f.chmod(0o755)
    env={**os.environ,'PATH':str(bin)+':'+os.environ['PATH'],'TRACE':str(trace),'MODE':mode,'MANIFEST':str(tmp_path/'release-images.json')}
    r=subprocess.run(['bash',str(scripts/'pihole-prepare.sh'),REF],env=env,capture_output=True,text=True,timeout=10)
    assert (r.returncode==0)==(mode=='ok'),r.stdout+r.stderr
    log=trace.read_text().splitlines() if trace.exists() else []
    assert len(log)==commands and 'forbidden' not in log
    if commands:assert log[0]=='pull '+REF
    if commands==2:assert log[1]=='run --rm -i --network none --entrypoint /bin/sh '+REF+' -s'

def test_host_no_scanner_and_ci_intact():
    for name in ('pihole-audit.sh','ensure-addon-deps.sh','pihole-manifests.py'):
        assert not (ROOT/'scripts'/name).exists()
    for name in ('install.sh','upgrade.sh','scripts/pihole.sh','scripts/pihole-prepare.sh','scripts/uninstall.sh'):
        s=(ROOT/name).read_text().lower();assert not any(x in s for x in ('trivy','pihole-audit.sh','ensure-addon-deps.sh'))
    install=(ROOT/'scripts/pihole.sh').read_text();upgrade=(ROOT/'upgrade.sh').read_text()
    assert install.index('scripts/pihole-prepare.sh') < install.index('type ENABLE:') < install.index('mv "$tmp" .env')
    assert upgrade.index('scripts/pihole-prepare.sh') < upgrade.index('docker compose stop panel')
    attrs=(ROOT/'.gitattributes').read_text()
    for name in ('security-gate.py','security-manifests.py','pihole-evidence.py'):
        assert f'/scripts/{name} export-ignore' in attrs
    for name in ('release.yml','security.yml','pihole-audit.yml'):
        s=(ROOT/'.github/workflows'/name).read_text();assert 'aquasecurity/trivy-action@' in s and 'scripts/security-gate.py' in s
