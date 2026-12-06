"""Executed by host operator inside one container, no secret values in output."""
import pathlib,sqlite3,stat,json,sys,time

def check(data,service):
    name='vpn.sqlite3' if service=='panel' else 'traffic.sqlite3'
    files=('peer.key','session.key') if service=='panel' else ('server.key',)
    result={'integrity':False,'permissions':False,'bytes':0}
    try:
        result['permissions']=all((data/f).is_file() and not (data/f).is_symlink() and stat.S_IMODE((data/f).stat().st_mode)&0o077==0 for f in files)
        result['bytes']=sum((data/(name+s)).stat().st_size for s in ('','-wal','-shm') if (data/(name+s)).is_file())
        with sqlite3.connect((data/name).resolve().as_uri()+'?mode=ro',uri=True,timeout=5) as c:
            deadline=time.monotonic()+35
            c.set_progress_handler(lambda: int(time.monotonic()>=deadline),10000)
            c.execute('PRAGMA query_only=ON'); c.execute('BEGIN')
            result['integrity']=c.execute('PRAGMA quick_check').fetchall()==[('ok',)]
            if service=='agent':
                result['totals_match']=not c.execute('''WITH actual AS (SELECT public,SUM(up) AS up,SUM(down) AS down FROM hourly GROUP BY public)
                SELECT 1 FROM actual a LEFT JOIN lifetime_totals t USING(public) WHERE t.public IS NULL OR a.up!=t.up OR a.down!=t.down
                UNION ALL SELECT 1 FROM lifetime_totals t LEFT JOIN actual a USING(public) WHERE a.public IS NULL LIMIT 1''').fetchone()
    except (OSError,sqlite3.Error): pass
    return result
if __name__=='__main__':
    if len(sys.argv)!=2 or sys.argv[1] not in ('agent','panel'): sys.exit(2)
    print(json.dumps(check(pathlib.Path('/data'),sys.argv[1])))
