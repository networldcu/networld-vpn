#!/usr/bin/env python3
"""Verify registry indices and same-run evidence before promotion. No secret values."""
import argparse, datetime as dt, json, os, pathlib, re, subprocess, sys
from importlib.util import spec_from_file_location, module_from_spec
ROOT=pathlib.Path(__file__).resolve().parents[1]
SERVICES=('agent','panel','caddy','pihole')
ARCHES=('amd64','arm64')
DIGEST=re.compile(r'sha256:[0-9a-f]{64}\Z')
REPO='ghcr.io/networldcu/networld-vpn-'
def load(name):
    spec=spec_from_file_location(name,ROOT/'scripts'/f'{name}.py'); mod=module_from_spec(spec); spec.loader.exec_module(mod); return mod
MANIFEST=load('security-manifests'); GATE=load('security-gate')
def image(service,digest):
    if service not in SERVICES or not DIGEST.fullmatch(digest): raise ValueError('Invalid image reference')
    return REPO+service+'@'+digest

def index(service,digest):
    return MANIFEST.platforms(json.loads(subprocess.check_output(['docker','buildx','imagetools','inspect','--raw',image(service,digest)],text=True)))

def evidence(service,digest,commit,version,run_id):
    return {'service':service,'digest':digest,'commit':commit,'version':version,'run_id':str(run_id),'platforms':index(service,digest)}

def validate(directory,commit,version,run_id,resolve=index,today=None):
    """Re-evaluate raw reports with current policy, re-resolve child digests, check SBOM."""
    today=today or dt.datetime.now(dt.timezone.utc).date()
    policy=json.loads((ROOT/'security/beta-exceptions.json').read_text()); result={}
    for svc in SERVICES:
        base=pathlib.Path(directory)/f'audit-{svc}'
        record=json.loads((base/'candidate.json').read_text()); digest=record['digest']; image(svc,digest)
        if any(record.get(k)!=v for k,v in {'service':svc,'commit':commit,'version':version,'run_id':str(run_id)}.items()): raise ValueError(f'{svc}: wrong source or run')
        children=resolve(svc,digest)
        if children!=record['platforms'] or set(children)!=set(ARCHES): raise ValueError(f'{svc}: platform mismatch')
        for arch in ARCHES:
            ref=image(svc,children[arch]); report=json.loads((base/f'final-{svc}-{arch}.json').read_text())
            if report.get('ArtifactName')!=ref: raise ValueError(f'{svc}/{arch}: scan target mismatch')
            decision=GATE.evaluate(report,policy,svc,arch,version,today)
            if decision['blocked']: raise ValueError(f'{svc}/{arch}: {len(decision["blocked"])} blocked findings')
            if not (base/f'policy-{svc}-{arch}.json').is_file(): raise ValueError('Missing original policy report')
            sbom=json.loads((base/f'sbom-{svc}-{arch}.json').read_text())
            if sbom.get('bomFormat')!='CycloneDX' or not isinstance(sbom.get('components'),list) or not sbom['components']: raise ValueError(f'{svc}/{arch}: missing SBOM components')
        result[svc]=image(svc,digest)
    return result

def main():
    parser=argparse.ArgumentParser(); sub=parser.add_subparsers(dest='cmd',required=True)
    a=sub.add_parser('record'); a.add_argument('service',choices=SERVICES); a.add_argument('digest'); a.add_argument('commit'); a.add_argument('version'); a.add_argument('run_id'); a.add_argument('output',type=pathlib.Path)
    b=sub.add_parser('validate'); b.add_argument('directory',type=pathlib.Path); b.add_argument('commit'); b.add_argument('version'); b.add_argument('run_id'); b.add_argument('output',type=pathlib.Path)
    args=parser.parse_args()
    if args.cmd=='record':
        data=evidence(args.service,args.digest,args.commit,args.version,args.run_id); args.output.write_text(json.dumps(data,indent=2)+'\n')
        for arch,child in data['platforms'].items(): print(f'{arch}={image(args.service,child)}')
    else:
        data=validate(args.directory,args.commit,args.version,args.run_id); args.output.write_text(json.dumps({'repository':'networldcu/networld-vpn','version':args.version,'images':data},indent=2)+'\n')
        for svc,ref in data.items(): print(f'{svc}: {ref}')
if __name__=='__main__':
    try: main()
    except (OSError,ValueError,KeyError,TypeError,subprocess.CalledProcessError) as exc: sys.exit(f'Release evidence rejected: {exc}')
