"""Rates from periodic samples, independent of browser and accounting totals."""
import time
from collections import deque

class Telemetry:
    def __init__(self):
        self.previous=None
        self.snapshot={"ts":None,"rates":{},"series":[]}
        self.series=deque(maxlen=12)
    def sample(self, peers, now=None, tick=None):
        now=int(time.time() if now is None else now)
        tick=time.monotonic() if tick is None else tick
        counters={k:(int(v['upload']),int(v['download'])) for k,v in peers.items()}
        rates={}; totals=None
        if self.previous:
            old, before=self.previous; dt=tick-before
            if 0<dt<=20:
                for k,(u,d) in counters.items():
                    if k in old and u>=old[k][0] and d>=old[k][1]:
                        rates[k]=[round((u-old[k][0])*8/dt/1e6,6),round((d-old[k][1])*8/dt/1e6,6)]
                if counters.keys()==old.keys()==rates.keys():
                    totals=[sum(v[i] for v in rates.values()) for i in (0,1)]
        self.previous=(counters,tick)
        self.series.append([now,*(totals if totals is not None else [None,None])])
        self.snapshot={'ts':now,'rates':rates,'series':list(self.series),'totals':totals}
        return self.snapshot
