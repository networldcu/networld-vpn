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
    assert 'service: [agent, panel, caddy, pihole]' in release
    assert 'steps.reuse.outputs.digest || steps.build.outputs.digest' in release
    assert 'NWV_TEST_CADDY_IMAGE="$REF" bash tests/compose-check.sh' in release
    assert 'git diff --quiet "refs/tags/$prior" HEAD -- caddy' in release
    assert 'scripts/release-candidate.py validate' in release


def test_all_final_audits_required():
    release=(ROOT/'.github/workflows/release.yml').read_text()
    for arch in ('amd64','arm64'):
        for step in ('scan','gate','sbom'):
            assert f"steps.{step}_{arch}.outcome == 'success'" in release
    assert 'needs: [prepare, build-audit]' in release
    assert release.index('Require all final audits') < release.index('Promote audited images')
    assert release.index('Validate source and all final evidence again') < release.index('Promote audited images')
