#!/usr/bin/env python3
"""Validate Pi-hole scan identity, platform, Alpine branch and SBOM content."""
import argparse, json, pathlib, re, sys
def check_report(report, ref, arch):
    meta=report['Metadata']; osinfo=meta['OS']; cfg=meta['ImageConfig']
    if report.get('ArtifactName')!=ref or osinfo.get('Family')!='alpine' or not re.fullmatch(r'3\.24(?:\.\d+)?',str(osinfo.get('Name',''))) or cfg.get('architecture')!=arch or cfg.get('os')!='linux':
        raise ValueError('Wrong Pi-hole scan target, Alpine branch or platform')
def check_sbom(sbom):
    if sbom.get('bomFormat')!='CycloneDX' or not isinstance(sbom.get('components'),list) or not sbom['components']: raise ValueError('Missing CycloneDX components')
def main():
    p=argparse.ArgumentParser(); sub=p.add_subparsers(dest='cmd',required=True)
    a=sub.add_parser('report'); a.add_argument('report',type=pathlib.Path); a.add_argument('ref'); a.add_argument('arch',choices=['amd64','arm64'])
    a=sub.add_parser('sbom'); a.add_argument('sbom',type=pathlib.Path)
    args=p.parse_args()
    if args.cmd=='report': check_report(json.loads(args.report.read_text()),args.ref,args.arch)
    else: check_sbom(json.loads(args.sbom.read_text()))
if __name__=='__main__':
    try: main()
    except (OSError,ValueError,KeyError,TypeError,AttributeError) as e: sys.exit(f'Pi-hole evidence rejected: {e}')
