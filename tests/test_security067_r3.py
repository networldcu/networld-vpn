from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

def test_pip_upgrade_in_both_images():
    for service in ('panel', 'agent'):
        dockerfile = (ROOT / service / 'Dockerfile').read_text()
        assert 'python -m pip install --no-cache-dir --upgrade pip==26.3' in dockerfile

def test_caddy_version_consistency():
    assert '2.11.9-alpine' in (ROOT/'caddy/Dockerfile').read_text()
    assert 'build: ./caddy' in (ROOT/'docker-compose.yml').read_text()
    assert 'networld-vpn-${{ matrix.service }}:candidate-' in (ROOT/'.github/workflows/release.yml').read_text()
