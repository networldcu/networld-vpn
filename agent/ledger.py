"""Persistent transfer accounting. UTC hour buckets, monotonic byte deltas."""
import sqlite3, time
from contextlib import closing

class Ledger:
    def __init__(self,path):
        self.path=path
        with closing(self.connect()) as c, c:
            c.executescript('''CREATE TABLE IF NOT EXISTS baseline(public TEXT PRIMARY KEY, up INTEGER NOT NULL, down INTEGER NOT NULL);
            CREATE TABLE IF NOT EXISTS hourly(public TEXT NOT NULL, hour INTEGER NOT NULL, up INTEGER NOT NULL, down INTEGER NOT NULL, PRIMARY KEY(public,hour));
            CREATE TABLE IF NOT EXISTS metadata(key TEXT PRIMARY KEY,value TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS handshakes(public TEXT NOT NULL, ts INTEGER NOT NULL, PRIMARY KEY(public,ts));
            CREATE INDEX IF NOT EXISTS handshakes_ts ON handshakes(ts);''')
        # Rebuild derived totals on start, in one transaction. The original hourly ledger
        # remains authoritative; rollback to earlier code leaves it intact.
        with closing(self.connect()) as c,c:
            c.execute('BEGIN IMMEDIATE')
            c.execute('CREATE TABLE IF NOT EXISTS lifetime_totals(public TEXT PRIMARY KEY, up INTEGER NOT NULL, down INTEGER NOT NULL)')
            c.execute('DELETE FROM lifetime_totals')
            c.execute('INSERT INTO lifetime_totals SELECT public,SUM(up),SUM(down) FROM hourly GROUP BY public')
            c.execute('CREATE INDEX IF NOT EXISTS hourly_hour ON hourly(hour)')
            c.execute("""CREATE TRIGGER IF NOT EXISTS hourly_total_insert AFTER INSERT ON hourly BEGIN
                INSERT INTO lifetime_totals VALUES(NEW.public,NEW.up,NEW.down) ON CONFLICT(public) DO UPDATE SET up=up+NEW.up,down=down+NEW.down; END""")
            c.execute("""CREATE TRIGGER IF NOT EXISTS hourly_total_update AFTER UPDATE OF up,down ON hourly BEGIN
                UPDATE lifetime_totals SET up=up+NEW.up-OLD.up,down=down+NEW.down-OLD.down WHERE public=NEW.public; END""")
            c.execute("""CREATE TRIGGER IF NOT EXISTS hourly_total_delete AFTER DELETE ON hourly BEGIN
                UPDATE lifetime_totals SET up=up-OLD.up,down=down-OLD.down WHERE public=OLD.public; DELETE FROM lifetime_totals WHERE public=OLD.public AND NOT EXISTS(SELECT 1 FROM hourly WHERE public=OLD.public); END""")
    def connect(self):
        c=sqlite3.connect(self.path,timeout=10)
        c.execute('PRAGMA journal_mode=WAL'); c.execute('PRAGMA synchronous=FULL')
        return c
    def reset_epoch(self):
        with closing(self.connect()) as c,c: c.execute('DELETE FROM baseline')
    def record(self,peers,now=None,seed=False):
        now=int(time.time() if now is None else now); hour=now-now%3600
        with closing(self.connect()) as c,c:
            c.execute('BEGIN IMMEDIATE')
            if seed and c.execute("SELECT 1 FROM metadata WHERE key='legacy_import'").fetchone(): return
            old={r[0]:r[1:] for r in c.execute('SELECT public,up,down FROM baseline')}
            for pub,p in peers.items():
                u,d=int(p['upload']),int(p['download']); ou,od=old.get(pub,(0,0))
                if min(u,d)<0: raise ValueError('negative counter')
                hs=int(p.get('handshake',0))
                if not seed and now-90*86400<=hs<=now and hs>0:
                    c.execute('INSERT OR IGNORE INTO handshakes VALUES(?,?)',(pub,hs))
                du=u-ou if u>=ou else u; dd=d-od if d>=od else d
                if du or dd:
                    c.execute('INSERT INTO hourly VALUES(?,?,?,?) ON CONFLICT(public,hour) DO UPDATE SET up=up+excluded.up,down=down+excluded.down',(pub,hour,du,dd))
                c.execute('INSERT INTO baseline VALUES(?,?,?) ON CONFLICT(public) DO UPDATE SET up=excluded.up,down=excluded.down',(pub,u,d))
            for pub in old.keys()-peers.keys(): c.execute('DELETE FROM baseline WHERE public=?',(pub,))
            c.execute("INSERT INTO metadata VALUES('last_sample',?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",(str(now),))
            if seed: c.execute("INSERT INTO metadata VALUES('legacy_import','1')")
            else: c.execute('DELETE FROM handshakes WHERE ts<?',(now-90*86400,))
    def activity(self,keys):
        wanted=set(keys)
        with closing(self.connect()) as c:
            # Filter before limiting, without exceeding SQLite bound parameter limits.
            if not wanted: return []
            c.execute('CREATE TEMP TABLE wanted(public TEXT PRIMARY KEY)')
            c.executemany('INSERT INTO wanted VALUES(?)',[(k,) for k in wanted])
            return [r[0] for r in c.execute('SELECT DISTINCT h.ts FROM handshakes h JOIN wanted w ON w.public=h.public ORDER BY h.ts DESC LIMIT 100')]
    def summary(self,start,end,zone=None,keys=None):
        with closing(self.connect()) as c:
            c.execute('BEGIN')
            totals=[list(r) for r in c.execute('SELECT public,up,down FROM lifetime_totals ORDER BY public')]
            if zone is not None and keys is not None:
                c.execute('CREATE TEMP TABLE selected_keys(public TEXT PRIMARY KEY)')
                c.executemany('INSERT INTO selected_keys VALUES(?)',[(k,) for k in set(keys)])
                totals=[list(r) for r in c.execute('SELECT t.public,t.up,t.down FROM selected_keys k JOIN lifetime_totals t ON t.public=k.public ORDER BY t.public')]
            selected=[] if zone is not None else [list(r) for r in c.execute('SELECT public,SUM(up),SUM(down) FROM hourly WHERE hour>=? AND hour<? GROUP BY public',(start,end))]
            # UTC daily aggregates; payload bounded by validated range.
            days=[] if zone is not None else [list(r) for r in c.execute('SELECT hour-hour%86400,SUM(up),SUM(down) FROM hourly WHERE hour>=? AND hour<? GROUP BY 1 ORDER BY 1',(start,end))]
            last=c.execute("SELECT value FROM metadata WHERE key='last_sample'").fetchone()
            if zone is not None:
                from datetime import datetime
                from zoneinfo import ZoneInfo
                z=ZoneInfo(zone); wanted=set(keys) if keys is not None else None
                grouped={}; sel={}; totals=[r for r in totals if wanted is None or r[0] in wanted]
                # Legacy UTC hourly buckets are assigned by their start, not individual packet time.
                sql='SELECT h.public,h.hour,h.up,h.down FROM hourly h WHERE h.hour>=? AND h.hour<?' if keys is None else 'SELECT h.public,h.hour,h.up,h.down FROM selected_keys k CROSS JOIN hourly h ON h.public=k.public WHERE h.hour>=? AND h.hour<?'
                for pub,h,u,d in c.execute(sql,(start,end)):
                    if wanted is not None and pub not in wanted: continue
                    day=datetime.fromtimestamp(h,z).date().isoformat()
                    prev=grouped.get(day,(0,0)); grouped[day]=(prev[0]+u,prev[1]+d)
                    prev=sel.get(pub,(0,0)); sel[pub]=(prev[0]+u,prev[1]+d)
                selected=[[k,*v] for k,v in sel.items()]; days=[[k,*v] for k,v in sorted(grouped.items())]
        return {'totals':totals,'selected':selected,'days':days,'last_sample':int(last[0]) if last else None}
