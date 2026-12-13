"""Privileged network worker. Public keys and optional PSKs cross the restricted local socket."""
import base64, ipaddress, json, os, pathlib, socketserver, subprocess, tempfile, time, signal, socket, struct, secrets
from ledger import Ledger
from quota import Quotas, validate_policy
from telemetry import Telemetry
telemetry=Telemetry()
quota_snapshot=None
applied_policy=None

DATA = pathlib.Path('/data')
SOCK = '/run/nwv/agent.sock'
NET = ipaddress.IPv4Network(os.environ.get('VPN_NETWORK', '10.66.66.0/24'))
PORT = int(os.environ.get('VPN_PORT', '51820'))
SERVER = next(NET.hosts())

def run(*args, stdin=None):
    return subprocess.run(args, input=stdin, text=True, capture_output=True, check=True, timeout=15).stdout.strip()

def atomic(path, data):
    with tempfile.NamedTemporaryFile(mode='w', dir=path.parent, delete=False) as f:
        f.write(data); f.flush(); os.fsync(f.fileno()); name=f.name
    os.replace(name, path)
    fd=os.open(path.parent,os.O_DIRECTORY); os.fsync(fd); os.close(fd)

def key_ok(key):
    try: return isinstance(key,str) and len(base64.b64decode(key,validate=True))==32 and base64.b64encode(base64.b64decode(key)).decode()==key
    except (ValueError,TypeError): return False

def validate(peers):
    if not isinstance(peers,list) or len(peers)>4096: raise ValueError('invalid peers')
    keys=set(); ips=set()
    for p in peers:
        if not isinstance(p,dict) or not {'public','ip'}<=set(p) or set(p)-{'public','ip','psk','acl','pihole_admin'} or not key_ok(p['public']): raise ValueError('invalid peer')
        ip=ipaddress.IPv4Address(p['ip'])
        if not isinstance(p['ip'],str) or str(ip)!=p['ip']: raise ValueError('invalid address')
        if ip not in NET or ip in (NET.network_address, NET.broadcast_address,SERVER) or p['public'] in keys or ip in ips: raise ValueError('invalid or duplicate address/key')
        if 'psk' in p and (not key_ok(p['psk']) or base64.b64decode(p['psk'])==bytes(32)): raise ValueError('invalid PSK')
        if 'pihole_admin' in p and type(p['pihole_admin']) is not bool: raise ValueError('invalid Pi-hole admin permission')
        if 'acl' in p:
            if not isinstance(p['acl'],list) or not 1<=len(p['acl'])<=32: raise ValueError('invalid ACL')
            for net in p['acl']:
                if not isinstance(net,str) or str(ipaddress.IPv4Network(net))!=net: raise ValueError('invalid ACL CIDR')
        keys.add(p['public']); ips.add(ip)
    return peers

def apply(peers):
    validate(peers)
    # syncconf preserves sessions of unchanged peers. No shell or arbitrary commands.
    key=(DATA/'server.key').read_text().strip()
    conf=f'[Interface]\nPrivateKey = {key}\nListenPort = {PORT}\n'
    for p in peers:
        conf+=f"\n[Peer]\nPublicKey = {p['public']}\nAllowedIPs = {p['ip']}/32\n"
        conf+=f"PresharedKey = {p.get('psk') or base64.b64encode(bytes(32)).decode()}\n"
    # Fail closed during key/address/policy changes.
    apply_acl([])
    with tempfile.NamedTemporaryFile(mode='w',dir=DATA) as f:
        f.write(conf); f.flush(); run('wg','syncconf','wg0',f.name)
    apply_acl(peers)

def acl_rules(peers):
    validate(peers)
    rules=['*filter','-F NWV_PEER_ACL']
    target=str(ipaddress.IPv4Address(os.environ['NWV_PIHOLE_TARGET'])) if os.getenv('NWV_PIHOLE_ENABLED')=='1' else None
    # Restrict management before the ordinary per-peer ACL can return.
    if target and os.getenv('NWV_PIHOLE_HTTPS_DOMAIN'):
        for p in peers:
            if p.get('pihole_admin') is True:
                rules.append(f"-A NWV_PEER_ACL -s {p['ip']}/32 -d {target}/32 -p tcp --dport 443 -m conntrack --ctorigdst {SERVER} --ctorigdstport 443 -j RETURN")
        rules.append(f'-A NWV_PEER_ACL -d {target}/32 -p tcp --dport 443 -j DROP')
    for p in peers:
        source=p['ip']+'/32'
        if 'acl' not in p:
            rules.append(f'-A NWV_PEER_ACL -s {source} -j RETURN')
            continue
        if target:
            for proto in ('tcp','udp'):
                rules.append(f'-A NWV_PEER_ACL -s {source} -d {target}/32 -p {proto} --dport 53 -m conntrack --ctorigdst {SERVER} -j RETURN')
        for net in p['acl']: rules.append(f'-A NWV_PEER_ACL -s {source} -d {net} -j RETURN')
    rules+=['-A NWV_PEER_ACL -j DROP','COMMIT','']
    return '\n'.join(rules)

def apply_acl(peers):
    # Atomic transaction in the dedicated agent network namespace, no host rules.
    run('iptables-restore','--wait','--noflush',stdin=acl_rules(peers))

def identities(raw):
    if not isinstance(raw,dict) or len(raw)>4096: raise ValueError('invalid identities')
    result={}; used=set()
    for pid,keys in raw.items():
        if not isinstance(pid,str) or not pid.isdecimal() or not 0<int(pid)<2**63 or not isinstance(keys,list) or not keys or len(keys)>4096: raise ValueError('invalid identity')
        if any(not key_ok(k) or k in used for k in keys) or len(set(keys))!=len(keys): raise ValueError('invalid identity key')
        used.update(keys); result[int(pid)]=keys
    return result

def desired_state(raw):
    if isinstance(raw,list): return {'peers':validate(raw),'identities':{}}
    if not isinstance(raw,dict) or not {'peers','identities'}<=set(raw) or set(raw)-{'peers','identities','expiry','linked'}: raise ValueError('invalid desired state')
    peers=validate(raw['peers']); ids=identities(raw['identities'])
    allkeys={k for keys in ids.values() for k in keys}
    if any(p['public'] not in allkeys for p in peers): raise ValueError('missing identity')
    for key,until in raw.get('expiry',{}).items():
        if not isinstance(key,str) or not key.isdecimal() or int(key) not in ids or type(until) is not int or not 0<until<2**40: raise ValueError('invalid expiry')
    for key,policy in raw.get('linked',{}).items():
        if not isinstance(key,str) or not key.isdecimal() or int(key) not in ids or policy.get('period')=='custom': raise ValueError('invalid linked profile')
        validate_policy(policy,int(time.time()))
    return raw

def apply_linked(state):
    ids=identities(state['identities'])
    for pid,policy in state.get('linked',{}).items(): quotas.ensure(int(pid),policy,ids)

def enforce(sample=True):
    global quota_snapshot, applied_policy
    if sample: ledger.record(stats()['peers'])
    ids=identities(desired['identities']); q=quotas.evaluate(ids)
    denied={k for pid,keys in ids.items() if q.get(pid,{}).get('blocked') or (desired.get('expiry',{}).get(str(pid),0) and desired['expiry'][str(pid)]<=time.time()) for k in keys}
    effective=[p for p in desired['peers'] if p['public'] not in denied]
    current=stats()['peers']
    # Track the desired policy without including PSKs in stats or logs.
    import hashlib
    policy=hashlib.sha256(json.dumps(effective,sort_keys=True).encode()).digest()
    if policy!=applied_policy or {p['public']:p['ip']+'/32' for p in effective}!={k:v['allowed'] for k,v in current.items()}:
        apply(effective); applied_policy=policy; ledger.record(stats()['peers'])
    quota_snapshot=q
    return q

# Internet-only egress. Even a broad peer ACL cannot grant access to these.
# Pi-hole is the sole explicit exception, handled by the existing destination,
# interface, original-destination, port and peer authorization rules first.
EGRESS_DENY = tuple(ipaddress.IPv4Network(x) for x in (
    '0.0.0.0/8','10.0.0.0/8','100.64.0.0/10','127.0.0.0/8',
    '169.254.0.0/16','172.16.0.0/12','192.0.0.0/24','192.0.2.0/24',
    '192.168.0.0/16','198.18.0.0/15','198.51.100.0/24','203.0.113.0/24',
    '224.0.0.0/4','240.0.0.0/4','168.63.129.16/32'))


def protected_destinations(default, connected):
    raw=os.environ.get('NWV_PROTECTED_DESTINATIONS','')
    supplied=raw.split(',') if raw else []
    if len(supplied)>4096: raise ValueError('Too many protected destinations')
    nets=set(EGRESS_DENY)
    for cidr in supplied:
        net=ipaddress.IPv4Network(cidr)
        if net.prefixlen==0: raise ValueError('Invalid protected destination')
        nets.add(net)
    if default.get('gateway'):
        nets.add(ipaddress.IPv4Network(default['gateway']+'/32'))
    for route in connected:
        if route.get('dst') and route['dst']!='default':
            net=ipaddress.IPv4Network(route['dst'],strict=False)
            if net.prefixlen==0: raise ValueError('Invalid connected route')
            nets.add(net)
    return tuple(ipaddress.collapse_addresses(nets))


def configure_firewall():
    # Discover interfaces, rather than assuming Docker assigns eth0 to Internet.
    defaults=json.loads(run('ip','-j','route','show','default'))
    if len(defaults)!=1: raise RuntimeError('ambiguous default route')
    egress=defaults[0]['dev']
    # Set policy before flushing, so an error cannot open forwarding.
    run('iptables','-P','FORWARD','DROP')
    run('iptables','-F','FORWARD')
    run('iptables','-F','INPUT')
    run('iptables','-t','nat','-F','POSTROUTING')
    run('iptables','-t','nat','-F','PREROUTING')
    # The custom chain may survive an agent process restart within a container.
    try: run('iptables','-S','NWV_PEER_ACL')
    except subprocess.CalledProcessError: run('iptables','-N','NWV_PEER_ACL')
    apply_acl([])
    run('iptables','-A','FORWARD','-i','wg0','-j','NWV_PEER_ACL')
    if os.getenv('NWV_PIHOLE_ENABLED')=='1':
        target=str(ipaddress.IPv4Address(os.environ['NWV_PIHOLE_TARGET']))
        subnet=ipaddress.IPv4Network(os.environ['NWV_PIHOLE_SUBNET'])
        route=json.loads(run('ip','-j','route','get',target))[0]
        dev=route['dev']
        if ipaddress.IPv4Address(target) not in subnet or subnet.overlaps(NET) or dev in (egress,'wg0','lo') or 'gateway' in route: raise RuntimeError('invalid Pi-hole network route')
        for proto in ('udp','tcp'):
            run('iptables','-t','nat','-A','PREROUTING','-i','wg0','-s',str(NET),'-d',str(SERVER),'-p',proto,'--dport','53','-j','DNAT','--to-destination',target)
            # Only traffic originally addressed to the tunnel DNS gateway may reach Pi-hole.
            run('iptables','-A','FORWARD','-i','wg0','-o',dev,'-s',str(NET),'-d',target,'-p',proto,'--dport','53','-m','conntrack','--ctorigdst',str(SERVER),'-j','ACCEPT')
        if os.getenv('NWV_PIHOLE_HTTPS_DOMAIN'):
            run('iptables','-t','nat','-A','PREROUTING','-i','wg0','-s',str(NET),'-d',str(SERVER),'-p','tcp','--dport','443','-j','DNAT','--to-destination',target)
            run('iptables','-A','FORWARD','-i','wg0','-o',dev,'-s',str(NET),'-d',target,'-p','tcp','--dport','443','-m','conntrack','--ctorigdst',str(SERVER),'--ctorigdstport','443','-j','ACCEPT')
        run('iptables','-A','FORWARD','-i',dev,'-o','wg0','-d',str(NET),'-m','conntrack','--ctstate','ESTABLISHED,RELATED','-j','ACCEPT')
        run('iptables','-t','nat','-A','POSTROUTING','-s',str(NET),'-d',target,'-o',dev,'-j','MASQUERADE')
        run('iptables','-A','FORWARD','-i','wg0','-d',str(subnet),'-j','DROP')
    connected=json.loads(run('ip','-j','-4','route','show','dev',egress,'scope','link'))
    for network in protected_destinations(defaults[0],connected):
        run('iptables','-A','FORWARD','-i','wg0','-o',egress,'-d',str(network),'-j','DROP')
    run('iptables','-A','FORWARD','-i','wg0','-o',egress,'-s',str(NET),'-j','ACCEPT')
    run('iptables','-A','FORWARD','-i',egress,'-o','wg0','-d',str(NET),'-m','conntrack','--ctstate','ESTABLISHED,RELATED','-j','ACCEPT')
    run('iptables','-t','nat','-A','POSTROUTING','-s',str(NET),'-o',egress,'-j','MASQUERADE')
    run('iptables','-A','INPUT','-i','wg0','-j','DROP')

def pihole_status():
    result={'udp':False,'tcp':False}
    if os.getenv('NWV_PIHOLE_ENABLED')!='1': return result
    addr=str(ipaddress.IPv4Address(os.environ['NWV_PIHOLE_TARGET']))
    query=secrets.token_bytes(2)+b'\x01\x00\x00\x01\x00\x00\x00\x00\x00\x00\x07example\x03org\x00\x00\x01\x00\x01'
    def valid(data):
        return len(data)>=12 and data[:2]==query[:2] and bool(data[2]&128) and not(data[3]&15) and int.from_bytes(data[6:8],'big')>0
    for proto,kind in [('udp',socket.SOCK_DGRAM),('tcp',socket.SOCK_STREAM)]:
        try:
            with socket.socket(socket.AF_INET,kind) as sock:
                sock.settimeout(1.5); sock.connect((addr,53))
                if proto=='udp': sock.send(query); answer=sock.recv(4096)
                else:
                    sock.sendall(struct.pack('!H',len(query))+query)
                    with sock.makefile('rb') as f:
                        size=struct.unpack('!H',f.read(2))[0]; answer=f.read(size) if size<=4096 else b''
                result[proto]=valid(answer)
        except (OSError,struct.error): pass
    return result

def init():
    global ledger, quotas, desired
    os.umask(0o077)
    ledger=Ledger(DATA/'traffic.sqlite3')
    quotas=Quotas(ledger)
    seed=DATA/'legacy-traffic.json'
    if seed.exists():
        legacy=json.loads(seed.read_text())
        ledger.record(legacy['peers'],legacy['ts'],seed=True)
        seed.unlink()
    # The interface is recreated on startup; never compare its counters to the old epoch.
    ledger.reset_epoch()
    if not (DATA/'server.key').exists(): atomic(DATA/'server.key',run('wg','genkey')+'\n')
    if subprocess.run(['ip','link','show','wg0'],capture_output=True).returncode==0: run('ip','link','delete','wg0')
    run('ip','link','add','wg0','type','wireguard')
    run('ip','address','add',f'{SERVER}/{NET.prefixlen}','dev','wg0')
    run('wg','set','wg0','private-key',str(DATA/'server.key'),'listen-port',str(PORT))
    configure_firewall()
    state=DATA/'peers.json'
    desired=desired_state(json.loads(state.read_text())) if state.exists() else {'peers':[],'identities':{}}
    apply_linked(desired)
    enforce()
    run('ip','link','set','wg0','up')

def stats():
    rows=run('wg','show','wg0','dump').splitlines()
    result={}
    for line in rows[1:]:
        p=line.split('\t'); result[p[0]]={'allowed':p[3],'handshake':int(p[4]),'upload':int(p[5]),'download':int(p[6])}
    return {'public':run('wg','show','wg0','public-key'),'peers':result}

accounting_state={'status':'unknown','since':None}

class Handler(socketserver.StreamRequestHandler):
    def handle(self):
        global desired
        self.request.settimeout(10)
        try:
            line=self.rfile.readline(1048577)
            if not line or len(line)>1048576: raise ValueError('request too large')
            req=json.loads(line)
            if req=={'op':'accounting_status'}: result=dict(accounting_state)
            elif req=={'op':'stats'}: result={**stats(),'telemetry':telemetry.snapshot,'quota_snapshot':quota_snapshot,'accounting':dict(accounting_state)}
            elif req=={'op':'pihole_status'}: result=pihole_status()
            elif req=={'op':'audit_events'}:
                result={'events':quotas.events()}
            elif isinstance(req,dict) and set(req)=={'op','pid'} and req['op']=='peer_view':
                pid=req['pid']; ids=identities(desired['identities'])
                if type(pid) is not int or pid not in ids or quota_snapshot is None: raise ValueError('unknown peer or unconfirmed quota')
                result={'quota':quota_snapshot.get(pid),'activity':ledger.activity(ids[pid]),'events':quotas.events(pid=pid),'sample':telemetry.snapshot.get('ts')}
            elif req=={'op':'diagnostics'}:
                state=stats(); sample=ledger.summary(0,1); result={'forwarding':pathlib.Path('/proc/sys/net/ipv4/ip_forward').read_text().strip()=='1','port':int(run('wg','show','wg0','listen-port')),'peer_count':len(state['peers']),'recent_count':sum(1 for v in state['peers'].values() if v['handshake'] and 0<=time.time()-v['handshake']<=180),'last_sample':sample['last_sample'],'nat_rule':any('MASQUERADE' in r and str(NET) in r for r in run('iptables','-t','nat','-S','POSTROUTING').splitlines()),'forward_rules':sum(1 for r in run('iptables','-S','FORWARD').splitlines() if '-j ACCEPT' in r)}
            elif isinstance(req,dict) and set(req) in ({'op','start','end'},{'op','start','end','zone','keys'}) and req['op']=='history':
                start,end=req['start'],req['end']
                if type(start) is not int or type(end) is not int or not 0<=start<end or end-start>367*86400: raise ValueError('invalid period')
                keys=req.get('keys'); zone=req.get('zone')
                if keys is not None and (not isinstance(keys,list) or len(keys)>4096 or not all(key_ok(k) for k in keys)): raise ValueError('invalid filter')
                result=ledger.summary(start,end,zone,keys)
            elif isinstance(req,dict) and {'op','peers','identities'}<=set(req) and set(req)<={'op','peers','identities','expiry','linked'} and req['op']=='sync':
                state=desired_state({k:v for k,v in req.items() if k!='op'})
                ledger.record(stats()['peers'])
                atomic(DATA/'peers.json',json.dumps(state)); desired=state
                apply_linked(state)
                result={'applied':len(state['peers']),'quotas':enforce(False)}
            elif req=={'op':'quotas'}:
                result={'policies':enforce(),'events':quotas.events()}
            elif isinstance(req,dict) and set(req)=={'op','pid','policy'} and req['op']=='quota_set':
                ledger.record(stats()['peers']); quotas.set(req['pid'],req['policy'],identities(desired['identities'])); result=enforce(False)
            elif isinstance(req,dict) and set(req)=={'op','pid'} and req['op']=='quota_reset':
                ledger.record(stats()['peers']); quotas.reset(req['pid'],identities(desired['identities'])); result=enforce(False)
            elif isinstance(req,dict) and set(req)=={'op','pid','kind','amount'} and req['op']=='quota_bonus':
                ledger.record(stats()['peers']); quotas.bonus(req['pid'],req['kind'],req['amount'],identities(desired['identities'])); result=enforce(False)
            elif isinstance(req,dict) and set(req)=={'op','pid'} and req['op']=='quota_renew':
                ledger.record(stats()['peers']); quotas.renew(req['pid'],identities(desired['identities'])); result=enforce(False)
            else: raise ValueError('invalid operation')
            out={'ok':True,'result':result}
        except Exception as exc:
            print('agent request failed:',type(exc).__name__,flush=True); out={'ok':False,'error':'agent operation failed'}
        self.wfile.write(json.dumps(out).encode()+b'\n')

class AccountingServer(socketserver.UnixStreamServer):
    next_sample=0
    def service_actions(self):
        if time.monotonic()>=self.next_sample:
            self.next_sample=time.monotonic()+5
            try:
                enforce()
                telemetry.sample(stats()['peers'])
                accounting_state.update(status='ok',since=None)
            except Exception as exc:
                if accounting_state['status'] not in ('failed','fail_closed_error'): accounting_state['since']=int(time.time())
                accounting_state['status']='failed'
                telemetry.previous=None
                telemetry.series.clear()
                telemetry.snapshot={'ts':None,'rates':{},'series':[]}
                print('traffic/quota sample failed:',type(exc).__name__,flush=True)
                # Fail closed if accounting cannot be trusted. Retry on next sample.
                try: apply([])
                except Exception:
                    accounting_state['status']='fail_closed_error'
                    print('fail-closed apply failed',flush=True)

def stop(signum,frame):
    raise SystemExit(0)

if __name__=='__main__':
    init()
    if os.path.exists(SOCK): os.unlink(SOCK)
    signal.signal(signal.SIGTERM,stop)
    signal.signal(signal.SIGINT,stop)
    with AccountingServer(SOCK,Handler) as server:
        os.chown(SOCK,0,10001); os.chmod(SOCK,0o660)
        os.chmod('/run/nwv',0o755)
        try: server.serve_forever()
        finally:
            try: ledger.record(stats()['peers'])
            except Exception as exc: print('final sample failed:',type(exc).__name__,flush=True)
