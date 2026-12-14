"""Public release discovery. No credentials, installation, or host command execution."""
import json,re,urllib.request
REPO='networldcu/networld-vpn'
API='https://api.github.com/repos/'+REPO+'/releases?per_page=100'

def version_key(value):
    if not isinstance(value,str): return None
    m=re.fullmatch(r'v?(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)(?:-(beta|rc)\.([1-9][0-9]*))?',value)
    if not m or len(value)>50: return None
    a,b,c,stage,d=m.groups()
    return (int(a),int(b),int(c),{'beta':0,'rc':1,None:2}[stage],int(d or 0))

def compatibility(body, target, installed):
    # Machine-readable manifest embedded in release notes by official workflow.
    if not isinstance(body,str): return None
    matches=re.findall(r'^NWV_UPGRADE_COMPATIBILITY: (\{[^\r\n]{1,2000}\})$',body,re.M)
    if len(matches)!=1: return None
    try:
        data=json.loads(matches[0]); sources=data['sources']
        if data['target']!=target or not isinstance(sources,list) or len(sources)>100 or any(not isinstance(x,str) or version_key(x) is None or x.startswith('v') or version_key(x)>=version_key(target) for x in sources): return None
        return installed in sources
    except (ValueError,TypeError,KeyError): return None

def release_notes(body):
    # Untrusted GitHub text: display escaped, never render Markdown/HTML.
    if not isinstance(body,str): return ''
    lines=[line for line in body.splitlines() if not line.startswith('NWV_UPGRADE_COMPATIBILITY:')]
    return '\n'.join(lines).strip()[:1800]

def select_release(items,installed,channel):
    current=version_key(installed)
    if current is None or channel not in ('stable','beta') or not isinstance(items,list): raise ValueError('Invalid release data')
    candidates=[]
    for r in items:
        if not isinstance(r,dict) or r.get('draft'): continue
        tag=r.get('tag_name'); key=version_key(tag)
        if not key or not tag.startswith('v') or key<=current: continue
        beta=key[3]!=2
        if bool(r.get('prerelease'))!=beta or (channel=='stable' and beta): continue
        v=tag[1:]; name='networld-vpn-'+v+'.zip'
        assets=r.get('assets')
        if not isinstance(assets,list): continue
        names={a.get('name') for a in assets if isinstance(a,dict) and isinstance(a.get('name'),str)}
        prefix=name.removesuffix('.zip')
        if not {name,name+'.sha256',prefix+'.bootstrap.sh',prefix+'.security-report.zip',prefix+'.signed.sha256',prefix+'.signed.sha256.sig'}<=names: continue
        candidates.append((key,{'version':v,'beta':beta,'url':'https://github.com/'+REPO+'/releases/tag/'+tag,'compatible':compatibility(r.get('body'),v,installed),'notes':release_notes(r.get('body')),'stage':'stable' if key[3]==2 else ('rc' if key[3]==1 else 'beta')}))
    return max(candidates,key=lambda x:x[0])[1] if candidates else None

def check(installed,channel):
    request=urllib.request.Request(API,headers={'Accept':'application/vnd.github+json','User-Agent':'NETWORLD-VPN-release-check','X-GitHub-Api-Version':'2022-11-28'})
    with urllib.request.urlopen(request,timeout=8) as r:
        raw=r.read(4*1024*1024+1)
    if len(raw)>4*1024*1024: raise ValueError('Response too large')
    return select_release(json.loads(raw),installed,channel)
