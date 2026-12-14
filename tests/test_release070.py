from pathlib import Path
import json, datetime as dt, importlib.util, os, subprocess
import pytest
from unittest.mock import patch
from test_panel import client,login,app
ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('candidate',ROOT/'scripts/release-candidate.py'); C=importlib.util.module_from_spec(spec); spec.loader.exec_module(C)
V=(ROOT/'VERSION').read_text().strip(); RC='0.7.0-rc.1'; SHA='a'*40; RUN='42'; INDEX='sha256:'+'a'*64
CHILDREN={'amd64':'sha256:'+'b'*64,'arm64':'sha256:'+'c'*64}

def test_rc_semver_and_channels():
    from test_releases05 import release
    r=app.releases
    assert r.version_key('0.7.0-beta.99')<r.version_key(RC)<r.version_key('0.7.0-rc.2')<r.version_key('0.7.0')
    assert r.version_key('0.7.0-rc.0') is None
    data=[release(V),release(RC),release('0.7.0-rc.10')]
    assert r.select_release(data,'0.6.0-beta.7','beta')['version']=='0.7.0-rc.10'
    assert r.select_release(data,'0.6.0-beta.7','stable') is None
    manifest=json.loads((ROOT/'upgrade-compatibility.json').read_text())
    assert r.compatibility('NWV_UPGRADE_COMPATIBILITY: '+json.dumps(manifest),V,'0.6.0-beta.7') is True

def test_copy_and_notes_are_escaped(client):
    t=login(client)
    result={'version':V,'url':'https://github.com/networldcu/networld-vpn/releases/tag/v'+V,'compatible':True,'notes':'<script>alert(1)</script>'}
    with patch.object(app.releases,'check',return_value=result):
        res=client.post('/updates',data={'csrf':t,'channel':'beta'})
        assert res.status_code==200 and 'Verificar e instalar desde consola' in res.text and 'sudo bash' not in res.text
        assert '&lt;script&gt;alert(1)&lt;/script&gt;' in res.text and '<script>alert(1)</script>' not in res.text
        assert '/blob/v'+V+'/docs/ACTUALIZACION.md' in res.text

def test_rc_never_inherits_beta_exceptions():
    from test_security067_r2 import run
    assert len(run(version=RC)['blocked'])==1

def fixture_reports(tmp_path):
    for svc in C.SERVICES:
        base=tmp_path/f'audit-{svc}';base.mkdir()
        rec={'service':svc,'digest':INDEX,'commit':SHA,'version':V,'run_id':RUN,'platforms':CHILDREN}
        (base/'candidate.json').write_text(json.dumps(rec))
        for arch,child in CHILDREN.items():
            report={'SchemaVersion':2,'ArtifactType':'container_image','ArtifactName':C.image(svc,child),'Metadata':{'OS':{'Family':'debian' if svc in ('agent','panel') else 'alpine','Name':'13.8'},'ImageConfig':{'architecture':arch,'os':'linux'}},'Results':[{'Class':'os-pkgs','Type':'debian' if svc in ('agent','panel') else 'alpine','Vulnerabilities':[]}]}
            (base/f'final-{svc}-{arch}.json').write_text(json.dumps(report));(base/f'policy-{svc}-{arch}.json').write_text('{}');(base/f'sbom-{svc}-{arch}.json').write_text(json.dumps({'bomFormat':'CycloneDX','components':[{'name':'test'}]}))
    return tmp_path

def test_same_run_final_evidence(tmp_path):
    d=fixture_reports(tmp_path); resolve=lambda s,i:CHILDREN
    assert C.validate(d,SHA,V,RUN,resolve=resolve)=={s:C.image(s,INDEX) for s in C.SERVICES}
    with pytest.raises(ValueError,match='wrong source or run'): C.validate(d,SHA,V,'43',resolve=resolve)
    with pytest.raises(ValueError,match='platform mismatch'): C.validate(d,SHA,V,RUN,resolve=lambda s,i:{'amd64':CHILDREN['amd64']})
    (d/'audit-caddy'/'sbom-caddy-arm64.json').unlink()
    with pytest.raises(OSError): C.validate(d,SHA,V,RUN,resolve=resolve)

def test_scan_reference_and_vulnerability_fail_closed(tmp_path):
    d=fixture_reports(tmp_path); p=d/'audit-agent'/'final-agent-arm64.json'; report=json.loads(p.read_text());report['ArtifactName']='wrong';p.write_text(json.dumps(report))
    with pytest.raises(ValueError,match='scan target mismatch'): C.validate(d,SHA,V,RUN,resolve=lambda s,i:CHILDREN)
    report['ArtifactName']=C.image('agent',CHILDREN['arm64']);report['Results'][0]['Vulnerabilities']=[{'Severity':'HIGH','VulnerabilityID':'CVE-test','PkgName':'test','InstalledVersion':'1','FixedVersion':'2'}];p.write_text(json.dumps(report))
    with pytest.raises(ValueError,match='blocked findings'): C.validate(d,SHA,V,RUN,resolve=lambda s,i:CHILDREN)

def test_promotion_retries_without_replacing_other_digest(tmp_path):
    manifest=tmp_path/'manifest.json';manifest.write_text(json.dumps({'repository':'networldcu/networld-vpn','version':V,'images':{s:C.image(s,INDEX) for s in C.SERVICES}}))
    docker=tmp_path/'docker';docker.write_text('''#!/bin/bash
set -eu
case "$3" in
inspect) ref=$4; if [[ -f "$STATE/${ref##*/}" ]]; then cat "$STATE/${ref##*/}"; else echo 'manifest unknown' >&2; exit 1; fi;;
create) ref=$5; src=$6; printf 'Name: %s\\nDigest: %s\\nPlatform: linux/amd64\\n' "$ref" "${src##*@}" > "$STATE/${ref##*/}"; exit 255;;
*) exit 9;;
esac
''');docker.chmod(0o755)
    state=tmp_path/'state';state.mkdir();env={**os.environ,'PATH':str(tmp_path)+':'+os.environ['PATH'],'STATE':str(state)}
    cmd=['bash',str(ROOT/'scripts/release-promote.sh'),str(manifest),'v'+V]
    assert subprocess.run(cmd,env=env,capture_output=True).returncode==0
    assert subprocess.run(cmd,env=env,capture_output=True).returncode==0
    (state/('networld-vpn-agent:v'+V)).write_text('Digest: sha256:'+'d'*64+'\n')
    assert subprocess.run(cmd,env=env,capture_output=True).returncode!=0

def test_backup_age_and_rc_history(tmp_path):
    import monitor
    (tmp_path/'status.json').write_text(json.dumps({'status':'ok','utc':'2020-01-01T00:00:00Z'}));(tmp_path/'upgrade-history.json').write_text(json.dumps([{'stamp':'20261127T000000Z','source':'0.6.0-beta.7','target':V}]))
    report=monitor.maintenance(tmp_path,tmp_path);assert report['backup_age_hours']>168 and report['history'][0]['target']==V
