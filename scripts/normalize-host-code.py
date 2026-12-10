#!/usr/bin/env python3
"""Normalize only deployed host code; never follow symlinks or touch volumes."""
import os, pathlib, stat, sys


def normalize(root):
    root = pathlib.Path(root)
    scripts = root / 'scripts'
    paths = [root, scripts, *scripts.rglob('*')]
    # Fail before changing anything if unexpected links or file types exist.
    for p in paths:
        s = p.lstat()
        if not (stat.S_ISDIR(s.st_mode) or stat.S_ISREG(s.st_mode)) or (stat.S_ISREG(s.st_mode) and s.st_nlink != 1):
            raise ValueError(f'Unexpected host code path: {p}')
    for p in paths:
        s = p.lstat()
        os.chown(p, 0, 0, follow_symlinks=False)
        if p == root:
            mode = 0o700
        elif stat.S_ISDIR(s.st_mode):
            mode = 0o755
        else:
            mode = 0o755 if s.st_mode & 0o111 else 0o644
        os.chmod(p, mode)


if __name__ == '__main__':
    if os.geteuid() != 0 or len(sys.argv) != 2:
        sys.exit('Root and deployment path required')
    try:
        normalize(sys.argv[1])
    except (OSError, ValueError) as exc:
        sys.exit(f'No se pudieron proteger los scripts / Could not secure host code: {exc}')
