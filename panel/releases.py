"""Public release discovery. No credentials, installation, or host command execution."""
import json,re,urllib.request
REPO='networldcu/networld-vpn'
API='https://api.github.com/repos/'+REPO+'/releases?per_page=100'

def version_key(value):
    if not isinstance(value,str): return None
    m=re.fullmatch(r'v?(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)(?:-beta\.([1-9][0-9]*))?',value)
    if not m or len(value)>50: return None
    a,b,c,d=m.groups()
    return (int(a),int(b),int(c),d is None,int(d or 0))

def select_release(items,installed,channel):
    current=version_key(installed)
    if current is None or channel not in ('stable','beta') or not isinstance(items,list): raise ValueError('Invalid release data')
    candidates=[]
    for r in items:
        if not isinstance(r,dict) or r.get('draft'): continue
        tag=r.get('tag_name'); key=version_key(tag)
        if not key or not tag.startswith('v') or key<=current: continue
        beta=not key[3]
        if bool(r.get('prerelease'))!=beta or (channel=='stable' and beta): continue
        v=tag[1:]; name='networld-vpn-'+v+'.zip'
        assets=r.get('assets')
        if not isinstance(assets,list): continue
        names={a.get('name') for a in assets if isinstance(a,dict) and isinstance(a.get('name'),str)}
        if not {name,name+'.sha256'}<=names: continue
        candidates.append((key,{'version':v,'beta':beta,'url':'https://github.com/'+REPO+'/releases/tag/'+tag}))
    return max(candidates,key=lambda x:x[0])[1] if candidates else None

def check(installed,channel):
    request=urllib.request.Request(API,headers={'Accept':'application/vnd.github+json','User-Agent':'NETWORLD-VPN-release-check','X-GitHub-Api-Version':'2022-11-28'})
    with urllib.request.urlopen(request,timeout=8) as r:
        raw=r.read(4*1024*1024+1)
    if len(raw)>4*1024*1024: raise ValueError('Response too large')
    return select_release(json.loads(raw),installed,channel)
