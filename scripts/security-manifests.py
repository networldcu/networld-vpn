#!/usr/bin/env python3
"""Resolve exact architecture child digests from an immutable OCI index."""
import json, os, re, subprocess

def platforms(index):
    if not isinstance(index.get('manifests'),list): raise ValueError('Expected multi-platform index')
    result={}
    for m in index['manifests']:
        platform=m.get('platform',{}); arch=platform.get('architecture')
        if platform.get('os')!='linux' or arch not in ('amd64','arm64'): continue
        digest=m['digest']
        if arch in result or not re.fullmatch(r'sha256:[0-9a-f]{64}',digest): raise ValueError('Invalid or duplicate architecture')
        result[arch]=digest
    if set(result)!= {'amd64','arm64'}: raise ValueError('Missing architecture')
    return result

def main():
    for svc in ('agent','panel','caddy'):
        base='docker.io/library/caddy' if svc=='caddy' else 'ghcr.io/networldcu/networld-vpn-'+svc
        digest=os.environ[svc.upper()+'_DIGEST']
        if not re.fullmatch(r'sha256:[0-9a-f]{64}',digest): raise ValueError('Invalid index digest')
        ref=base+'@'+digest
        index=json.loads(subprocess.check_output(['docker','buildx','imagetools','inspect','--raw',ref],text=True))
        print(f'{svc}_index={ref}')
        for arch,child in platforms(index).items(): print(f'{svc}_{arch}={base}@{child}')
if __name__=='__main__': main()
