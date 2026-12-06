import contextlib, importlib.util, os, pathlib, sqlite3, stat, tarfile, tempfile
import pytest
ROOT=pathlib.Path(__file__).resolve().parents[1]
def load(name):
    s=importlib.util.spec_from_file_location(name, ROOT/'scripts'/name);m=importlib.util.module_from_spec(s);s.loader.exec_module(m);return m

def make_db(p):
    with contextlib.closing(sqlite3.connect(p)) as c:
        c.execute('PRAGMA journal_mode=WAL');c.execute('CREATE TABLE t(n)');c.execute('INSERT INTO t VALUES(7)');c.commit()
    assert not p.with_name(p.name+'-wal').exists()
    assert not p.with_name(p.name+'-shm').exists()

def verify_archive(out,name,tmp):
    with tarfile.open(out) as t:
        assert './'+name+'-wal' not in t.getnames();assert './'+name+'-shm' not in t.getnames()
        restored=tmp/'restored.sqlite3';restored.write_bytes(t.extractfile('./'+name).read())
    with contextlib.closing(sqlite3.connect(restored)) as c: assert c.execute('SELECT * FROM t').fetchall()==[(7,)]

def test_stopped_panel_wal_without_sidecars_readonly(tmp_path):
    src=tmp_path/'panel';src.mkdir();db=src/'vpn.sqlite3';make_db(db)
    before=db.read_bytes();db.chmod(0o400);src.chmod(0o500)
    try:
        out=tmp_path/'out.tar.gz';load('hot-snapshot.py').snapshot(src,out,'panel-data')
        assert db.read_bytes()==before and list(src.iterdir())==[db]
        verify_archive(out,db.name,tmp_path)
    finally: src.chmod(0o700);db.chmod(0o600)

def test_live_agent_wal_without_sidecars(tmp_path):
    src=tmp_path/'agent';src.mkdir();db=src/'traffic.sqlite3';make_db(db)
    out=tmp_path/'out.tar.gz';load('hot-snapshot.py').snapshot(src,out,'agent-data');verify_archive(out,db.name,tmp_path)

def test_live_database_owner_identity():
    if os.geteuid()!=0: pytest.skip('requires root to exercise dropping UID/GID')
    with tempfile.TemporaryDirectory(dir='/tmp') as folder:
        root=pathlib.Path(folder);root.chmod(0o711);src=root/'agent';src.mkdir(mode=0o700);outdir=root/'out';outdir.mkdir(mode=0o700)
        db=src/'traffic.sqlite3';make_db(db);os.chown(src,65534,65534);os.chown(db,65534,65534);db.chmod(0o600)
        out=outdir/'out.tar.gz';load('hot-snapshot.py').snapshot(src,out,'agent-data')
        assert stat.S_IMODE(outdir.stat().st_mode)==0o700 and db.stat().st_uid==65534
        for p in src.iterdir():assert p.stat().st_uid==65534
        verify_archive(out,db.name,root)

def test_mount_modes_and_revision_paths():
    for name in ('scripts/backup-hot.sh','tests/docker-smoke.sh'):
        s=(ROOT/name).read_text(); assert 'target=/source,readonly' in s and '[[ $vol == agent-data || $vol == pihole-data ]]' in s
        assert 'source_mount="${source_mount%,readonly}"' in s and '--mount "$source_mount"' in s
    p=ROOT/'tests/fixtures/upgrade-074.json';v='0.7.0-beta.4';m=load('upgrade-path.py')
    for rev in ('R1','R2'):m.validate(p,v,v,'R3',rev)
    for rev in ('initial','R3'):
        with pytest.raises(ValueError):m.validate(p,v,v,'R3',rev)


def test_live_database_owner_private_helper_path():
    if os.geteuid()!=0: pytest.skip('requires root to exercise dropping UID/GID')
    with tempfile.TemporaryDirectory(dir='/tmp') as folder:
        root=pathlib.Path(folder); root.chmod(0o711)
        private=root/'private'; private.mkdir(mode=0o700)
        helper=private/'hot-snapshot.py'; helper.write_bytes((ROOT/'scripts/hot-snapshot.py').read_bytes())
        spec=importlib.util.spec_from_file_location('private_snapshot',helper)
        module=importlib.util.module_from_spec(spec); spec.loader.exec_module(module)
        src=root/'agent';src.mkdir(mode=0o700);outdir=root/'out';outdir.mkdir(mode=0o700)
        db=src/'traffic.sqlite3';make_db(db);os.chown(src,65534,65534);os.chown(db,65534,65534);db.chmod(0o600)
        out=outdir/'out.tar.gz';module.snapshot(src,out,'agent-data')
        assert stat.S_IMODE(private.stat().st_mode)==0o700
        assert stat.S_IMODE(outdir.stat().st_mode)==0o700
        assert db.stat().st_uid==65534
        verify_archive(out,db.name,root)
