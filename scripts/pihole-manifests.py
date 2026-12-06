#!/usr/bin/env python3
import importlib.util, json, pathlib, re, subprocess, sys
root=pathlib.Path(__file__).resolve().parents[1]
ref=subprocess.check_output(['python3',str(root/'scripts/pihole-ref.py')],text=True).strip()
if len(sys.argv)>2 or (len(sys.argv)==2 and sys.argv[1]!=ref): sys.exit('Pi-hole manifest changed before scan')
if not re.fullmatch(r'ghcr\.io/networldcu/networld-vpn-pihole@sha256:[0-9a-f]{64}',ref): sys.exit('Invalid immutable image reference')
spec=importlib.util.spec_from_file_location('manifests',root/'scripts/security-manifests.py'); m=importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
children=m.platforms(json.loads(subprocess.check_output(['docker','buildx','imagetools','inspect','--raw',ref],text=True)))
for arch,digest in children.items():
    print(arch+'='+ref.split('@')[0]+'@'+digest)
