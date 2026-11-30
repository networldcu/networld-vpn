#!/usr/bin/env python3
"""Validate cold backup archives and SQLite integrity before destructive restore."""
import pathlib, sqlite3, sys, tarfile, tempfile, shutil

def validate(path, database, required):
    with tarfile.open(path,'r:gz') as t, tempfile.TemporaryDirectory() as tmp:
        members={}
        for member in t:
            name=pathlib.PurePosixPath(member.name)
            if name.is_absolute() or '..' in name.parts or not (member.isfile() or member.isdir()):
                raise ValueError('Unsafe backup member')
            if member.isfile():
                key=str(name)
                if key in members: raise ValueError('Duplicate backup member')
                members[key]=member
        if not set(required)<=members.keys(): raise ValueError('Missing required backup files')
        for name in (database,database+'-wal',database+'-shm'):
            if name in members:
                with t.extractfile(members[name]) as src, open(pathlib.Path(tmp)/name,'wb') as dst: shutil.copyfileobj(src,dst)
        with sqlite3.connect(pathlib.Path(tmp)/database) as c:
            if c.execute('PRAGMA integrity_check').fetchall()!=[('ok',)]: raise ValueError('SQLite integrity check failed')
            table='peers' if database=='vpn.sqlite3' else 'hourly'
            c.execute(f'SELECT 1 FROM {table} LIMIT 1').fetchall()

def storage(path, required=()):
    seen=set()
    with tarfile.open(path,'r:gz') as t:
        for m in t:
            n=pathlib.PurePosixPath(m.name)
            if n.is_absolute() or '..' in n.parts or not (m.isfile() or m.isdir()) or str(n) in seen:
                raise ValueError('Unsafe storage archive member')
            seen.add(str(n))
    if not set(required)<=seen: raise ValueError('Missing storage configuration')

def pihole(path, sqlite_check=False):
    storage(path, ('pihole.toml',))
    if not sqlite_check: return
    with tarfile.open(path,'r:gz') as t, tempfile.TemporaryDirectory() as tmp:
        members={str(pathlib.PurePosixPath(m.name)):m for m in t if m.isfile()}
        for name in ('gravity.db','pihole-FTL.db'):
            if name not in members: continue
            for n in (name,name+'-wal',name+'-shm'):
                if n in members:
                    with t.extractfile(members[n]) as src, open(pathlib.Path(tmp)/n,'wb') as dst: shutil.copyfileobj(src,dst)
            with sqlite3.connect(pathlib.Path(tmp)/name) as c:
                if c.execute('PRAGMA integrity_check').fetchall()!=[('ok',)]: raise ValueError('Pi-hole SQLite integrity check failed')

def main(panel,agent):
    validate(panel,'vpn.sqlite3',('vpn.sqlite3','peer.key','session.key'))
    validate(agent,'traffic.sqlite3',('traffic.sqlite3','server.key','peers.json'))
    print('Backup archives and SQLite integrity: OK')

def bundle(path):
    # Copy only the two named regular members; never extract arbitrary paths.
    with tarfile.open(path,'r:gz') as t, tempfile.TemporaryDirectory() as tmp:
        wanted={'panel-data.tar.gz','agent-data.tar.gz','.env','VERSION'}; seen=set(); optional={'pihole-data.tar.gz','caddy-data.tar.gz','caddy-config.tar.gz'}
        for member in t:
            name=str(pathlib.PurePosixPath(member.name))
            if member.isdir() and name=='.': continue
            if name not in wanted|optional: raise ValueError('Unexpected backup member')
            if not member.isfile() or name in seen: raise ValueError('Invalid nested archive')
            seen.add(name)
            with t.extractfile(member) as src, open(pathlib.Path(tmp)/name,'wb') as dst: shutil.copyfileobj(src,dst)
        if not wanted<=seen: raise ValueError('Missing nested archive')
        main(*(pathlib.Path(tmp)/n for n in ('panel-data.tar.gz','agent-data.tar.gz')))
        if 'pihole-data.tar.gz' in seen: pihole(pathlib.Path(tmp)/'pihole-data.tar.gz',sqlite_check=True)
        caddy={'caddy-data.tar.gz','caddy-config.tar.gz'}
        if caddy & seen:
            if not caddy<=seen: raise ValueError('Incomplete Caddy archive')
            for n in caddy: storage(pathlib.Path(tmp)/n)

if __name__=='__main__':
    try:
        if len(sys.argv)==3 and sys.argv[1]=='--pihole': pihole(sys.argv[2])
        elif len(sys.argv)==3 and sys.argv[1]=='--storage': storage(sys.argv[2])
        elif len(sys.argv)==3 and sys.argv[1]=='--bundle': bundle(sys.argv[2])
        else: main(*sys.argv[1:])
    except (OSError,ValueError,sqlite3.Error,tarfile.TarError) as exc: sys.exit('Backup validation failed: '+str(exc))
