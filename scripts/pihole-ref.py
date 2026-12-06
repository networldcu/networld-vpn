#!/usr/bin/env python3
"""Resolve the immutable Pi-hole image from the official release manifest."""
import json, pathlib, re, sys
ROOT=pathlib.Path(__file__).resolve().parents[1]
PROD='ghcr.io/networldcu/networld-vpn-pihole'
DIGEST=r'sha256:[0-9a-f]{64}'
def valid_ref(ref, repository):
    return isinstance(ref,str) and bool(re.fullmatch(re.escape(repository)+'@'+DIGEST,ref))
def resolve(root):
    v=(root/'VERSION').read_text().strip()
    m=json.loads((root/'release-images.json').read_text())
    if m.get('repository')!='networldcu/networld-vpn' or m.get('version')!=v:
        raise ValueError('Release manifest mismatch')
    ref=m['images']['pihole']
    if not valid_ref(ref,PROD): raise ValueError('Invalid production Pi-hole digest')
    return ref
if __name__=='__main__':
    try: print(resolve(ROOT))
    except (OSError,ValueError,KeyError,TypeError,AttributeError) as e: sys.exit(f'Audited matching Pi-hole image required: {e}')
