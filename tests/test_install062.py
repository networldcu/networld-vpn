import importlib.util, ipaddress, pathlib, sys
from unittest.mock import patch
from types import SimpleNamespace
ROOT=pathlib.Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('preflight062',ROOT/'scripts/preflight.py')
p=importlib.util.module_from_spec(spec); spec.loader.exec_module(p)

def test_docker_published_port_even_without_socket():
    containers=[{'NetworkSettings':{'Ports':{'443/tcp':[{'HostPort':'443'}], '51820/udp':[{'HostPort':'51820'}], '80/tcp':None}}}]
    with patch.object(p,'output',return_value=''):
        assert p.port_busy('tcp',443,containers)
        assert p.port_busy('udp',51820,containers)
        assert not p.port_busy('tcp',51820,containers)
        assert not p.port_busy('tcp',8443,containers)

def test_socket_conflict():
    with patch.object(p,'output',return_value='LISTEN 0 4096'):
        assert p.port_busy('tcp',8443,[])

def test_network_overlap_ipv4_and_ipv6():
    network=ipaddress.IPv4Network('10.66.66.0/24')
    nets=[{'Name':'other','IPAM':{'Config':[{'Subnet':'10.66.0.0/16'},{'Subnet':'fd00::/64'}]}}]
    assert list(p.overlaps(network,nets,[{'dst':'default'},{'dst':'172.18.0.0/16'}]))==['Docker network other 10.66.0.0/16']
    assert list(p.overlaps(network,[],[{'dst':'10.66.66.15'}]))==['host route 10.66.66.15']

def test_local_mode_checks_only_selected_ports(monkeypatch):
    for k,v in dict(PROXY='local',VPN_PORT='51820',VPN_NETWORK='10.66.66.0/24',PANEL_HTTPS_PORT='8443').items(): monkeypatch.setenv(k,v)
    with patch.object(p,'output',side_effect=['','','[]']), patch.object(p,'port_busy',return_value=False) as busy:
        p.main()
        assert [c.args[:2] for c in busy.call_args_list]==[('udp',51820),('tcp',8443)]

def test_tls_monitor_selects_internal_target_and_ca(monkeypatch):
    import monitor
    monkeypatch.setenv('TLS_PROXY','local'); monkeypatch.setenv('PANEL_HTTPS_PORT','8443')
    with patch.object(monitor.Path,'is_file',return_value=True), patch.object(monitor.ssl,'create_default_context') as ctx, patch.object(monitor.socket,'create_connection',side_effect=OSError) as conn:
        assert monitor.certificate('vpn.example.org')=={'ok':False,'target':'caddy'}
        ctx.return_value.load_verify_locations.assert_called_once_with(cafile='/tls-trust/root.crt')
        conn.assert_called_once_with(('caddy',443),timeout=4)

def test_tls_monitor_external_port(monkeypatch):
    import monitor
    monkeypatch.setenv('TLS_PROXY','external'); monkeypatch.setenv('PANEL_HTTPS_PORT','9443')
    with patch.object(monitor.socket,'create_connection',side_effect=OSError) as conn:
        assert not monitor.certificate('vpn.example.org')['ok']
        conn.assert_called_once_with(('vpn.example.org',9443),timeout=4)

def test_release_stops_at_draft_for_offline_signing():
    text=(ROOT/'.github/workflows/release.yml').read_text()
    assert 'gh release create "$RELEASE_TAG" --verify-tag --draft' in text
    assert 'gh release upload' in text and '--draft=false' not in text and '--clobber' not in text
    assert '--prerelease' in text and "if: needs.prepare.outputs.publish == 'true'" in text
    assert text.index('Verify anonymous registry access before promotion')<text.index('Stage unsigned draft for offline signing')
