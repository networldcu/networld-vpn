"""SQL pagination for static peer criteria; dynamic status/usage stays in live aggregator."""
from urllib.parse import urlencode
import ipaddress
FIELDS='id,name,description,ip,public,enabled,created,category,expires,dns_mode,profile_id'

def select(c,category='',qtext='',status='',dns_mode='',sort='name',page=1,now=0):
    c.create_function('nwv_fold',1,lambda v:str(v).casefold(),deterministic=True)
    c.create_function('nwv_ipv4',1,lambda v:int(ipaddress.IPv4Address(v)),deterministic=True)
    clauses=[]; args=[]
    def add(sql,*values): clauses.append(sql);args.extend(values)
    if category: add('category=?',category)
    needle=qtext[:160].strip().casefold()
    if needle: add('('+' OR '.join(f'instr(nwv_fold({k}),?)>0' for k in ('name','ip','description','category'))+')',*[needle]*4)
    if dns_mode in ('pihole','default','custom'): add('dns_mode=?',dns_mode)
    if status in ('enabled','disabled'): add('enabled=?',int(status=='enabled'))
    elif status=='expired': add('expires>0 AND expires<=?',now)
    where=' WHERE '+' AND '.join(clauses) if clauses else ''
    order={'name':'nwv_fold(name),id','created':'created DESC,id DESC','expiry':'CASE WHEN expires=0 THEN 9223372036854775807 ELSE expires END,id','ip':'nwv_ipv4(ip),id'}.get(sort,'nwv_fold(name),id')
    params=dict(category=category,qtext=qtext[:160].strip(),status=status,dns_mode=dns_mode,sort=sort)
    if not c.in_transaction: c.execute('BEGIN')
    total=c.execute('SELECT count(*) FROM peers'+where,args).fetchone()[0]
    pages=max(1,(total+49)//50); page=max(1,min(page,pages))
    def url(n): return '?'+urlencode({**params,'page':n})
    info={'page':page,'pages':pages,'total':total,'prev':url(page-1) if page>1 else None,'next':url(page+1) if page<pages else None}
    rows=[dict(r) for r in c.execute('SELECT '+FIELDS+' FROM peers'+where+' ORDER BY '+order+' LIMIT ? OFFSET ?',(*args,50,(page-1)*50))]
    return rows,info
