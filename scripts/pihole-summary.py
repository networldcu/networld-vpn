#!/usr/bin/env python3
"""Optional aggregate-only Pi-hole v6 API probe over verified private TLS.
Credentials and session are never exported, placed in argv or logged.
"""
import datetime, http.client, ipaddress, json, os, pathlib, re, socket, ssl, sys, tempfile

class PrivateConnection(http.client.HTTPSConnection):
    def __init__(self,domain,target,ca):
        super().__init__(domain,443,timeout=5,context=ssl.create_default_context(cafile=str(ca)))
        self.target=str(ipaddress.IPv4Address(target))
    def connect(self):
        sock=socket.create_connection((self.target,443),timeout=self.timeout)
        try: self.sock=self._context.wrap_socket(sock,server_hostname=self.host)
        except BaseException: sock.close(); raise

def aggregate(raw):
    q=raw['queries'];g=raw['gravity']
    fields={'total':q['total'],'blocked':q['blocked'],'domains':g['domains_being_blocked']}
    if any(type(x) is not int or not 0<=x<=2**63-1 for x in fields.values()) or fields['blocked']>fields['total']: raise ValueError('Invalid aggregate')
    return fields

def query(domain,target,ca,password):
    if not re.fullmatch(r'(?=.{1,253}$)(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?',domain): raise ValueError('Invalid domain')
    if not password or not ca.is_file() or ca.is_symlink(): raise ValueError('Missing trust or credential')
    def request(method,path,data=None,headers=None):
        conn=PrivateConnection(domain,target,ca)
        try:
            conn.request(method,path,body=json.dumps(data) if data is not None else None,headers={'Accept':'application/json','Content-Type':'application/json',**(headers or {})})
            res=conn.getresponse()
            if res.status==204: return None
            if res.status!=200: raise ValueError('Pi-hole API request rejected')
            body=res.read(131073)
            if len(body)>131072: raise ValueError('API response too large')
            return json.loads(body)
        finally: conn.close()
    session=request('POST','/api/auth',{'password':password})['session']
    sid=session.get('sid'); csrf=session.get('csrf')
    if session.get('valid') is not True or not isinstance(sid,str) or not re.fullmatch(r'[A-Za-z0-9+/=_-]{8,256}',sid): raise ValueError('Pi-hole API authentication not confirmed')
    headers={'X-FTL-SID':sid}
    if isinstance(csrf,str) and re.fullmatch(r'[A-Za-z0-9+/=_-]{8,256}',csrf): headers['X-FTL-CSRF']=csrf
    try: return aggregate(request('GET','/api/stats/summary',headers=headers))
    finally:
        try: request('DELETE','/api/auth',headers=headers)
        except (OSError,ValueError,KeyError,http.client.HTTPException): pass

def run(root,exports):
    env=dict(line.split('=',1) for line in (root/'.env').read_text().splitlines() if '=' in line and not line.startswith('#'))
    domain=env.get('NWV_PIHOLE_HTTPS_DOMAIN',''); result={'ok':False}
    if not domain: return 0
    try:
        password=env['NWV_PIHOLE_PASSWORD']
        if password.startswith("'") and password.endswith("'"): password=password[1:-1]
        result={'ok':True,**query(domain,env['NWV_PIHOLE_TARGET'],exports/'pihole-ca.crt',password)}
    except (OSError,ValueError,TypeError,KeyError,AttributeError,http.client.HTTPException): pass
    result['domain']=domain;result['utc']=datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
    fd,path=tempfile.mkstemp(prefix='.pihole-summary-',dir=exports)
    try:
        with os.fdopen(fd,'w') as f: json.dump(result,f);f.write('\n')
        os.chown(path,0,10001);os.chmod(path,0o640);os.replace(path,exports/'pihole-summary.json')
    finally:
        if os.path.exists(path): os.unlink(path)
    print('Pi-hole aggregate summary:', 'OK' if result['ok'] else 'not confirmed')
    return 0 if result['ok'] else 1

if __name__=='__main__':
    if os.geteuid()!=0: sys.exit(1)
    sys.exit(run(pathlib.Path('/opt/networld-vpn'),pathlib.Path('/var/lib/networld-vpn/exports')))
