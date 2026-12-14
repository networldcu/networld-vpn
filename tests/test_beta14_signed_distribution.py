"""Offline integration tests. Never use the real signing private key or touch Docker."""
import hashlib, json, os, pathlib, shutil, subprocess, zipfile
import pytest
ROOT=pathlib.Path(__file__).resolve().parents[1]
PIN='0A5F53C6F5BF8F6445E862658404EE9360B5EBAA'
V='0.7.0-beta.14'; N='networld-vpn-'+V

def run(*args,**kw):
    return subprocess.run(args,capture_output=True,text=True,timeout=30,**kw)

@pytest.fixture
def bundle(tmp_path):
    if not shutil.which('gpg'): pytest.skip('GnuPG unavailable')
    home=tmp_path/'signer'; home.mkdir(mode=0o700)
    env={**os.environ,'GNUPGHOME':str(home)}
    def gpg(*args):
        r=run('gpg','--no-options','--batch','--pinentry-mode','loopback','--passphrase','',*args,env=env)
        assert r.returncode==0,r.stderr
        return r.stdout
    gpg('--quick-generate-key','NWV fixture only','ed25519','sign','1d')
    fp=next(l.split(':')[9] for l in gpg('--with-colons','--list-keys').splitlines() if l.startswith('fpr:'))
    b=tmp_path/'bundle'; b.mkdir(); tree=tmp_path/'tree'; tree.mkdir()
    gpg('--output',str(b/'networld-release.gpg'),'--export',fp)
    trusted=tmp_path/'trusted.sh'; trusted.write_text((ROOT/'bootstrap.sh').read_text().replace(PIN,fp))
    for name, data in {'VERSION':V+'\n','REVISION':'R1\n','release-images.json':'{}','bootstrap.sh':trusted.read_text(),'install.sh':'exit 99\n','upgrade.sh':'exit 99\n'}.items(): (tree/name).write_text(data)
    with zipfile.ZipFile(b/(N+'.zip'),'w') as z:
        for p in tree.iterdir(): z.write(p,N+'/'+p.name)
    (b/(N+'.bootstrap.sh')).write_bytes(trusted.read_bytes())
    (b/(N+'.security-report.zip')).write_text('fixture report')
    (b/(N+'.zip.sha256')).write_text(hashlib.sha256((b/(N+'.zip')).read_bytes()).hexdigest()+'  '+N+'.zip\n')
    def sign(extra=None):
        manifest=b/(N+'.signed.sha256'); sig=b/(N+'.signed.sha256.sig')
        if sig.exists(): sig.unlink()
        lines=[hashlib.sha256((b/(N+x)).read_bytes()).hexdigest()+'  '+N+x for x in ('.zip','.zip.sha256','.bootstrap.sh','.security-report.zip')]
        if extra: lines.append(extra)
        manifest.write_text('\n'.join(lines)+'\n')
        gpg('--local-user',fp,'--detach-sign','--output',str(sig),str(manifest))
    sign()
    try: yield b,tree,trusted,sign
    finally: subprocess.run(['gpgconf','--kill','all'],env=env,capture_output=True)

def verify(b,tree,script): return run('bash',str(script),'--verify-tree',V,str(b),str(tree))

def test_real_signature_and_extracted_tree(bundle):
    b,tree,s,_=bundle; r=verify(b,tree,s); assert r.returncode==0,r.stdout+r.stderr
    assert verify(b,tree,ROOT/'bootstrap.sh').returncode!=0 # official pin rejects test key

@pytest.mark.parametrize('ext',['.zip','.zip.sha256','.bootstrap.sh','.security-report.zip','.signed.sha256','.signed.sha256.sig'])
def test_missing_and_tampered_assets(bundle,ext):
    b,tree,s,_=bundle; p=b/(N+ext); original=p.read_bytes(); p.write_bytes(original+b'X')
    # OpenPGP implementations may tolerate trailing bytes on a binary signature;
    # corrupt the packet itself instead of assuming trailing bytes are rejected.
    if ext=='.signed.sha256.sig': p.write_bytes(b'invalid signature')
    assert verify(b,tree,s).returncode!=0
    p.unlink(); assert verify(b,tree,s).returncode!=0

@pytest.mark.parametrize('mode',['modified','extra','missing','symlink'])
def test_tree_tampering(bundle,mode):
    b,tree,s,_=bundle; p=tree/'install.sh'
    if mode=='modified': p.write_text('modified')
    elif mode=='extra': (tree/'extra').write_text('extra')
    elif mode=='missing': p.unlink()
    else: p.unlink(); p.symlink_to(tree/'upgrade.sh')
    assert verify(b,tree,s).returncode!=0

def test_signed_manifest_extra_rejected(bundle):
    b,tree,s,sign=bundle; sign('a'*64+'  ../../unexpected'); assert verify(b,tree,s).returncode!=0

def test_guard_refuses_missing_bundle_and_source_requires_opt_in(tmp_path):
    env={**os.environ}; [env.pop(k,None) for k in ('NWV_RELEASE_BUNDLE','NWV_RELEASE_REQUIRED','NWV_SOURCE_BUILD')]
    cmd=['bash','-c','set -e; source "$1"; nwv_require_release "$2" "$3"','_',str(ROOT/'scripts/require-release.sh'),str(tmp_path),V]
    assert run(*cmd,env=env).returncode!=0
    assert run(*cmd,env={**env,'NWV_SOURCE_BUILD':'1'}).returncode==0
    (tmp_path/'release-images.json').write_text('{}')
    assert run(*cmd,env={**env,'NWV_SOURCE_BUILD':'1'}).returncode!=0

def test_downgrade_even_if_listed(tmp_path):
    manifest=tmp_path/'compat.json'; manifest.write_text(json.dumps({'target':'0.7.0-beta.14','sources':['0.7.0-beta.13','0.7.0-beta.15']}))
    cmd=['python3',str(ROOT/'scripts/upgrade-path.py'),str(manifest)]
    assert run(*cmd,'0.7.0-beta.13',V).returncode==0
    assert run(*cmd,'0.7.0-beta.15',V).returncode!=0


def test_bootstrap_offline_bundle_stops_before_action(bundle):
    if os.geteuid()!=0: pytest.skip('root-only bootstrap entry')
    b,tree,s,_=bundle
    r=run('bash',str(s),V,'install',str(b),input='CANCEL\n')
    assert r.returncode==1 and 'Authenticated release' in r.stdout,r.stdout+r.stderr
    r=run('bash',str(s),V,'install',str(b),input='PROCEED\n')
    assert r.returncode==99,r.stdout+r.stderr # fixture action, no host changes

    # Simulate standard HTTPS downloads without network, Docker or APT.
    fake=tree.parent/'bin'; fake.mkdir()
    curl=fake/'curl'; curl.write_text("""#!/bin/bash
set -eu
url=; out=
while (($#)); do
  case $1 in
    https://*) url=$1;;
    -o) shift; out=$1;;
  esac
  shift
done
case "$url" in
  https://raw.githubusercontent.com/networldcu/networld-vpn/v*/security/networld-release.gpg|https://github.com/networldcu/networld-vpn/releases/download/v*/*) ;;
  *) exit 44;;
esac
cp -- "$FIXTURE_BUNDLE/${url##*/}" "$out"
"""); curl.chmod(0o700)
    env={**os.environ,'PATH':str(fake)+':'+os.environ['PATH'],'FIXTURE_BUNDLE':str(b)}
    for action in ('install','upgrade'):
        r=run('bash',str(s),V,action,input='',env=env)
        assert r.returncode==99,r.stdout+r.stderr
        assert 'Authenticated release' in r.stdout and 'PROCEED' not in r.stdout
    r=run('bash',str(s),'--verbose',V,'install',input='',env=env)
    assert r.returncode==99 and '.zip: OK' in r.stdout,r.stdout+r.stderr
    (b/(N+'.zip')).write_bytes(b'corrupted')
    r=run('bash',str(s),V,'install',input='',env=env)
    assert r.returncode!=0 and r.returncode!=99 and 'Authenticated release' not in r.stdout
