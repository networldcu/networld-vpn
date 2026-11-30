"""Synthetic SQLite page timing only; no end-to-end throughput claims."""
import json,sqlite3,sys,time,statistics
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'panel'))
from peer_listing import select

def run(n):
    c=sqlite3.connect(':memory:');c.row_factory=sqlite3.Row
    c.execute('CREATE TABLE peers(id INTEGER PRIMARY KEY,name,description,ip,public,enabled,created,category,expires,dns_mode,profile_id)')
    c.executemany('INSERT INTO peers VALUES(?,?,?,?,?,?,?,?,?,?,?)',[(i,f'Peer-{i:04d}','Test',f'10.99.{i//254}.{i%254+1}',str(i),1,'2026-01-01','Lab',0,'default',None) for i in range(1,n+1)]);c.commit()
    def measure(fn):
        results=[]
        for _ in range(30):
            t=time.perf_counter();fn();results.append((time.perf_counter()-t)*1000)
        return round(statistics.median(results),3)
    def original():return sorted([dict(r) for r in c.execute('SELECT * FROM peers')],key=lambda r:(r['name'].casefold(),r['id']))[:50]
    return {'peers':n,'old_python_median_ms':measure(original),'sql_median_ms':measure(lambda:select(c)), 'rows_loaded_old':n,'rows_loaded_new':min(50,n)}
if __name__=='__main__':print(json.dumps([run(n) for n in (10,100,500,1000)],indent=2))
