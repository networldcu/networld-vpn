import json, pathlib, datetime as dt, pytest
from test_security067_r2 import module, G, POLICY, report
ROOT=pathlib.Path(__file__).resolve().parents[1]
R=module('pihole-ref')

def test_ref_only_from_matching_release(tmp_path):
    (tmp_path/'VERSION').write_text('0.7.0-beta.2\n')
    with pytest.raises(OSError): R.resolve(tmp_path)
    p=tmp_path/'release-images.json'; ref='ghcr.io/networldcu/networld-vpn-pihole@sha256:'+'a'*64
    data={'repository':'networldcu/networld-vpn','version':'0.7.0-beta.2','images':{'pihole':ref}}
    p.write_text(json.dumps(data)); assert R.resolve(tmp_path)==ref
    for bad in ['ghcr.io/networldcu/networld-vpn-pihole:latest','ghcr.io/pi-hole/pihole@sha256:'+'a'*64]:
        data['images']['pihole']=bad; p.write_text(json.dumps(data))
        with pytest.raises(ValueError): R.resolve(tmp_path)
    data['images']['pihole']=ref; data['version']='0.7.0-beta.1';p.write_text(json.dumps(data))
    with pytest.raises(ValueError): R.resolve(tmp_path)

def test_no_addon_exception_even_with_matching_debian_tuple():
    for service in ('pihole','caddy'):
        assert G.evaluate(report(),POLICY,service,'amd64','0.7.0-beta.2',dt.date(2026,11,28))['blocked']

def test_release_scans_addon_and_requires_fixed_lib():
    from test_release070 import C
    assert 'pihole' in C.SERVICES
    text=(ROOT/'pihole/Dockerfile').read_text()
    assert "libxml2>=2.13.9-r5" in text and 'FROM '+(ROOT/'security/pihole-image.txt').read_text().strip() in text
    assert 'allow-untrusted' not in text and 'v3\\.24' in text
    assert 'service: [agent, panel, caddy, pihole]' in (ROOT/'.github/workflows/release.yml').read_text()
