from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]

def test_build_tools_patched():
    for svc in ('agent','panel'):
        assert 'pip==26.3 setuptools==84.2.1' in (ROOT/svc/'Dockerfile').read_text()

def test_caddy_upstream_pin():
    d=(ROOT/'caddy/Dockerfile').read_text()
    assert '31f9f0cb99491fdd1a27f82793b78d216c5b2a76' in d
    assert 'GOTOOLCHAIN=go1.27.4' in d
    assert 'go version -m' in d
    assert 'go-jose/v3' in d

def test_caddy_audit_release_integration():
    release=(ROOT/'.github/workflows/release.yml').read_text()
    assert 'id: caddy' in release and 'steps.caddy.outputs.digest' in release
    assert "('agent','panel','caddy')" in release
    assert 'for svc in agent panel caddy' in release
    assert 'networld-vpn-caddy@$CADDY_DIGEST' in release
    assert 'final-caddy-amd64.json' in release and 'final-caddy-arm64.json' in release


def test_all_final_audits_required():
    release=(ROOT/'.github/workflows/release.yml').read_text()
    for svc in ('agent','panel','caddy'):
        for arch in ('amd64','arm64'):
            for step in ('scan','gate'):
                assert f"steps.{step}_{svc}_{arch}.outcome == 'success'" in release
    assert release.index('Require all final audits') < release.index('Promote audited images')
