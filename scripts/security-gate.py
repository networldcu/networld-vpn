#!/usr/bin/env python3
"""Fail-closed release policy; preserve full Trivy JSON, never suppress findings."""
import argparse, datetime as dt, json, pathlib, re, sys
ROOT=pathlib.Path(__file__).resolve().parents[1]

def evaluate(report, policy, service, arch, version, today):
    if report.get('SchemaVersion')!=2 or report.get('ArtifactType')!='container_image':
        raise ValueError('Not a Trivy image report')
    meta=report['Metadata']; os_info=meta['OS']; config=meta['ImageConfig']
    if config.get('architecture')!=arch or config.get('os')!='linux':
        raise ValueError('Unexpected image platform')
    results=report['Results']
    if not isinstance(results,list) or not any(r.get('Class')=='os-pkgs' for r in results):
        raise ValueError('Missing OS scan')
    if service in ('agent','panel') and os_info.get('Family')!='debian':
        raise ValueError('Unexpected application base distribution')
    if policy.get('schema')!=1: raise ValueError('Unknown policy schema')
    beta=bool(re.fullmatch(r'\d+\.\d+\.\d+-beta\.\d+',version))
    series=version.split('-')[0]
    active=beta and (version in policy['versions'] or series in policy.get('beta_series',[])) and dt.date.fromisoformat(policy['reviewed_on'])<=today<dt.date.fromisoformat(policy['expires'])
    exceptions={(e['cve'],e['package'],e['version'],e['status']):e for e in policy['exceptions'] if service in e['services'] and e['reason'].strip()}
    blocked=[]; accepted=[]; informational=[]
    for r in results:
        if not isinstance(r.get('Vulnerabilities',[]),list): raise ValueError('Invalid vulnerability list')
        for v in r.get('Vulnerabilities',[]):
            sev=v['Severity']; cve=v['VulnerabilityID']; pkg=v['PkgName']; installed=v['InstalledVersion']
            if not all(isinstance(x,str) and x for x in (sev,cve,pkg,installed)): raise ValueError('Incomplete finding')
            if sev not in ('UNKNOWN','LOW','MEDIUM','HIGH','CRITICAL'): raise ValueError('Unknown severity')
            item={'cve':cve,'package':pkg,'version':installed,'severity':sev,'fixed':v.get('FixedVersion',''),'status':v.get('Status',''),'class':r.get('Class'),'type':r.get('Type')}
            python=r.get('Type')=='python-pkg'
            if sev not in ('HIGH','CRITICAL') and not python:
                informational.append(item); continue
            key=(cve,pkg,installed,v.get('Status',''))
            if (active and service in ('agent','panel') and sev=='HIGH' and not v.get('FixedVersion') and r.get('Class')=='os-pkgs' and r.get('Type')=='debian' and os_info.get('Family')=='debian' and str(os_info.get('Name','')).split('.')[0]=='13' and v.get('DataSource',{}).get('ID')=='debian' and key in exceptions and v.get('Status') in ('affected','fix_deferred')):
                item['reason']=exceptions[key]['reason']; item['expires']=policy['expires']; accepted.append(item)
            else: blocked.append(item)
    return {'service':service,'architecture':arch,'version':version,'image':report.get('ArtifactName'),'image_id':meta.get('ImageID'),'date':today.isoformat(),'blocked':blocked,'temporary_exceptions':accepted,'informational_count':len(informational)}

def main():
    p=argparse.ArgumentParser(); p.add_argument('report',type=pathlib.Path); p.add_argument('service',choices=['agent','panel','caddy','pihole']); p.add_argument('arch',choices=['amd64','arm64']); p.add_argument('output',type=pathlib.Path); p.add_argument('--version',default=(ROOT/'VERSION').read_text().strip()); p.add_argument('--policy',type=pathlib.Path,default=ROOT/'security/beta-exceptions.json'); a=p.parse_args()
    try:
        result=evaluate(json.loads(a.report.read_text()),json.loads(a.policy.read_text()),a.service,a.arch,a.version,dt.datetime.now(dt.timezone.utc).date())
        a.output.write_text(json.dumps(result,indent=2)+'\n')
        print(f"{a.service}/{a.arch}: {len(result['blocked'])} blocked; {len(result['temporary_exceptions'])} temporary exceptions; {result['informational_count']} informational")
        for item in result['blocked']: print('BLOCK',item['cve'],item['package'],item['severity'],item['fixed'])
        for item in result['temporary_exceptions']: print('TEMPORARY',item['cve'],item['package'],'until',item['expires'])
        return int(bool(result['blocked']))
    except (OSError,ValueError,KeyError,TypeError,AttributeError) as exc:
        print('Security gate failed:',exc,file=sys.stderr); return 2
if __name__=='__main__': sys.exit(main())
