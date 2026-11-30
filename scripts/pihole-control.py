#!/usr/bin/env python3
"""Socket-activated, password-only host broker. No shell or arbitrary Docker arguments."""
import json, os, re, socket, stat, struct, subprocess
from pathlib import Path

ROOT=Path('/opt/networld-vpn')

def parse(line):
    if not line or len(line)>512 or not line.endswith(b'\n'): raise ValueError('invalid request')
    obj=json.loads(line)
    if not isinstance(obj,dict) or set(obj)!={'op','password'} or obj['op']!='password' or not isinstance(obj['password'],str) or not re.fullmatch(r'[A-Za-z0-9_@#!%+=.,:?-]{12,128}',obj['password']): raise ValueError('invalid operation')
    return obj['password']

def trusted(path):
    st=path.lstat()
    return st.st_uid==0 and not st.st_mode & 0o022 and not stat.S_ISLNK(st.st_mode)

def change(password):
    if any(not trusted(p) for p in (ROOT,ROOT/'scripts',ROOT/'scripts/pihole.sh',ROOT/'.env')): return False
    if not (ROOT/'REVISION').is_file(): return False
    rev=(ROOT/'REVISION').read_text().strip()
    if rev not in ('R1','R2','R3','R4') and not (rev=='initial' and (ROOT/'VERSION').is_file() and (ROOT/'VERSION').read_text().strip()=='0.7.0-beta.4'): return False
    # Password through stdin only; suppress output, never log credentials.
    proc=subprocess.run(['/bin/bash',str(ROOT/'scripts/pihole.sh'),'password'],cwd=ROOT,input=f'{password}\n{password}\nPASSWORD\n',text=True,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,env={'PATH':'/usr/sbin:/usr/bin:/sbin:/bin','HOME':'/root','LANG':'C.UTF-8'},check=False)
    return proc.returncode==0

def main():
    with socket.socket(fileno=0) as conn:
        conn.settimeout(5)
        try:
            _,uid,_=struct.unpack('3i',conn.getsockopt(socket.SOL_SOCKET,socket.SO_PEERCRED,struct.calcsize('3i')))
            if uid!=10001: raise PermissionError('unexpected client')
            with conn.makefile('rb') as f: password=parse(f.readline(513))
            ok=change(password)
        except (OSError,ValueError,TypeError,subprocess.SubprocessError): ok=False
        try: conn.sendall(json.dumps({'ok':ok}).encode()+b'\n')
        except OSError: pass

if __name__=='__main__': main()
