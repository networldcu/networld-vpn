#!/usr/bin/env python3
"""Read the immutable add-on reference from the matching published release kit."""
import json, pathlib, re, sys
ROOT=pathlib.Path(__file__).resolve().parents[1]
def resolve(root):
    source=root/'release-images.json'; v=(root/'VERSION').read_text().strip()
    if not source.exists() and (root/'dev-pihole-release.json').is_file():
        # Source-kit lab only: explicit copy from verified published beta.2 kit.
        # The add-on image must pass the same current scans before deployment.
        if v not in ('0.7.0-beta.3','0.7.0-beta.4'): raise ValueError('Invalid DEV version')
        source=root/'dev-pihole-release.json'; v='0.7.0-beta.2'
    m=json.loads(source.read_text())
    if m.get('repository')!='networldcu/networld-vpn' or m.get('version')!=v: raise ValueError('Release manifest mismatch')
    ref=m['images']['pihole']
    if not re.fullmatch(r'ghcr\.io/networldcu/networld-vpn-pihole@sha256:[0-9a-f]{64}',ref): raise ValueError('Invalid Pi-hole digest')
    return ref
if __name__=='__main__':
    try: print(resolve(ROOT))
    except (OSError,ValueError,KeyError,TypeError) as e: sys.exit(f'Published audited Pi-hole required: {e}')
