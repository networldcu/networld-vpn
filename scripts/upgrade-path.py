#!/usr/bin/env python3
"""Fail closed for unknown source/target pairs."""
import json, pathlib, sys

def validate(path, source, target):
    manifest=json.loads(pathlib.Path(path).read_text())
    if manifest['target']!=target or source not in manifest['sources'] or source==target:
        raise ValueError(f'Unsupported upgrade path: {source} -> {target}. Supported origins: '+', '.join(manifest['sources']))

if __name__=='__main__':
    try: validate(*sys.argv[1:])
    except (ValueError,OSError,KeyError,TypeError) as exc: sys.exit(str(exc))
