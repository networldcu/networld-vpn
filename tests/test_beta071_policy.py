"""Ensure the two explicit beta grants do not change the original expiry or strict gates."""
import datetime as dt
import pytest
from test_security067_r2 import G, POLICY, report, run

BETA='0.7.0-beta.1'

@pytest.mark.parametrize('service',['panel','agent'])
def test_reviewed_exceptions_for_current_beta(service):
    assert set(POLICY['versions'])=={'0.6.0-beta.7',BETA}
    assert POLICY['expires']=='2026-12-11'
    assert POLICY['beta_series']==['0.7.0']
    assert len(POLICY['exceptions'])==53
    r=report()
    r['Results'][0]['Vulnerabilities']=[dict(Severity='HIGH',VulnerabilityID=e['cve'],PkgName=e['package'],InstalledVersion=e['version'],Status=e['status'],DataSource={'ID':'debian'}) for e in POLICY['exceptions']]
    out=G.evaluate(r,POLICY,service,'amd64',BETA,dt.date(2026,11,27))
    assert not out['blocked'] and len(out['temporary_exceptions'])==53
    for version in ('0.7.0-beta.2','0.7.0-beta.99'):
        assert len(G.evaluate(r,POLICY,service,'amd64',version,dt.date(2026,11,27))['temporary_exceptions'])==53
    for version in ('0.7.1-beta.1','0.8.0-beta.1','0.7.0-rc.1','0.7.0','1.0.0'):
        assert len(G.evaluate(r,POLICY,service,'amd64',version,dt.date(2026,11,27))['blocked'])==53
    assert len(G.evaluate(r,POLICY,service,'amd64',BETA,dt.date(2026,12,11))['blocked'])==53

@pytest.mark.parametrize('key,value',[('FixedVersion','99'),('Severity','CRITICAL'),('InstalledVersion','99'),('VulnerabilityID','CVE-unknown')])
def test_new_beta_still_blocks_changed_findings(key,value):
    r=report(); r['Results'][0]['Vulnerabilities'][0][key]=value
    assert len(run(r,version=BETA)['blocked'])==1

def test_new_beta_does_not_accept_python_or_caddy():
    r=report(); r['Results'][0]['Type']='python-pkg'
    assert len(run(r,version=BETA)['blocked'])==1
    assert len(run(service='caddy',version=BETA)['blocked'])==1
