#!/usr/bin/env python3
"""Fail closed for unknown source/target pairs."""
import json, pathlib, re, sys

def version_key(value):
    m=re.fullmatch(r"(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)(?:-(beta|rc)\.([1-9][0-9]*))?",value)
    if not m: raise ValueError("Invalid version")
    a,b,c,stage,n=m.groups()
    return (int(a),int(b),int(c),{"beta":0,"rc":1,None:2}[stage],int(n or 0))

def revision_key(value):
    if value=="initial": return 0
    if not isinstance(value,str) or not re.fullmatch(r"R[1-9][0-9]*",value): raise ValueError("Invalid revision")
    return int(value[1:])

def validate(path, source, target, revision=None, source_revision=None):
    manifest=json.loads(pathlib.Path(path).read_text())
    if revision is not None:
        if source_revision is None and revision == "R1": source_revision="initial"
        if revision_key(revision)<=revision_key(source_revision): raise ValueError('Revision downgrade or replay refused')
        if source==target==manifest['target'] and revision==manifest.get('same_version_revision')=='R1': return
        if source==target==manifest['target'] and source_revision in manifest.get('revision_transitions',{}).get(revision,[]): return
        raise ValueError('Invalid revision upgrade')
    if manifest['target']!=target or source not in manifest['sources'] or version_key(source)>=version_key(target):
        raise ValueError(f'Unsupported upgrade path: {source} -> {target}. Supported origins: '+', '.join(manifest['sources']))

if __name__=='__main__':
    try: validate(*sys.argv[1:])
    except (ValueError,OSError,KeyError,TypeError) as exc: sys.exit(str(exc))
