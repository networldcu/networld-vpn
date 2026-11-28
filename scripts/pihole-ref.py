#!/usr/bin/env python3
"""Read the immutable add-on reference from the matching published release kit."""
import json, pathlib, re, sys
ROOT=pathlib.Path(__file__).resolve().parents[1]
def resolve(root):
    m=json.loads((root/'release-images.json').read_text()); v=(root/'VERSION').read_text().strip()
    if m.get('repository')!='networldcu/networld-vpn' or m.get('version')!=v: raise ValueError('Release manifest mismatch')
    ref=m['images']['pihole']
    if not re.fullmatch(r'ghcr\.io/networldcu/networld-vpn-pihole@sha256:[0-9a-f]{64}',ref): raise ValueError('Invalid Pi-hole digest')
    return ref
if __name__=='__main__':
    try: print(resolve(ROOT))
    except (OSError,ValueError,KeyError,TypeError) as e: sys.exit(f'Published audited Pi-hole required: {e}')
