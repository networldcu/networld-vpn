"""Network rule ordering and recovery with mocked host/ACME operations."""
import importlib.util, ipaddress, json, os, pathlib, subprocess
from unittest.mock import patch
import pytest
from test_agent import a, KEY
from test_beta075_r1 import installer_fixture
ROOT=pathlib.Path(__file__).resolve().parents[1]


def test_inventory_public_and_docker_destinations():
    spec=importlib.util.spec_from_file_location('guard',ROOT/'scripts/host-network-guard.py')
    mod=importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
    addr=[{'addr_info':[{'family':'inet','local':'45.67.89.10'},{'family':'inet6','local':'::1'}]}]
    networks=[{'IPAM':{'Config':[{'Subnet':'172.20.0.0/16'},{'Subnet':'fd00::/64'},{'Subnet':'45.68.0.0/24'}]}}]
    assert set(map(str,mod.inventory(addr,networks,['45.67.89.11'])))=={'45.67.89.10/32','45.67.89.11/32','172.20.0.0/16','45.68.0.0/24'}
    with pytest.raises(ValueError): mod.inventory(addr,[{'IPAM':{'Config':[{'Subnet':'0.0.0.0/0'}]}}])


@pytest.mark.parametrize('addon',[False,True])
def test_egress_hard_guard_and_pihole_scoping(monkeypatch,addon):
    monkeypatch.setenv('NWV_PROTECTED_DESTINATIONS','45.67.89.10/32,45.68.0.0/24')
    for key in ('NWV_PIHOLE_ENABLED','NWV_PIHOLE_TARGET','NWV_PIHOLE_SUBNET','NWV_PIHOLE_HTTPS_DOMAIN'):
        monkeypatch.delenv(key,raising=False)
    if addon:
        for key,value in {'NWV_PIHOLE_ENABLED':'1','NWV_PIHOLE_TARGET':'172.31.254.2','NWV_PIHOLE_SUBNET':'172.31.254.0/29','NWV_PIHOLE_HTTPS_DOMAIN':'dns.example.org'}.items(): monkeypatch.setenv(key,value)
    calls=[]
    def run(*args,**kw):
        calls.append(args)
        if args==('ip','-j','route','show','default'): return '[{"dev":"eth1","gateway":"172.20.0.1"}]'
        if args[:4]==('ip','-j','route','get'): return '[{"dev":"eth0"}]'
        if args[:5]==('ip','-j','-4','route','show'): return '[{"dst":"172.20.0.0/16"}]'
        return ''
    with patch.object(a,'run',side_effect=run): a.configure_firewall()
    forward=[x for x in calls if x[:3]==('iptables','-A','FORWARD')]
    outgoing=('iptables','-A','FORWARD','-i','wg0','-o','eth1','-s',str(a.NET),'-j','ACCEPT')
    pos=forward.index(outgoing)
    drops=[ipaddress.IPv4Network(x[x.index('-d')+1]) for x in forward[:pos] if '-d' in x and 'DROP' in x and 'eth1' in x]
    for blocked in ('169.254.169.254','10.1.2.3','172.20.0.1','192.168.50.1','100.100.100.200','127.0.0.1','168.63.129.16','45.67.89.10','45.68.0.10'):
        assert any(ipaddress.IPv4Address(blocked) in n for n in drops),blocked
    assert not any(ipaddress.IPv4Address('8.8.8.8') in n for n in drops)
    assert forward[0][-1]=='NWV_PEER_ACL'
    assert calls.index(('iptables','-P','FORWARD','DROP'))<calls.index(('iptables','-F','FORWARD'))
    assert ('iptables','-A','INPUT','-i','wg0','-j','DROP') in calls
    p={'public':KEY,'ip':'10.66.66.2','acl':['0.0.0.0/0']}
    # A broad ACL returns to FORWARD, never accepts before the hard deny rules.
    rules=a.acl_rules([p]);assert '-d 0.0.0.0/0 -j RETURN' in rules and '-j ACCEPT' not in rules
    if addon:
        accepts=[x for x in forward[:pos] if 'ACCEPT' in x and '172.31.254.2' in x]
        assert len(accepts)==3 and all('--ctorigdst' in x and '-o' in x and 'eth0' in x for x in accepts)
        assert '443 -j DROP' in rules
        assert '--ctorigdstport 443 -j RETURN' in a.acl_rules([{**p,'pihole_admin':True}])
    else: assert not any('DNAT' in x for x in calls)


def test_invalid_protected_default_rejected(monkeypatch):
    monkeypatch.setenv('NWV_PROTECTED_DESTINATIONS','0.0.0.0/0')
    with pytest.raises(ValueError): a.protected_destinations({},[])


@pytest.mark.parametrize('scenario,answers,expected,success',[
    ('public-ok','','caddy',True),
    ('dns-fails','KEEP\n','caddy',True),
    ('dns-fails','CHANGE\nLOCAL\n\n','local',True),
    ('public-fails','LOCAL\n\n','local',True),
    ('public-fails','TXT\n\n','manual',True),
    ('manual-fails','TXT\n\nLOCAL\n','local',True),
    ('public-fails','PAUSE\n','caddy',False),
    ('rollback','LOCAL\n\nPAUSE\n','caddy',False),
    ('port-conflict','LOCAL\n8443\n8444\n','local',True),
])
def test_https_recovery(tmp_path,scenario,answers,expected,success):
    envfile=tmp_path/'.env';envfile.write_text('PANEL_DOMAIN=vpn.example.org\nPANEL_HTTPS_PORT=443\nNWV_TLS_MODE=caddy\nCOMPOSE_PROFILES=caddy\nSECRET=must-remain\n')
    scripts=tmp_path/'scripts';scripts.mkdir()
    (scripts/'export-ca.sh').write_text('mkdir -p tls-trust; echo dummy > tls-trust/root.crt\n')
    (scripts/'certificates.sh').write_text('''if [[ $1 == issue ]]; then
  [[ $SCENARIO != manual-fails ]] || exit 1
  sed -i 's/NWV_TLS_MODE=local/NWV_TLS_MODE=manual/; s/compose.local.yml/compose.manual.yml/' .env
fi
''')
    code=r'''
set -Eeuo pipefail
exec 9>/dev/null
PROXY=caddy; PANEL_DOMAIN=vpn.example.org; export PANEL_HTTPS_PORT=443
source "$HELPER"
load_setting() { local value; value=$(sed -n "s/^$1=//p" .env); [[ -n $value ]]; printf -v "$1" '%s' "$value"; }
# Simulate only external commands; the fallback state machine and .env transitions are real.
python3() {
  if [[ $2 == suggest ]]; then echo 8443; return; fi
  if [[ $2 == check-port ]]; then
    if [[ $SCENARIO == port-conflict && $4 == 8443 ]]; then return 1; fi
    echo "$4"; return
  fi
  return 1
}
docker() { printf '%s\n' "$*" >> trace; return 0; }
systemctl() { return 1; }
wait_install_https() {
  case "$PROXY:$SCENARIO" in caddy:public-ok|caddy:dns-fails|local:public-fails|local:dns-fails|local:manual-fails|local:port-conflict|manual:*) return 0;; *) return 1;; esac
}
install_https_probe() { [[ $SCENARIO == public-ok ]]; }
finish_install_https
'''
    r=subprocess.run(['bash','-c',code],cwd=tmp_path,env={**os.environ,'HELPER':str(ROOT/'scripts/install-https-recovery.sh'),'SCENARIO':scenario},input=answers,text=True,capture_output=True,timeout=10)
    assert (r.returncode==0)==success,r.stdout+r.stderr
    rows=dict(line.split('=',1) for line in envfile.read_text().splitlines())
    assert rows['NWV_TLS_MODE']==expected and rows['SECRET']=='must-remain'
    assert rows['PANEL_HTTPS_PORT']==('443' if expected=='caddy' else '8444' if scenario=='port-conflict' else '8443')
    assert 'agent' not in (tmp_path/'trace').read_text()
    if expected!='caddy': assert rows['COMPOSE_FILE']==f'docker-compose.yml:compose.{expected}.yml'


def test_pihole_private_failure_skip_keeps_dns(tmp_path):
    src,dest,env,run=installer_fixture(tmp_path)
    wizard=src/'scripts/install-wizard.sh';wizard.write_text(wizard.read_text().replace('PIHOLE_PRIVATE=no','PIHOLE_PRIVATE=yes'))
    p=src/'scripts/pihole.sh';p.write_text(p.read_text()+'''
if [[ $1 == https-enable ]]; then echo NWV_PIHOLE_HTTPS_DOMAIN=dns.example.org >> .env; exit 1; fi
if [[ $1 == https-disable ]]; then IFS= read -r answer; [[ $answer == DISABLE ]] || exit 1; sed -i '/^NWV_PIHOLE_HTTPS_DOMAIN=/d' .env; fi
''')
    r=run(src,['valid-test-password','valid-test-password','SKIP'])
    assert r.returncode==0,r.stdout+r.stderr
    assert not (dest/'.install-pending').exists()
    assert 'compose.pihole.yml' in (dest/'.env').read_text()
    trace=pathlib.Path(env['TRACE']).read_text();assert 'pihole:https-disable' in trace and 'pihole:first-admin' not in trace and 'pihole:status' in trace
