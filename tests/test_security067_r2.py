import copy, datetime as dt, importlib.util, json, pathlib, pytest
ROOT=pathlib.Path(__file__).resolve().parents[1]
def module(name):
    spec=importlib.util.spec_from_file_location(name,ROOT/'scripts'/f'{name}.py'); m=importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m
G=module('security-gate'); M=module('security-manifests')
POLICY=json.loads((ROOT/'security/beta-exceptions.json').read_text())
DATE=dt.date(2026,12,11); VERSION='0.7.0-beta.10'
E=POLICY['exceptions'][0]
def report():
    return {'SchemaVersion':2,'ArtifactType':'container_image','Metadata':{'OS':{'Family':'debian','Name':'13.8'},'ImageConfig':{'architecture':'amd64','os':'linux'}},'Results':[{'Class':'os-pkgs','Type':'debian','Vulnerabilities':[{'Severity':'HIGH','VulnerabilityID':E['cve'],'PkgName':E['package'],'InstalledVersion':E['version'],'Status':E['status'],'DataSource':{'ID':'debian'}}]}]}
def run(r=None, service='panel',arch='amd64',version=VERSION,today=DATE): return G.evaluate(report() if r is None else r,POLICY,service,arch,version,today)
def test_exact_beta_exception():
    out=run(); assert len(out['temporary_exceptions'])==1 and not out['blocked']
    assert len(run(version='1.0.0')['blocked'])==1
    assert len(run(version='0.6.0-beta.8')['blocked'])==1
    assert len(run(today=dt.date.fromisoformat(POLICY['expires']))['blocked'])==1
    assert len(run(service='caddy')['blocked'])==1
@pytest.mark.parametrize('key,val',[('Severity','CRITICAL'),('FixedVersion','1.2.3'),('InstalledVersion','different'),('PkgName','different'),('VulnerabilityID','CVE-0000-0000'),('Status','unknown'),('DataSource',{'ID':'other'})])
def test_changed_findings_block(key,val):
    r=report(); r['Results'][0]['Vulnerabilities'][0][key]=val; assert len(run(r)['blocked'])==1

def test_python_findings_and_missing_report():
    r=report(); r['Results'].append({'Class':'lang-pkgs','Type':'python-pkg','Vulnerabilities':[{'Severity':'LOW','VulnerabilityID':'CVE-example','PkgName':'example','InstalledVersion':'1'}]}); assert len(run(r)['blocked'])==1
    with pytest.raises(ValueError): run({'SchemaVersion':2,'ArtifactType':'container_image','Metadata':r['Metadata'],'Results':[]})
    with pytest.raises(ValueError): run(arch='arm64')

def test_platform_index():
    def entry(a): return {'platform':{'os':'linux','architecture':a},'digest':'sha256:'+('a' if a=='amd64' else 'b')*64}
    idx={'manifests':[entry('amd64'),entry('arm64'),{'platform':{'os':'unknown','architecture':'unknown'}}]}
    assert set(M.platforms(idx))=={'amd64','arm64'}
    with pytest.raises(ValueError): M.platforms({'manifests':[entry('amd64')]})
    with pytest.raises(ValueError): M.platforms({'manifests':[entry('amd64'),entry('arm64'),entry('arm64')]})
