import importlib.util, json
from pathlib import Path
from datetime import datetime, timedelta, timezone
from unittest.mock import patch
import pytest
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.x509.oid import NameOID
from test_panel import client, login, app, m
ROOT=Path(__file__).resolve().parents[1]

def load(name):
    spec=importlib.util.spec_from_file_location(name,ROOT/'scripts'/name); mod=importlib.util.module_from_spec(spec); spec.loader.exec_module(mod); return mod

def config(hosts,cname=()): return {'dns':{'hosts':hosts,'cnameRecords':list(cname)}}

def test_dns_merge_preserves_other_records():
    dns=load('pihole-local-dns.py'); old=['10.20.0.2 other.example.org']
    result=dns.merge(config(old),'dns.example.org','10.66.66.1')
    assert result==old+['10.66.66.1 dns.example.org']
    assert dns.merge(config(result),'dns.example.org','10.66.66.1')==result
    assert old==['10.20.0.2 other.example.org']
    for c in (config(['10.66.66.9 DNS.example.org.']),config([],['dns.example.org,other.example.org'])):
        with pytest.raises(ValueError): dns.merge(c,'dns.example.org','10.66.66.1')

def test_dns_rollback_if_resolution_not_confirmed():
    dns=load('pihole-local-dns.py'); old=['10.20.0.2 other.example.org']; new=old+['10.66.66.1 dns.example.org']
    with patch.object(dns,'read_config',side_effect=[config(old),config(new)]),patch.object(dns,'set_hosts') as set_hosts,patch.object(dns,'exec_pihole',return_value='10.99.0.1\n'),patch.object(dns.time,'sleep'):
        with pytest.raises(ValueError): dns.configure('dns.example.org','10.66.66.1')
        assert [c.args[0] for c in set_hosts.call_args_list]==[new,old]

def test_dns_no_change_if_already_configured():
    dns=load('pihole-local-dns.py'); old=['10.66.66.1 dns.example.org']
    with patch.object(dns,'read_config',return_value=config(old)),patch.object(dns,'set_hosts') as set_hosts,patch.object(dns,'exec_pihole',return_value='10.66.66.1\n'):
        dns.configure('dns.example.org','10.66.66.1');set_hosts.assert_not_called()

def pem_fixture(path,ca=True,expired=False):
    key=rsa.generate_private_key(public_exponent=65537,key_size=2048)
    name=x509.Name([x509.NameAttribute(NameOID.COMMON_NAME,'Test CA')]);now=datetime.now(timezone.utc)
    cert=x509.CertificateBuilder().subject_name(name).issuer_name(name).public_key(key.public_key()).serial_number(1).not_valid_before(now-timedelta(days=3)).not_valid_after(now+timedelta(days=-1 if expired else 1)).add_extension(x509.BasicConstraints(ca=ca,path_length=0 if ca else None),critical=True).sign(key,hashes.SHA256())
    path.write_bytes(cert.public_bytes(serialization.Encoding.PEM));return cert

def test_ca_download_requires_admin_and_only_public_certificate(client,tmp_path,monkeypatch):
    path=tmp_path/'ca.crt';cert=pem_fixture(path);monkeypatch.setattr(app,'PIHOLE_CA',path)
    monkeypatch.setenv('NWV_PIHOLE_ENABLED','1');monkeypatch.setenv('NWV_PIHOLE_HTTPS_DOMAIN','dns.example.org')
    assert client.get('/services/pihole/ca').status_code==401
    login(client);r=client.get('/services/pihole/ca');assert r.status_code==200 and r.content==path.read_bytes() and r.headers['cache-control']=='no-store'
    with patch.object(app,'call',side_effect=lambda op,**data: {'udp':True,'tcp':True} if op=='pihole_status' else {'public':'test-public','peers':{}} if op=='stats' else {'applied':len(data['peers'])}):
        assert cert.fingerprint(hashes.SHA256()).hex() in client.get('/services/pihole').text
    path.write_bytes(path.read_bytes()+b'PRIVATE KEY');assert client.get('/services/pihole/ca').status_code==404
    pem_fixture(path,ca=False);assert client.get('/services/pihole/ca').status_code==404
    pem_fixture(path,expired=True);assert client.get('/services/pihole/ca').status_code==404

def test_first_peer_is_optional_and_not_repeated(client,tmp_path,monkeypatch):
    path=tmp_path/'ca.crt';pem_fixture(path);monkeypatch.setattr(app,'PIHOLE_CA',path)
    monkeypatch.setenv('NWV_PIHOLE_ENABLED','1');monkeypatch.setenv('NWV_PIHOLE_HTTPS_DOMAIN','dns.example.org')
    with m.db() as c: c.execute("DELETE FROM settings WHERE key='pihole_admin_keys'")
    try:
        with patch.object(app,'sync') as sync:
            pid=app.first_pihole_admin();sync.assert_called_once()
            with pytest.raises(ValueError): app.first_pihole_admin()
        with m.db() as c:
            p=c.execute('SELECT * FROM peers WHERE id=?',(pid,)).fetchone();assert p['dns_mode']=='pihole' and p['routes']==str(m.SERVER)+'/32' and m.pihole_admin_keys(c)=={p['public']} and app.portal.recover(c,pid)
        login(client);assert 'DNS = '+str(m.SERVER) in client.get(f'/peers/{pid}/download').text
    finally:
        with m.db() as c: c.execute("DELETE FROM settings WHERE key='pihole_admin_keys'")

def test_revision_transition_requires_known_origin():
    mod=load('upgrade-path.py');path=ROOT/'tests/fixtures/upgrade-073.json';v='0.7.0-beta.3'
    for source in ('initial','R1'): mod.validate(path,v,v,'R2',source)
    for source in (None,'R2','R3'):
        with pytest.raises(ValueError):mod.validate(path,v,v,'R2',source)

def test_dev_manifest_is_explicit_and_does_not_override_release(tmp_path):
    r=load('pihole-ref.py');(tmp_path/'VERSION').write_text('0.7.0-beta.3');ref='ghcr.io/networldcu/networld-vpn-pihole@sha256:'+'a'*64
    dev=tmp_path/'dev-pihole-release.json';official=tmp_path/'release-images.json'
    def manifest(version):return json.dumps({'repository':'networldcu/networld-vpn','version':version,'images':{'pihole':ref}})
    dev.write_text(manifest('0.7.0-beta.2'));assert r.resolve(tmp_path)==ref
    official.write_text(manifest('0.7.0-beta.2'))
    with pytest.raises(ValueError):r.resolve(tmp_path)
    official.write_text(manifest('0.7.0-beta.3'));assert r.resolve(tmp_path)==ref
