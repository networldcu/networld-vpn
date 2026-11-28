"""Synthetic local SQLite benchmark; no network, real peers or credentials."""
import sys, pathlib, tempfile, time, statistics, json
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]/'agent'))
from ledger import Ledger
from quota import Quotas

def measure(fn, count=5):
    samples=[]
    for _ in range(count):
        t=time.perf_counter(); fn(); samples.append((time.perf_counter()-t)*1000)
    return round(statistics.median(samples),2)

def benchmark(n):
    with tempfile.TemporaryDirectory() as tmp:
        l=Ledger(pathlib.Path(tmp)/'traffic.db'); q=Quotas(l); ids={i:[f'synthetic-{i:04}'] for i in range(n)}
        with l.connect() as c:
            c.executemany('INSERT INTO hourly VALUES(?,?,?,?)',((keys[0],h*3600,1000+i,2000+i) for i,keys in ids.items() for h in range(168)))
        with l.connect() as c:
            old=lambda: c.execute('SELECT public,SUM(up),SUM(down) FROM hourly GROUP BY public').fetchall()
            new=lambda: c.execute('SELECT public,up,down FROM lifetime_totals ORDER BY public').fetchall()
            assert old()==new()
            baseline=measure(old); derived=measure(new)
            qt=measure(lambda:q.totals(c,ids))
        scoped=measure(lambda:l.summary(0,168*3600,'UTC',ids[0])); whole=measure(lambda:l.summary(0,168*3600,'UTC'))
        return {'peers':n,'hourly_rows':n*168,'original_sum_ms':baseline,'derived_sum_ms':derived,'quota_totals_ms':qt,'one_peer_history_ms':scoped,'all_history_ms':whole}

if __name__=='__main__':
    print(json.dumps([benchmark(n) for n in (100,500,1000)],indent=2))
