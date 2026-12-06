import importlib.util, io, json, sqlite3, tarfile, time
from pathlib import Path
from unittest.mock import patch
import pytest
from test_panel import app,m,client,login
import peer_listing,notifications,monitor
ROOT=Path(__file__).resolve().parents[1]

def load(name):
    s=importlib.util.spec_from_file_location(name,ROOT/'scripts'/name); x=importlib.util.module_from_spec(s);s.loader.exec_module(x);return x

def sample_db(n):
    c=sqlite3.connect(':memory:');c.row_factory=sqlite3.Row
    c.execute('CREATE TABLE peers(id INTEGER PRIMARY KEY,name,description,ip,public,enabled,created,category,expires,dns_mode,profile_id)')
    c.executemany('INSERT INTO peers VALUES(?,?,?,?,?,?,?,?,?,?,?)',[(i,f'Peer-{i:04d}','Árbol %_' if i==1 else 'Test',f'10.99.{i//254}.{i%254+1}',str(i),i%2,'2026-01-01','Lab' if i%2 else '',i if i%3==0 else 0,'default',None) for i in range(1,n+1)])
    c.commit();return c

@pytest.mark.parametrize('n',[10,100,500,1000])
def test_sql_paging_preserves_rows_and_order(n):
    with sample_db(n) as c:
        got=[]
        for p in range(1,(n+49)//50+1):
            rows,info=peer_listing.select(c,page=p);assert len(rows)<=50 and info['total']==n;got.extend(r['id'] for r in rows)
        assert got==list(range(1,n+1))
        rows,info=peer_listing.select(c,qtext='ÁRBOL %_');assert [r['id'] for r in rows]==[1]
        rows,info=peer_listing.select(c,category='Lab',status='enabled',dns_mode='default');assert info['total']==(n+1)//2 and all(r['enabled']==1 for r in rows)
        rows,info=peer_listing.select(c,status='expired',now=100000);assert info['total']==n//3
        rows,info=peer_listing.select(c,sort='ip');assert rows[0]['id']==1
        rows,info=peer_listing.select(c,page=999999);assert info['page']==info['pages']

def test_upgrade_from_validated_beta3():
    mod=load('upgrade-path.py');p=ROOT/'tests/fixtures/upgrade-074.json'
    mod.validate(p,'0.7.0-beta.3','0.7.0-beta.4')
    with pytest.raises(ValueError):mod.validate(p,'0.7.0-beta.4','0.7.0-beta.4')

def test_dns_alert_dedup(client):
    notifications.observe({'policies':{}},None,dns=False);notifications.observe({'policies':{}},None,dns=False)
    with m.db() as c: assert c.execute("SELECT count(*) FROM notices WHERE kind='pihole_dns'").fetchone()[0]==1
    notifications.observe({'policies':{}},None,dns=True);notifications.observe({'policies':{}},None,dns=False)
    with m.db() as c: assert c.execute("SELECT count(*) FROM notices WHERE kind='pihole_dns'").fetchone()[0]==2

def test_maintenance_failure_and_backup_status_are_sanitized(tmp_path):
    (tmp_path/'upgrade-history.json').write_text(json.dumps([dict(stamp='20261128T000000Z',source='0.7.0-beta.3',target='0.7.0-beta.4',status='failed',phase='verify',secret='private')]))
    (tmp_path/'backup-verify.json').write_text(json.dumps(dict(status='ok',utc='2026-11-28T00:00:00Z',secret='private')))
    r=monitor.maintenance(tmp_path,tmp_path);assert r['history'][0]['status']=='failed' and r['backup_verify']['status']=='ok' and 'private' not in json.dumps(r)

def test_storage_archive_rejects_unsafe_members(tmp_path):
    v=load('validate-backup.py');p=tmp_path/'caddy.tar.gz'
    for name,valid in [('certificates/leaf.crt',True),('../secret',False),('/root/private',False)]:
        with tarfile.open(p,'w:gz') as t:
            b=b'fixture';i=tarfile.TarInfo(name);i.size=len(b);t.addfile(i,io.BytesIO(b))
        if valid:v.storage(p)
        else:
            with pytest.raises(ValueError):v.storage(p)

def test_live_history_cache_is_bounded_and_not_used_by_portal(client):
    import asyncio
    raw={'totals':[],'selected':[],'days':[],'last_sample':int(time.time())}
    app._history_cache.clear()
    with patch.object(app,'call',return_value=raw) as f:
        async def run():
            await app.history_data(zone='UTC',cache=True);await app.history_data(zone='UTC',cache=True)
            assert sum(x.args[0]=='history' for x in f.call_args_list)==1
            await app.history_data(zone='UTC',filter_id=1,cache=True);assert sum(x.args[0]=='history' for x in f.call_args_list)==2
            await app.history_data(zone='UTC');assert sum(x.args[0]=='history' for x in f.call_args_list)==3
        asyncio.run(run())
    app._history_cache.clear()

def test_strict_http_failure_blocks_upgrade(tmp_path,monkeypatch):
    import os,subprocess
    (tmp_path/'VERSION').write_text('0.7.0-beta.4\n')
    (tmp_path/'.env').write_text('PANEL_DOMAIN=vpn.example.org\nNWV_TLS_MODE=local\nPANEL_HTTPS_PORT=8443\n')
    scripts=tmp_path/'scripts';scripts.mkdir();(scripts/'host-zone.sh').write_text('echo UTC\n');(scripts/'maintenance-probe.py').write_text('# fixture\n');(scripts/'bounded-exec.py').write_text((ROOT/'scripts/bounded-exec.py').read_text())
    bin=tmp_path/'bin';bin.mkdir()
    for name,body in {'docker':'''case "$*" in
*ip_forward*) echo 1;;
*'python -c # fixture panel'*|*'python -c # fixture agent'*) echo '{"integrity":true,"permissions":true,"totals_match":true}';;
esac
exit 0''','curl':'printf "%s" "$HTTP_RESULT"','getent':'exit 0','ip':'exit 0'}.items():
        p=bin/name;p.write_text('#!/bin/bash\n'+body+'\n');p.chmod(0o755)
    script=tmp_path/'verify.sh';script.write_text((ROOT/'scripts/verify.sh').read_text().replace('cd /opt/networld-vpn','cd "'+str(tmp_path)+'"'))
    def check(code,strict=True,allow=False):
        env={**os.environ,'PATH':str(bin)+':'+os.environ['PATH'],'HTTP_RESULT':str(code),'NWV_VERIFY_ALLOW_403':str(int(allow))}
        return subprocess.run(['bash',str(script)]+(['--strict'] if strict else []),env=env,capture_output=True).returncode
    assert check(200)==0 and check(500)!=0 and check(403)!=0 and check(403,allow=True)==0 and check(500,strict=False)==0
