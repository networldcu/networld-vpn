import datetime, importlib.util, json, pathlib, sqlite3, tarfile, time
from unittest.mock import patch
import pytest
from test_panel import client, app, m
import monitor, notifications
ROOT=pathlib.Path(__file__).resolve().parents[1]

def load(name):
    spec=importlib.util.spec_from_file_location(name,ROOT/'scripts'/name); mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod);return mod

def test_revision_r1_to_r2():
    mod=load('upgrade-path.py'); v='0.7.0-beta.4'; p=ROOT/'tests/fixtures/upgrade-074.json'
    mod.validate(p,v,v,'R2','R1')
    for invalid in ('R2','initial'):
        with pytest.raises(ValueError): mod.validate(p,v,v,'R2',invalid)

def test_online_snapshot_copies_committed_wal_only(tmp_path):
    src=tmp_path/'agent';src.mkdir(); db=src/'traffic.sqlite3'
    c=sqlite3.connect(db);c.execute('PRAGMA journal_mode=WAL');c.execute('CREATE TABLE hourly(n)');c.execute('INSERT INTO hourly VALUES(1)');c.commit(); c.execute('INSERT INTO hourly VALUES(2)')
    (src/'server.key').write_text('fixture');(src/'peers.json').write_text('[]')
    try:
        out=tmp_path/'out.tar.gz';load('hot-snapshot.py').snapshot(src,out,'agent-data')
        with tarfile.open(out) as t:
            assert './traffic.sqlite3-wal' not in t.getnames(); assert './traffic.sqlite3-shm' not in t.getnames()
            data=t.extractfile('./traffic.sqlite3').read()
        restored=tmp_path/'restored.sqlite3';restored.write_bytes(data)
        with sqlite3.connect(restored) as d: assert d.execute('SELECT * FROM hourly').fetchall()==[(1,)]
        assert c.execute('SELECT * FROM hourly').fetchall()==[(1,),(2,)]
    finally: c.rollback();c.close()

@pytest.mark.parametrize('kind',['symlink','unknown-wal'])
def test_hot_snapshot_refuses_unsafe_members(tmp_path,kind):
    src=tmp_path/'data';src.mkdir();out=tmp_path/'out.tar.gz'
    if kind=='symlink': (src/'bad').symlink_to('/etc/passwd')
    else: (src/'unknown.db-wal').write_bytes(b'fixture')
    with pytest.raises(ValueError):load('hot-snapshot.py').snapshot(src,out,'caddy-data')
    assert not out.exists()

def test_hot_snapshot_rejects_changed_file(tmp_path):
    mod=load('hot-snapshot.py');src=tmp_path/'data';src.mkdir();out=tmp_path/'out.tar.gz';(src/'file').write_text('a');before=mod.files(src,())
    after=dict(before);after['file']=tuple([0]);
    with patch.object(mod,'files',side_effect=[before,after]):
        with pytest.raises(ValueError):mod.snapshot(src,out,'caddy-data')
    assert not out.exists()

def test_hot_backup_preserves_defaults_and_isolates_helper():
    s=(ROOT/'scripts/backup-hot.sh').read_text();e=(ROOT/'scripts/backup-encrypted.sh').read_text()
    assert 'docker compose stop panel' in s and 'docker compose stop\n' not in s
    assert '--network none --read-only --cap-drop ALL' in s and 'target=/source,readonly' in s
    assert 'docker compose up -d --no-deps' in s and 'ln "$TMP/bundle.tmp" "$OUT"' in s
    assert 'mode=${1:-cold}' in e and '--hot' in e and 'NWV_BACKUP_MAX_DAYS:-0' in e

def test_certificate_report_scope_age_and_schema(tmp_path):
    t='2026-11-28T00:00:00Z';now=datetime.datetime(2026,11,28,tzinfo=datetime.timezone.utc).timestamp();p=tmp_path/'pihole-cert.json'
    p.write_text(json.dumps(dict(domain='dns.example.org',utc=t,ok=True,days=29,secret='private')))
    assert monitor.pihole_certificate('dns.example.org',tmp_path,now)==dict(ok=True,days=29,utc=t)
    assert monitor.pihole_certificate('other.example.org',tmp_path,now) is None
    assert monitor.pihole_certificate('dns.example.org',tmp_path,now+49*3600) is None
    p.write_text(json.dumps(dict(domain='dns.example.org',utc=t,ok=True,days='29')))
    assert monitor.pihole_certificate('dns.example.org',tmp_path,now) is None

def test_certificate_alert_deduplicates(client):
    for _ in range(2): notifications.observe({'policies':{}},None,pihole_cert={'ok':True,'days':29})
    with m.db() as c: assert c.execute("SELECT COUNT(*) FROM notices WHERE kind='pihole_certificate'").fetchone()[0]==1
    notifications.observe({'policies':{}},None,pihole_cert={'ok':True,'days':50})
    notifications.observe({'policies':{}},None,pihole_cert={'ok':False,'days':None})
    with m.db() as c: assert c.execute("SELECT COUNT(*) FROM notices WHERE kind='pihole_certificate'").fetchone()[0]==2

def test_summary_filters_privacy_and_invalid_counts(tmp_path):
    mod=load('pihole-summary.py');r={'queries':{'total':100,'blocked':10,'private':'example.org'},'gravity':{'domains_being_blocked':300},'clients':['192.0.2.1']}
    assert mod.aggregate(r)=={'total':100,'blocked':10,'domains':300}
    r['queries']['blocked']=101
    with pytest.raises(ValueError):mod.aggregate(r)
    t='2026-11-28T00:00:00Z';now=datetime.datetime(2026,11,28,tzinfo=datetime.timezone.utc).timestamp();p=tmp_path/'pihole-summary.json'
    p.write_text(json.dumps(dict(domain='dns.example.org',utc=t,ok=True,total=100,blocked=10,domains=300,private='secret')))
    assert monitor.pihole_summary('dns.example.org',tmp_path,now)==dict(utc=t,total=100,blocked=10,domains=300)
    assert monitor.pihole_summary('dns.example.org',tmp_path,now+3601) is None
    assert monitor.pihole_summary('other.example.org',tmp_path,now) is None

def test_summary_api_logs_out_on_failure(tmp_path):
    mod=load('pihole-summary.py');ca=tmp_path/'ca.crt';ca.touch();calls=[]
    class Response:
        def __init__(self,status,data): self.status=status;self.data=data
        def read(self,n):return json.dumps(self.data).encode()
    class Connection:
        def __init__(self,*a):pass
        def request(self,method,path,**kwargs): self.method=method;calls.append((method,path,kwargs))
        def getresponse(self):
            if self.method=='POST':return Response(200,{'session':{'valid':True,'sid':'testSession123','csrf':'testToken123'}})
            if self.method=='GET':return Response(500,{})
            return Response(204,{})
        def close(self):pass
    with patch.object(mod,'PrivateConnection',Connection):
        with pytest.raises(ValueError):mod.query('dns.example.org','172.31.254.2',ca,'fixture')
    assert [c[:2] for c in calls]==[('POST','/api/auth'),('GET','/api/stats/summary'),('DELETE','/api/auth')]
    assert calls[1][2]['headers']['X-FTL-SID']=='testSession123'
