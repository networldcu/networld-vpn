from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]


def test_build_tools_removed_after_install():
    for svc in ('panel', 'agent'):
        text = (ROOT / svc / 'Dockerfile').read_text()
        assert text.index('setuptools==84.2.1') < text.index('python -m pip check') < text.index('python -m pip uninstall -y pip')
        assert "find_spec('pip') is None" in text
        assert "find_spec('ensurepip') is None" in text
        assert "version('setuptools') == '84.2.1'" in text
        assert text.index('uninstall -y pip') < text.index('CMD [')
        if svc == 'panel':
            assert text.index('pip install --no-cache-dir -r requirements.txt') < text.index('uninstall -y pip') < text.index('USER 10001:10001')
            assert 'import fastapi, starlette, uvicorn' in text
