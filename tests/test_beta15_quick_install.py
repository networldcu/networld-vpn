import json, pathlib, subprocess
ROOT=pathlib.Path(__file__).resolve().parents[1]
PIN='0A5F53C6F5BF8F6445E862658404EE9360B5EBAA'
V=(ROOT/'VERSION').read_text().strip()

def test_quick_docs_use_versioned_github_bootstrap():
    url=f'https://github.com/networldcu/networld-vpn/releases/download/v{V}/networld-vpn-{V}.bootstrap.sh'
    for file,action in [('README.md','install'),('docs/INSTALACION.md','install'),('docs/ENGLISH.md','install'),('docs/ACTUALIZACION.md','upgrade')]:
        text=(ROOT/file).read_text()
        assert url in text and f'bash networld-vpn-install.sh {V} {action}' in text
        assert 'Verificación obligatoria y ejecución del bootstrap' not in text
    assert 'PUBLICACION' in (ROOT/'docs/FIRMAS.md').read_text()
    assert 'Operador NETWORLD: publicar desde Windows' not in (ROOT/'docs/FIRMAS.md').read_text()

def test_pinned_public_key(tmp_path):
    # GnuPG is provided by the hosted Ubuntu CI runner. A missing key is a release blocker.
    home=tmp_path/'gpg'; home.mkdir(mode=0o700)
    key=ROOT/'security/networld-release.gpg'
    assert key.is_file() and not key.is_symlink()
    args=['gpg','--no-options','--batch','--homedir',str(home)]
    result=subprocess.run(args+['--with-colons','--show-keys',str(key)],text=True,capture_output=True,check=True)
    rows=[line.split(':') for line in result.stdout.splitlines()]
    assert len([r for r in rows if r[0]=='pub'])==1
    assert next(r[9] for r in rows if r[0]=='fpr')==PIN
    assert not any(r[0] in ('sec','ssb') for r in rows)
    subprocess.run(args+['--import',str(key)],capture_output=True,check=True)
    assert not subprocess.run(args+['--with-colons','--list-secret-keys'],capture_output=True,check=True).stdout.strip()

def test_only_explicit_versions_exempt():
    policy=json.loads((ROOT/'security/beta-exceptions.json').read_text())
    assert set(policy['versions']) == {
        '0.7.0-beta.13',
        '0.7.0-beta.14',
        '0.7.0-beta.15',
    }
    assert V == '0.7.0-beta.15'
    assert not policy['beta_series']
    assert policy['expires'] == '2027-01-10'
    assert len(policy['exceptions']) == 47
    manifest=json.loads((ROOT/'upgrade-compatibility.json').read_text())
    assert manifest['target']==V and '0.7.0-beta.14' in manifest['sources']
