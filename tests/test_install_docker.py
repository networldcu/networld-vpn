"""Host package installation tests with isolated mock commands (no real APT/Docker)."""
import os
from pathlib import Path
import shutil
import subprocess
import pytest
from test_beta075_r1 import installer_fixture

ROOT = Path(__file__).resolve().parents[1]


def executable(path, body):
    path.write_text('#!/bin/bash\nset -e\n' + body + '\n')
    path.chmod(0o755)


def isolated_path(bin_dir):
    # Do not inherit the runner's real Docker or APT from PATH.
    for name in ('bash', 'cat', 'dirname', 'flock', 'stat', 'mkdir', 'cp', 'mv', 'chmod', 'install', 'mktemp', 'rm', 'sed', 'grep', 'awk', 'cut', 'wc', 'date', 'python3', 'head', 'sort', 'tr', 'tail', 'sleep', 'id'):
        path = bin_dir / name
        if not path.exists():
            path.symlink_to(shutil.which(name))
    return str(bin_dir)


@pytest.mark.parametrize('answer', ['n', '', 'no', 'invalid'])
def test_decline_docker_never_deploys_or_invokes_apt(tmp_path, answer):
    src, dest, env, run = installer_fixture(tmp_path, addon='no')
    bin_dir = tmp_path / 'bin'
    (bin_dir / 'docker').unlink()
    env['PATH'] = isolated_path(bin_dir)
    executable(bin_dir / 'apt-get', 'echo apt >> "$TRACE"; exit 99')
    (src/'scripts/install-docker.sh').write_text('echo docker-install >> "$TRACE"; exit 99')
    r = run(src, [answer])
    assert r.returncode != 0 and 'Installation cancelled' in r.stdout, r.stdout+r.stderr
    assert not dest.exists() and not Path(env['TRACE']).exists()


@pytest.mark.parametrize('answer', ['s', 'yes'])
def test_accept_docker_continues_to_application(tmp_path, answer):
    src, dest, env, run = installer_fixture(tmp_path, addon='no')
    bin_dir = tmp_path / 'bin'
    (bin_dir / 'docker').rename(bin_dir / 'docker-template')
    env['PATH'] = isolated_path(bin_dir)
    executable(src/'scripts/install-docker.sh', 'echo docker-install >> "$TRACE"; cp "${PATH}/docker-template" "${PATH}/docker"')
    r = run(src, [answer, 'valid-test-password', 'valid-test-password'])
    assert r.returncode == 0, r.stdout+r.stderr
    assert not (dest/'.install-pending').exists()
    trace = Path(env['TRACE']).read_text()
    assert trace.index('docker-install') < trace.index('docker:compose version') < trace.index('prepare')


@pytest.mark.parametrize('mode', ['success', 'conflict', 'removal', 'daemon_failure', 'existing'])
@pytest.mark.parametrize('suite,version', [('noble','24.04'), ('resolute','26.04')])
def test_official_docker_install_helper(tmp_path, mode, suite, version):
    bin_dir = tmp_path/'bin'; bin_dir.mkdir()
    apt_dir = tmp_path/'apt'; (apt_dir/'sources.list.d').mkdir(parents=True)
    os_release = tmp_path/'os-release'; os_release.write_text(f'ID=ubuntu\nVERSION_ID={version}\nUBUNTU_CODENAME={suite}\n')
    helper = tmp_path/'helper.sh'
    helper.write_text((ROOT/'scripts/install-docker.sh').read_text().replace('[[ $EUID == 0 ]]', 'true').replace('/etc/os-release',str(os_release)).replace('/etc/apt',str(apt_dir)))
    env = {**os.environ, 'PATH':isolated_path(bin_dir), 'TRACE':str(tmp_path/'trace'), 'MODE':mode}
    executable(bin_dir/'dpkg', 'echo amd64')
    executable(bin_dir/'dpkg-query', 'if [[ $MODE == conflict && ${*: -1} == containerd ]]; then printf "install ok installed"; else exit 1; fi')
    executable(bin_dir/'curl', 'echo curl >> "$TRACE"; printf key > "${@: -1}"')
    executable(bin_dir/'gpg', ':')
    executable(bin_dir/'docker-template', 'echo "docker:$*" >> "$TRACE"; if [[ $MODE == daemon_failure && $1 == info ]]; then exit 1; fi')
    executable(bin_dir/'apt-get', '''echo "apt:$*" >> "$TRACE"
if [[ $1 == -s ]]; then
  if [[ $MODE == removal ]]; then echo '0 upgraded, 5 newly installed, 1 to remove'; else echo '0 upgraded, 5 newly installed, 0 to remove'; fi
elif [[ $1 == install && " $* " == *" docker-ce "* ]]; then cp "$PATH/docker-template" "$PATH/docker"; fi''')
    executable(bin_dir/'systemctl', 'echo "systemctl:$*" >> "$TRACE"')
    if mode=='existing': shutil.copy2(bin_dir/'docker-template',bin_dir/'docker')
    r=subprocess.run(['bash',str(helper)],env=env,capture_output=True,text=True,timeout=15)
    trace=(tmp_path/'trace').read_text() if (tmp_path/'trace').exists() else ''
    assert (r.returncode==0)==(mode=='success'),r.stdout+r.stderr
    if mode in ('conflict','existing'): assert not trace
    if mode=='removal': assert 'systemctl:' not in trace and 'apt:install --no-remove -y docker-ce' not in trace
    if mode in ('success','daemon_failure'):
        assert 'apt:install --no-remove -y docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin' in trace
        assert 'systemctl:enable --now docker.service' in trace and 'docker:info' in trace
        assert f'Suites: {suite}' in (apt_dir/'sources.list.d/docker.sources').read_text()
    if mode=='success': assert 'docker:compose version' in trace and 'docker:buildx version' in trace
