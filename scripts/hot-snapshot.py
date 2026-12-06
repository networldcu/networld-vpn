#!/usr/bin/env python3
"""Experimental online volume snapshot; each SQLite DB is transaction-consistent.
Fail closed on changing non-DB files or unrecognized journal files.
Only run as root, with panel stopped and maintenance lock held by caller.
"""
import contextlib, os, pathlib, sqlite3, stat, shutil, subprocess, sys, tarfile, tempfile, time

DBS={'panel-data':('vpn.sqlite3',),'agent-data':('traffic.sqlite3',),
     'pihole-data':('gravity.db','pihole-FTL.db'),'caddy-data':(), 'caddy-config':()}

def files(root, dbs):
    result={}
    ignored={d+s for d in dbs for s in ('','-wal','-shm','-journal')}
    for base, dirs, names in os.walk(root,followlinks=False):
        for name in dirs+names:
            path=pathlib.Path(base)/name; rel=path.relative_to(root).as_posix()
            try: s=path.lstat()
            except FileNotFoundError:
                if rel in ignored and rel not in dbs: continue
                raise
            if not (stat.S_ISDIR(s.st_mode) or stat.S_ISREG(s.st_mode)):
                raise ValueError('Unsupported volume member: '+rel)
            if rel in ignored: continue
            if name.endswith(('-wal','-shm','-journal')): raise ValueError('Unknown SQLite companion: '+rel)
            result[rel]=(s.st_mode,s.st_uid,s.st_gid,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns) if stat.S_ISREG(s.st_mode) else (s.st_mode,s.st_uid,s.st_gid,s.st_ino)
    return result

def metadata(src,dst):
    s=src.stat(); os.chown(dst,s.st_uid,s.st_gid); os.chmod(dst,stat.S_IMODE(s.st_mode)); os.utime(dst,ns=(s.st_atime_ns,s.st_mtime_ns))

def sqlite_copy(src,dst,timeout=90,staged=False):
    deadline=time.monotonic()+timeout
    def progress(status,remaining,total):
        if time.monotonic()>deadline: raise TimeoutError('SQLite snapshot deadline exceeded')
    # Live connections are read-only at the SQLite level. A writable directory
    # is required for SQLite WAL coordination, even for a read-only connection.
    # A stopped panel instead uses a private writable copy, never its source.
    mode='rw' if staged else 'ro'
    with contextlib.closing(sqlite3.connect(src.as_uri()+'?mode='+mode,uri=True,timeout=3)) as a, contextlib.closing(sqlite3.connect(dst,timeout=3)) as b:
        a.execute('PRAGMA query_only=ON')
        a.backup(b,pages=256,progress=progress,sleep=.05)
        b.set_progress_handler(lambda: int(time.monotonic()>deadline),10000)
        if b.execute('PRAGMA integrity_check').fetchall()!=[('ok',)]: raise ValueError('SQLite integrity failure')

def db_members(src):
    result={}
    for suffix in ('','-wal','-shm','-journal'):
        p=src.with_name(src.name+suffix)
        try: st=p.lstat()
        except FileNotFoundError:
            if not suffix: raise ValueError('Missing database '+src.name)
            continue
        if not stat.S_ISREG(st.st_mode): raise ValueError('Unsafe database member '+p.name)
        result[suffix]=(st.st_dev,st.st_ino,st.st_size,st.st_mtime_ns,st.st_ctime_ns)
    return result

def database(src,dst,kind,work_root):
    info=db_members(src)
    if kind=='panel-data':
        # Caller has stopped panel; ensure bytes do not change during copying.
        # Do not copy transient SHM: SQLite rebuilds it from the copied WAL.
        with tempfile.TemporaryDirectory(dir=dst.parent) as folder:
            local=pathlib.Path(folder)/src.name
            for suffix in info:
                if suffix=='-shm': continue
                shutil.copyfile(src.with_name(src.name+suffix),local.with_name(local.name+suffix),follow_symlinks=False)
            if db_members(src)!=info: raise ValueError('Stopped panel database changed during capture')
            sqlite_copy(local,dst,staged=True)
            if db_members(src)!=info: raise ValueError('Stopped panel database changed during backup')
    else:
        st=src.stat()
        if (st.st_uid,st.st_gid)==(os.geteuid(),os.getegid()):
            sqlite_copy(src,dst)
        else:
            # Create any WAL/SHM coordination files with the DB owner's identity,
            # not root's. Only a dedicated private helper output mount is used.
            # The host's parent staging directory remains root-only throughout.
            if os.geteuid()!=0: raise PermissionError('Live database owner differs from helper user')
            original=stat.S_IMODE(work_root.stat().st_mode)
            if original!=0o700 or work_root.stat().st_uid!=0: raise ValueError('Private owner work directory required')
            with tempfile.TemporaryDirectory(dir=work_root) as folder:
                owned=pathlib.Path(folder); os.chown(owned,st.st_uid,st.st_gid)
                try:
                    os.chmod(work_root,0o711)
                    # Open the trusted helper before dropping privileges. The child
                    # reads code from an inherited descriptor, so it need not
                    # traverse a private checkout or installation directory.
                    with pathlib.Path(__file__).resolve().open('rb') as helper:
                        subprocess.run([sys.executable,'-I','-','--database-copy',str(src),str(owned/'snapshot.sqlite3')],user=st.st_uid,group=st.st_gid,extra_groups=[],check=True,timeout=105,stdin=helper)
                    shutil.copyfile(owned/'snapshot.sqlite3',dst,follow_symlinks=False)
                finally:
                    os.chmod(work_root,original)
    current=src.stat()
    if (current.st_dev,current.st_ino)!=info[''][:2]: raise ValueError('Database replaced during snapshot')
    metadata(src,dst)

def snapshot(root,out,kind):
    root=pathlib.Path(root); out=pathlib.Path(out)
    if kind not in DBS or not root.is_absolute() or not root.is_dir() or root.is_symlink(): raise ValueError('Invalid volume')
    dbs=DBS[kind]; before=files(root,dbs)
    with tempfile.TemporaryDirectory(dir=out.parent) as tmp:
        dst=pathlib.Path(tmp)/'data'; dst.mkdir()
        for rel,attrs in sorted(before.items()):
            src=root/rel; target=dst/rel
            if stat.S_ISDIR(attrs[0]): target.mkdir(parents=True,exist_ok=True)
            else:
                target.parent.mkdir(parents=True,exist_ok=True)
                shutil.copyfile(src,target,follow_symlinks=False)
                if target.is_symlink(): raise ValueError('Member changed type')
                metadata(src,target)
        for db in dbs:
            try: database(root/db,dst/db,kind,out.parent)
            except (OSError,ValueError,sqlite3.Error,subprocess.SubprocessError) as e:
                raise ValueError(f'{kind}/{db}: {e}') from e
        if files(root,dbs)!=before: raise ValueError('Volume changed during snapshot; retry or use cold backup')
        for rel,attrs in sorted(before.items(),reverse=True):
            if stat.S_ISDIR(attrs[0]): metadata(root/rel,dst/rel)
        metadata(root,dst)
        with tarfile.open(out,'x:gz') as tar: tar.add(dst,arcname='.')

if __name__=='__main__':
    try:
        if len(sys.argv)==4 and sys.argv[1]=='--database-copy':
            sqlite_copy(pathlib.Path(sys.argv[2]),pathlib.Path(sys.argv[3]))
        else: snapshot(*sys.argv[1:])
    except (OSError,ValueError,sqlite3.Error,tarfile.TarError,subprocess.SubprocessError) as e: sys.exit('Online snapshot failed: '+str(e))
