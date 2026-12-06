import json,os,subprocess,pathlib
ROOT=pathlib.Path(__file__).resolve().parents[1]

def setup(tmp_path):
    (tmp_path/'VERSION').write_text('0.6.0-beta.7\n')
    (tmp_path/'.env').write_text('PANEL_DOMAIN=example.org\nNWV_AGENT_IMAGE=old\nNWV_PANEL_IMAGE=old\n')
    fake=tmp_path/'docker'; fake.write_text('#!/bin/sh\nprintf "%s\\n" "$*" >> "$DOCKER_TEST_LOG"\n'); fake.chmod(0o755)
    env={**os.environ,'PATH':str(tmp_path)+':'+os.environ['PATH'],'DOCKER_TEST_LOG':str(tmp_path/'log')}
    return env

def run(tmp_path,env):
    return subprocess.run(['bash',str(ROOT/'scripts/prepare-images.sh')],cwd=tmp_path,env=env,capture_output=True,text=True)

def test_source_build(tmp_path):
    env=setup(tmp_path); assert run(tmp_path,env).returncode==0
    assert (tmp_path/'log').read_text()=='compose build --pull --no-cache\n'
    assert (tmp_path/'.env').read_text()=='PANEL_DOMAIN=example.org\n'

def test_digest_release_no_build(tmp_path):
    env=setup(tmp_path); env['NWV_RELEASE_REQUIRED']='1'
    refs={s:'ghcr.io/networldcu/networld-vpn-'+s+'@sha256:'+({'agent':'a','panel':'b','caddy':'c'}[s])*64 for s in ('agent','panel','caddy')}
    (tmp_path/'release-images.json').write_text(json.dumps({'version':'0.6.0-beta.7','repository':'networldcu/networld-vpn','images':refs}))
    assert run(tmp_path,env).returncode==0
    assert (tmp_path/'log').read_text()=='pull '+refs['agent']+'\npull '+refs['panel']+'\npull '+refs['caddy']+'\n'
    assert 'NWV_PANEL_IMAGE='+refs['panel'] in (tmp_path/'.env').read_text()

def test_manifest_required_and_invalid(tmp_path):
    env=setup(tmp_path); env['NWV_RELEASE_REQUIRED']='1'
    assert run(tmp_path,env).returncode!=0
    (tmp_path/'release-images.json').write_text('{}')
    assert run(tmp_path,env).returncode!=0
    assert not (tmp_path/'log').exists()
    assert 'NWV_AGENT_IMAGE=old' in (tmp_path/'.env').read_text()
