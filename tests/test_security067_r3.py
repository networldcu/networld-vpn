from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

def test_pip_upgrade_in_both_images():
    for service in ('panel', 'agent'):
        dockerfile = (ROOT / service / 'Dockerfile').read_text()
        assert 'python -m pip install --no-cache-dir --upgrade pip==26.3' in dockerfile

def test_caddy_version_consistency():
    files = ['docker-compose.yml', 'tests/compose-check.sh', '.github/workflows/security.yml', '.github/workflows/release.yml']
    for name in files:
        text = (ROOT / name).read_text()
        assert '2.11.9-alpine' in text
        assert '2.10.2-alpine' not in text
