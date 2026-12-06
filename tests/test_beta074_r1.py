import importlib.util, json, os, pathlib, subprocess, sys, time, signal
from unittest.mock import patch
import pytest
ROOT=pathlib.Path(__file__).resolve().parents[1]

def load(name):
    spec=importlib.util.spec_from_file_location(name,ROOT/'scripts'/name)
    m=importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m

@pytest.mark.parametrize('net,target,expected',[('172.31.254.0/29','172.31.254.2','172.31.254.3'),('10.42.17.32/29','10.42.17.36','10.42.17.34'),('192.168.99.0/24','192.168.99.254','192.168.99.2')])
def test_distinct_addresses(net,target,expected):
    gateway,agent=load('pihole-addresses.py').addresses(net,target)
    assert agent==expected and len({target,gateway,agent})==3

@pytest.mark.parametrize('net,target',[('172.31.254.0/29','172.31.254.1'),('172.31.254.0/29','172.31.254.7'),('172.31.254.0/29','172.31.255.2'),('8.8.8.0/29','8.8.8.2')])
def test_invalid_addresses(net,target):
    with pytest.raises(ValueError): load('pihole-addresses.py').addresses(net,target)

def test_migration_no_network_removal_and_preserves_settings(tmp_path):
    mod=load('pihole-addresses.py'); p=tmp_path/'.env'; old='COMPOSE_FILE=docker-compose.yml:compose.pihole-https.yml:compose.pihole.yml\nNWV_PIHOLE_SUBNET=172.31.254.0/29\nNWV_PIHOLE_TARGET=172.31.254.2\nVPN_NETWORK=10.66.66.0/24\nNWV_PIHOLE_PASSWORD=fixture\n'
    p.write_text(old)
    net={'Labels':{'com.docker.compose.project':'networld-vpn','com.docker.compose.network':'dns-addon'},'IPAM':{'Config':[{'Subnet':'172.31.254.0/29','Gateway':'172.31.254.1'}]},'Containers':{'x':{'Name':'networld-vpn-agent-1'}}}
    with patch.object(mod.subprocess,'check_output',return_value=json.dumps([net])) as run:
        mod.migrate(p,True);mod.migrate(p,True)
        assert p.read_text()==old+'NWV_PIHOLE_AGENT_IP=172.31.254.3\n';assert p.stat().st_mode&0o777==0o600
        assert all(c.args[0]==['docker','network','inspect','networld-vpn_dns-addon'] for c in run.call_args_list)
    net['Containers']['foreign']={'Name':'other-project'}
    with patch.object(mod.subprocess,'check_output',return_value=json.dumps([net])):
        with pytest.raises(ValueError):mod.migrate(p,True)
    assert p.read_text()==old+'NWV_PIHOLE_AGENT_IP=172.31.254.3\n'

def test_revision_transition():
    mod=load('upgrade-path.py');p=ROOT/'tests/fixtures/upgrade-074.json';v='0.7.0-beta.4'
    mod.validate(p,v,v,'R1','initial')
    with pytest.raises(ValueError):mod.validate(p,v,v,'R1','R1')
    mod.validate(p,'0.7.0-beta.3',v)

def test_start_order_and_no_volume_or_network_deletion(tmp_path):
    (tmp_path/'.env').write_text('COMPOSE_FILE=docker-compose.yml:compose.pihole.yml\n');bin=tmp_path/'bin';bin.mkdir();log=tmp_path/'log'
    docker=bin/'docker';docker.write_text('#!/bin/bash\necho "$*" >> "$LOG"\nif [[ "$*" == "compose config --services" ]]; then printf "agent\\npanel\\ncaddy\\npihole\\n"; fi\n');docker.chmod(0o755)
    env={**os.environ,'PATH':str(bin)+':'+os.environ['PATH'],'LOG':str(log)}
    subprocess.run(['bash',str(ROOT/'scripts/start-stack.sh'),'--no-build','--wait','--force-recreate'],cwd=tmp_path,env=env,check=True)
    commands=log.read_text().splitlines();assert commands[0].endswith('pihole') and '--no-deps' in commands[0]
    assert commands[1].endswith('agent') and commands[2].endswith('panel') and '--force-recreate' not in commands[-1]
    assert all(' down ' not in c and ' rm ' not in c for c in commands)

def test_bounded_probe_no_stdin_or_inherited_lock(tmp_path):
    p=ROOT/'scripts/bounded-exec.py'; fd=os.open(tmp_path/'lock',os.O_CREAT|os.O_RDWR,0o600)
    try:
        result=subprocess.run([sys.executable,'-I','-S',str(p),'5',sys.executable,'-I','-S','-c',f'import os,sys; assert not sys.stdin.read(); assert not os.path.exists("/proc/self/fd/{fd}")'],pass_fds=(fd,),capture_output=True)
        assert result.returncode==0,result.stderr
    finally: os.close(fd)

def test_bounded_probe_timeout_and_cancellation(tmp_path):
    p=ROOT/'scripts/bounded-exec.py'; cmd=[sys.executable,'-I','-S',str(p),'1',sys.executable,'-I','-S','-c','import time;time.sleep(60)']
    t=time.monotonic();assert subprocess.run(cmd,capture_output=True).returncode==124;assert time.monotonic()-t<6
    ready=tmp_path/'ready';cmd[4]='30';cmd[-1]=f'import pathlib,time;pathlib.Path({str(ready)!r}).touch();time.sleep(60)'
    proc=subprocess.Popen(cmd,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
    try:
        end=time.monotonic()+5
        while not ready.exists() and time.monotonic()<end and proc.poll() is None: time.sleep(.05)
        assert ready.exists();proc.send_signal(signal.SIGINT);proc.communicate(timeout=5);assert proc.returncode==130
    finally:
        if proc.poll() is None: proc.kill();proc.wait()


def test_ca_and_recovery_contract():
    # The normal upgrade must not discard the existing trusted public CA.
    upgrade=(ROOT/'upgrade.sh').read_text();export=(ROOT/'scripts/pihole-ca-export.sh').read_text()
    assert 'rm -f /var/lib/networld-vpn/exports/pihole-ca.crt' not in upgrade
    assert export.index('curl --noproxy')<export.index('mv -f "$tmp"') and 'Unexpected CA change' in export
    assert 'recovered' in (ROOT/'scripts/recover-upgrade.sh').read_text()
    from test_panel import app
    import monitor
    assert 'recovered' in pathlib.Path(monitor.__file__).read_text()


def test_ca_export_preserves_previous_on_failure(tmp_path):
    import shutil
    if os.getuid()!=0 or not shutil.which('openssl'): pytest.skip('root and openssl required')
    export=tmp_path/'exports';export.mkdir();current=export/'pihole-ca.crt';original=b'previous fixture';current.write_bytes(original)
    (tmp_path/'.env').write_text('NWV_PIHOLE_HTTPS_DOMAIN=dns.example.org\nNWV_PIHOLE_TARGET=172.31.254.2\n')
    script=tmp_path/'export.sh';script.write_text((ROOT/'scripts/pihole-ca-export.sh').read_text().replace('/opt/networld-vpn',str(tmp_path)).replace('/var/lib/networld-vpn/exports',str(export)))
    bin=tmp_path/'bin';bin.mkdir();d=bin/'docker';d.write_text('#!/bin/sh\nexit 1\n');d.chmod(0o755)
    env={**os.environ,'PATH':str(bin)+':'+os.environ['PATH']}
    res=subprocess.run(['bash',str(script)],cwd=tmp_path,env=env,capture_output=True)
    assert res.returncode!=0 and current.read_bytes()==original
    assert list(export.iterdir())==[current]
