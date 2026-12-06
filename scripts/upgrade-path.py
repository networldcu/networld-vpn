#!/usr/bin/env python3
"""Fail closed for unknown source/target pairs."""
import json, pathlib, sys

def validate(path, source, target, revision=None, source_revision=None):
    manifest=json.loads(pathlib.Path(path).read_text())
    if revision is not None:
        if source==target==manifest['target'] and revision==manifest.get('same_version_revision')=='R1': return
        if source==target==manifest['target'] and source_revision in manifest.get('revision_transitions',{}).get(revision,[]): return
        raise ValueError('Invalid revision upgrade')
    if manifest['target']!=target or source not in manifest['sources'] or source==target:
        raise ValueError(f'Unsupported upgrade path: {source} -> {target}. Supported origins: '+', '.join(manifest['sources']))

if __name__=='__main__':
    try: validate(*sys.argv[1:])
    except (ValueError,OSError,KeyError,TypeError) as exc: sys.exit(str(exc))
