"""Persistent quota periods, independently enforced by the network agent."""
import sqlite3, time
from contextlib import closing
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

PERIODS={'none','daily','weekly','monthly','custom'}
MAX=10**15

def next_boundary(period, zone, now, custom=0):
    z=ZoneInfo(zone); d=datetime.fromtimestamp(now,z)
    midnight=d.replace(hour=0,minute=0,second=0,microsecond=0)
    if period=='daily': return int((midnight+timedelta(days=1)).timestamp())
    if period=='weekly': return int((midnight+timedelta(days=7-d.weekday())).timestamp())
    if period=='monthly': return int(midnight.replace(year=d.year+(d.month==12),month=d.month%12+1,day=1).timestamp())
    if period=='custom': return custom
    return 0

def validate_policy(p, now):
    if set(p)!={'up','down','total','period','zone','custom'}: raise ValueError('policy fields')
    if any(type(p[k]) is not int or not 0<=p[k]<=MAX for k in ('up','down','total')): raise ValueError('quota range')
    if p['period'] not in PERIODS or not isinstance(p['zone'],str): raise ValueError('period')
    ZoneInfo(p['zone'])
    if type(p['custom']) is not int or (p['period']=='custom' and not now<p['custom']<=now+3660*86400): raise ValueError('custom date')
    return p

class Quotas:
    def __init__(self,ledger):
        self.ledger=ledger
        with closing(ledger.connect()) as c,c:
            c.executescript('''CREATE TABLE IF NOT EXISTS quotas(pid INTEGER PRIMARY KEY, up_limit INTEGER, down_limit INTEGER, total_limit INTEGER, period TEXT, zone TEXT, custom INTEGER, base_up INTEGER, base_down INTEGER, next_at INTEGER, blocked INTEGER DEFAULT 0);
            CREATE TABLE IF NOT EXISTS quota_bonuses(pid INTEGER, kind TEXT, amount INTEGER NOT NULL, PRIMARY KEY(pid,kind));
            CREATE TABLE IF NOT EXISTS quota_events(id INTEGER PRIMARY KEY, pid INTEGER, ts INTEGER, action TEXT, up INTEGER, down INTEGER);
            CREATE INDEX IF NOT EXISTS quota_events_pid_id ON quota_events(pid,id);''')
    def totals(self,c,identities):
        bykey={r[0]:r[1:] for r in c.execute('SELECT public,up,down FROM lifetime_totals')}
        return {pid:tuple(sum(bykey.get(k,(0,0))[i] for k in keys) for i in (0,1)) for pid,keys in identities.items()}
    def event(self,c,pid,now,action,u,d):
        c.execute('INSERT INTO quota_events(pid,ts,action,up,down) VALUES(?,?,?,?,?)',(pid,now,action,u,d))
    def set(self,pid,p,identities,now=None):
        now=int(time.time() if now is None else now); validate_policy(p,now)
        if pid not in identities: raise ValueError('unknown peer')
        with closing(self.ledger.connect()) as c,c:
            c.execute('BEGIN IMMEDIATE'); u,d=self.totals(c,identities)[pid]
            old=c.execute('SELECT period,zone,custom,base_up,base_down,next_at,blocked FROM quotas WHERE pid=?',(pid,)).fetchone()
            bu,bd=(old[3],old[4]) if old else (u,d)
            nxt=old[5] if old and tuple(old[:3])==(p['period'],p['zone'],p['custom']) else next_boundary(p['period'],p['zone'],now,p['custom'])
            c.execute('INSERT OR REPLACE INTO quotas VALUES(?,?,?,?,?,?,?,?,?,?,?)',(pid,p['up'],p['down'],p['total'],p['period'],p['zone'],p['custom'],bu,bd,nxt,old[6] if old else 0))
            # A changed period defines a new bonus scope; do not carry old grants forward.
            if old and tuple(old[:3])!=(p['period'],p['zone'],p['custom']): c.execute('DELETE FROM quota_bonuses WHERE pid=?',(pid,))
            for kind in ('up','down','total'):
                if not p[kind]: c.execute('DELETE FROM quota_bonuses WHERE pid=? AND kind=?',(pid,kind))
                else: c.execute('UPDATE quota_bonuses SET amount=MIN(amount,?) WHERE pid=? AND kind=?',(MAX-p[kind],pid,kind))
            self.event(c,pid,now,'policy',max(0,u-bu),max(0,d-bd))
    def ensure(self,pid,p,identities):
        # A repeated reconciliation must not reset a period or emit repeated events.
        with closing(self.ledger.connect()) as c:
            row=c.execute('SELECT up_limit,down_limit,total_limit,period,zone,custom FROM quotas WHERE pid=?',(pid,)).fetchone()
        if row is None or tuple(row)!=tuple(p[k] for k in ('up','down','total','period','zone','custom')): self.set(pid,p,identities)
    def reset(self,pid,identities,now=None):
        now=int(time.time() if now is None else now)
        with closing(self.ledger.connect()) as c,c:
            c.execute('BEGIN IMMEDIATE'); u,d=self.totals(c,identities)[pid]
            old=c.execute('SELECT base_up,base_down FROM quotas WHERE pid=?',(pid,)).fetchone()
            if not old: raise ValueError('no policy')
            self.event(c,pid,now,'reset',max(0,u-old[0]),max(0,d-old[1]))
            c.execute('UPDATE quotas SET base_up=?,base_down=? WHERE pid=?',(u,d,pid))
    def bonus(self,pid,kind,amount,identities,now=None):
        now=int(time.time() if now is None else now)
        if type(pid) is not int or pid not in identities or kind not in ('up','down','total') or type(amount) is not int or not 0<amount<=MAX: raise ValueError('invalid bonus')
        with closing(self.ledger.connect()) as c,c:
            c.execute('BEGIN IMMEDIATE')
            row=c.execute('SELECT up_limit,down_limit,total_limit,next_at,base_up,base_down FROM quotas WHERE pid=?',(pid,)).fetchone()
            if not row or not row[3] or row[3]<=now: raise ValueError('bonus needs active renewal period')
            base=row[('up','down','total').index(kind)]
            old=c.execute('SELECT amount FROM quota_bonuses WHERE pid=? AND kind=?',(pid,kind)).fetchone()
            total=(old[0] if old else 0)+amount
            if not base or total+base>MAX: raise ValueError('bonus exceeds supported limit or unlimited direction')
            c.execute('INSERT OR REPLACE INTO quota_bonuses VALUES(?,?,?)',(pid,kind,total))
            u,d=self.totals(c,identities)[pid]
            self.event(c,pid,now,'bonus_'+kind,max(0,u-row[4]),max(0,d-row[5]))
            return total
    def renew(self,pid,identities,now=None):
        now=int(time.time() if now is None else now)
        if type(pid) is not int or pid not in identities: raise ValueError('unknown peer')
        with closing(self.ledger.connect()) as c,c:
            c.execute('BEGIN IMMEDIATE')
            row=c.execute('SELECT period,zone,base_up,base_down,next_at FROM quotas WHERE pid=?',(pid,)).fetchone()
            if not row or row[0] not in ('daily','weekly','monthly') or row[4]<=now: raise ValueError('requires active calendar period')
            u,d=self.totals(c,identities)[pid]
            self.event(c,pid,now,'renew_early',max(0,u-row[2]),max(0,d-row[3]))
            c.execute('DELETE FROM quota_bonuses WHERE pid=?',(pid,))
            c.execute('UPDATE quotas SET base_up=?,base_down=?,next_at=? WHERE pid=?',(u,d,next_boundary(row[0],row[1],now),pid))
    def evaluate(self,identities,now=None):
        now=int(time.time() if now is None else now); out={}
        with closing(self.ledger.connect()) as c,c:
            c.execute('BEGIN IMMEDIATE'); totals=self.totals(c,identities)
            for pid,ul,dl,tl,period,zone,custom,bu,bd,nxt,old in c.execute('SELECT * FROM quotas').fetchall():
                if pid not in totals: continue
                u,d=totals[pid]; usedu=max(0,u-bu); usedd=max(0,d-bd)
                if nxt and now>=nxt:
                    self.event(c,pid,now,'renew',usedu,usedd)
                    c.execute('DELETE FROM quota_bonuses WHERE pid=?',(pid,))
                    # At a sample boundary: exact attribution within the sampling interval is not possible.
                    bu,bd=u,d; usedu=usedd=0
                    if period=='custom': period='none'; custom=0
                    nxt=next_boundary(period,zone,now,custom)
                base={'up':ul,'down':dl,'total':tl}
                bonus=dict(c.execute('SELECT kind,amount FROM quota_bonuses WHERE pid=?',(pid,)))
                ul=ul+bonus.get('up',0) if ul else 0; dl=dl+bonus.get('down',0) if dl else 0; tl=tl+bonus.get('total',0) if tl else 0
                blocked=bool((ul and usedu>=ul) or (dl and usedd>=dl) or (tl and usedu+usedd>=tl))
                if blocked!=bool(old): self.event(c,pid,now,'block' if blocked else 'unblock',usedu,usedd)
                c.execute('UPDATE quotas SET period=?,custom=?,base_up=?,base_down=?,next_at=?,blocked=? WHERE pid=?',(period,custom,bu,bd,nxt,int(blocked),pid))
                warning=any(l and n*100>=l*80 for l,n in ((ul,usedu),(dl,usedd),(tl,usedu+usedd)))
                out[pid]={'up':ul,'down':dl,'total':tl,'period':period,'zone':zone,'custom':custom,'next':nxt,'used_up':usedu,'used_down':usedd,'blocked':blocked,'warning':warning,'base_limits':base,'bonuses':bonus}
        return out
    def events(self,pid=None):
        with closing(self.ledger.connect()) as c:
            sql='SELECT pid,ts,action,up,down FROM quota_events'
            if pid is None: return [list(r) for r in c.execute(sql+' ORDER BY id DESC LIMIT 200')]
            return [list(r) for r in c.execute(sql+' WHERE pid=? ORDER BY id DESC LIMIT 100',(pid,))]
