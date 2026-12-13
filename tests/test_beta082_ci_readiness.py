"""CI readiness must tolerate startup races, not authorization/TLS trust failures."""
import os
from pathlib import Path
import subprocess

import pytest

ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.parametrize(('sequence', 'expected', 'calls'), [
    ('200', 0, 1), ('e35 200', 0, 2), ('e7 e52 e56 e28 200', 0, 5),
    ('e60 200', 60, 1), ('e51 200', 51, 1), ('403 200', 1, 1),
    ('502 200', 1, 1), ('e35', 1, 15),
])
def test_https_readiness(tmp_path, sequence, expected, calls):
    counter = tmp_path / 'calls'
    script = r'''
set -euo pipefail
source "$HELPER"
sleep() { :; }
curl() {
    local n=0 step
    [[ ! -f "$COUNTER" ]] || read -r n < "$COUNTER"
    n=$((n+1)); printf '%s\n' "$n" > "$COUNTER"
    local -a steps; read -ra steps <<< "$SEQUENCE"
    step=${steps[n-1]:-${steps[-1]}}
    [[ " $* " == *' --cacert ca.crt '* && " $* " == *' --resolve '* && " $* " != *' --insecure '* && " $* " != *' -k '* ]] || return 99
    if [[ $step == e* ]]; then printf 000; return "${step#e}"; fi
    printf '%s' "$step"
}
nwv_ci_wait_https --cacert ca.crt --resolve vpn.example.org:18443:127.0.0.1 https://vpn.example.org:18443/static/style.css
'''
    r = subprocess.run(['bash', '-c', script], env={**os.environ, 'HELPER': str(ROOT/'tests/wait-ci-https.sh'), 'COUNTER': str(counter), 'SEQUENCE': sequence}, capture_output=True, text=True, timeout=10)
    assert r.returncode == expected, r.stdout+r.stderr
    assert int(counter.read_text()) == calls


def test_smoke_checks_both_policies_after_readiness():
    text = (ROOT/'tests/docker-smoke.sh').read_text()
    segment = text.split('# Verify the inverse allowlists', 1)[1].split('# Exercise actual audited-image', 1)[0]
    assert segment.count('--force-recreate --wait --wait-timeout 120 caddy') == 2
    assert segment.count('nwv_ci_wait_https "${connection[@]}"') == 2
    assert 'https://vpn.example.org:18443/login) == 403' in segment
    assert 'https://vpn.example.org:18443/portal) == 200' in segment
    assert 'https://vpn.example.org:18443/login) == 200' in segment
    assert 'exec -T panel python - < tests/auth-proxy-smoke.py' in segment
    assert '--cacert tls-trust/root.crt' in segment
    assert '--insecure' not in segment and ' --retry ' not in segment
