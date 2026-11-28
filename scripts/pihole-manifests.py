#!/usr/bin/env python3
import importlib.util, json, pathlib, re, subprocess
root=pathlib.Path(__file__).resolve().parents[1]
ref=subprocess.check_output(['python3',str(root/'scripts/pihole-ref.py')],text=True).strip()
assert re.fullmatch(r'ghcr\.io/networldcu/networld-vpn-pihole@sha256:[0-9a-f]{64}',ref)
spec=importlib.util.spec_from_file_location('manifests',root/'scripts/security-manifests.py'); m=importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
for arch,digest in m.platforms(json.loads(subprocess.check_output(['docker','buildx','imagetools','inspect','--raw',ref],text=True))).items():
    print(arch+'='+ref.split('@')[0]+'@'+digest)
