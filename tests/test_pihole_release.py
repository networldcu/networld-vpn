"""Official manifest and evidence validation, with synthetic fixtures."""
import json, pathlib, shutil, subprocess, os
import pytest
from test_security067_r2 import module, G, POLICY
import datetime as dt
ROOT=pathlib.Path(__file__).resolve().parents[1]
REF=module('pihole-ref'); E=module('pihole-evidence')
INDEX='sha256:'+'a'*64

def manifest(root):
    return {'repository':'networldcu/networld-vpn','version':(root/'VERSION').read_text().strip(),'images':{'pihole':REF.PROD+'@'+INDEX}}

def test_official_manifest(tmp_path):
    (tmp_path/'VERSION').write_text((ROOT/'VERSION').read_text()); p=tmp_path/'release-images.json'; p.write_text(json.dumps(manifest(tmp_path))); assert REF.resolve(tmp_path)==REF.PROD+'@'+INDEX
    p.unlink()
    with pytest.raises(OSError): REF.resolve(tmp_path)

@pytest.mark.parametrize('field,value',[('version','1.0.0'),('repository','example/other'),('images',{}),('images',{'pihole':REF.PROD+':latest'}),('images',{'pihole':'ghcr.io/example/other@'+INDEX}),('images',{'pihole':REF.PROD+'@sha256:bad'})])
def test_invalid_official_manifest(tmp_path,field,value):
    (tmp_path/'VERSION').write_text((ROOT/'VERSION').read_text()); m=manifest(tmp_path);m[field]=value;(tmp_path/'release-images.json').write_text(json.dumps(m))
    with pytest.raises((ValueError,KeyError)):REF.resolve(tmp_path)

@pytest.mark.parametrize('mode',['ok','wrong-target','wrong-arch','wrong-branch','wrong-os','empty-sbom','vuln'])
def test_public_evidence(mode):
    target=REF.PROD+'@'+INDEX
    report={'SchemaVersion':2,'ArtifactType':'container_image','ArtifactName':target,'Metadata':{'OS':{'Family':'alpine','Name':'3.24.1'},'ImageConfig':{'architecture':'arm64','os':'linux'}},'Results':[{'Class':'os-pkgs','Type':'alpine','Vulnerabilities':[]}]}
    sbom={'bomFormat':'CycloneDX','components':[{'name':'busybox'}]}
    if mode=='wrong-target':report['ArtifactName']='other'
    elif mode=='wrong-arch':report['Metadata']['ImageConfig']['architecture']='amd64'
    elif mode=='wrong-branch':report['Metadata']['OS']['Name']='3.23.0'
    elif mode=='wrong-os':report['Metadata']['ImageConfig']['os']='windows'
    elif mode=='empty-sbom':sbom['components']=[]
    elif mode=='vuln':report['Results'][0]['Vulnerabilities']=[{'Severity':'HIGH','VulnerabilityID':'CVE-example','PkgName':'busybox','InstalledVersion':'1','FixedVersion':'2'}]
    if mode in ('wrong-target','wrong-arch','wrong-branch','wrong-os'):
        with pytest.raises(ValueError): E.check_report(report,target,'arm64')
    elif mode=='empty-sbom':
        with pytest.raises(ValueError): E.check_sbom(sbom)
    else:
        E.check_report(report,target,'arm64'); E.check_sbom(sbom)
        decision=G.evaluate(report,POLICY,'pihole','arm64',(ROOT/'VERSION').read_text().strip(),dt.date(2026,12,6))
        assert bool(decision['blocked'])==(mode=='vuln') and not decision['temporary_exceptions']

def test_package_and_release_contract():
    expected={'libxml2':'2.13.9-r5','busybox':'1.37.0-r32','busybox-binsh':'1.37.0-r32','ssl_client':'1.37.0-r32','libcrypto3':'3.5.10-r0','libssl3':'3.5.10-r0'}
    docker=(ROOT/'pihole/Dockerfile').read_text();verify=(ROOT/'pihole/verify-packages.sh').read_text();release=(ROOT/'.github/workflows/release.yml').read_text()
    for pkg,ver in expected.items():assert f'{pkg}>={ver}' in docker and f'{pkg}:{ver}' in verify
    assert 'no-cache:' in release and 'Verify Pi-hole arm64 packages' in release
    assert 'no-cache: true' in release

@pytest.mark.parametrize('phase,addon,expected',[('addon',False,True),('core',False,False),('private',False,False),('addon',True,False)])
def test_pending_upgrade_preflight(tmp_path,phase,addon,expected):
    # Run actual preflight with redirected paths and synthetic Docker inventory;
    # abort at confirmation so no migration or host changes occur.
    src=tmp_path/'src';src.mkdir();dest=tmp_path/'dest';dest.mkdir();bin=tmp_path/'bin';bin.mkdir()
    for name in ('VERSION','REVISION','upgrade-compatibility.json'):shutil.copy(ROOT/name,src/name)
    (src/'VERSION').write_text('0.7.0-beta.5\n'); (src/'REVISION').write_text('R4\n'); shutil.copy(ROOT/'tests/fixtures/upgrade-075.json',src/'upgrade-compatibility.json')
    shutil.copytree(ROOT/'scripts',src/'scripts');shutil.copytree(ROOT/'pihole',src/'pihole');(src/'release-images.json').write_text(json.dumps(manifest(src)))
    (dest/'VERSION').write_text('0.7.0-beta.5\n');(dest/'REVISION').write_text('R2\n');(dest/'.env').write_text('COMPOSE_FILE=docker-compose.yml'+(':compose.pihole.yml' if addon else '')+'\n');state=dest/'.install-pending';state.write_text(phase+'\nyes\nyes\nyes\n');state.chmod(0o600)
    script=(ROOT/'upgrade.sh').read_text().replace('DEST=/opt/networld-vpn',f'DEST={dest}').replace('[[ $EUID == 0 ]]','true').replace('$EUID == 0 && ','').replace('== 0:600',f'== {os.getuid()}:600').replace('/run/lock/networld-vpn-install.lock',str(tmp_path/'install.lock')).replace('/run/lock/networld-vpn-maintenance.lock',str(tmp_path/'maint.lock'))
    # Isolate the existing migration preflight test from release authentication;
    # actual signature/tree verification is covered by test_beta14_signed_distribution.py.
    (src/'bootstrap.sh').write_text('#!/bin/bash\n[[ $1 == --verify-tree ]]\n')
    (src/'upgrade.sh').write_text(script);docker=bin/'docker';docker.write_text('#!/bin/bash\ncase "$*" in *"compose ps --status running -q "*) echo id;; esac\nexit 0\n');docker.chmod(0o755)
    systemctl=bin/'systemctl';systemctl.write_text('#!/bin/bash\nexit 3\n');systemctl.chmod(0o755)
    env={**os.environ,'PATH':str(bin)+':'+os.environ['PATH'],'NWV_RELEASE_BUNDLE':str(tmp_path)};result=subprocess.run(['bash',str(src/'upgrade.sh'),'--revision'],input='CANCEL\n',capture_output=True,text=True,env=env,timeout=10)
    assert result.returncode!=0
    assert ('Pending Pi-hole phase will be preserved' in result.stdout)==expected
    assert state.read_text().startswith(phase) and (dest/'REVISION').read_text().strip()=='R2'
    assert ('Upgrade: type UPGRADE' in result.stderr or 'Code, images and data' in result.stdout)==expected
    assert 'cp -p .install-pending "$STAGE/.install-pending"' in script
