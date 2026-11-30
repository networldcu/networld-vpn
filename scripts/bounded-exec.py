#!/usr/bin/env python3
"""Bound a read-only host probe; never pass its parent's lock FD to Docker."""
import os, signal, subprocess, sys, time


def run(seconds, argv):
    proc = None
    interrupted = None
    def stop(signum, _):
        nonlocal interrupted
        interrupted = signum
        if proc is not None:
            try: os.killpg(proc.pid, signal.SIGTERM)
            except ProcessLookupError: pass
    previous = {s: signal.signal(s, stop) for s in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP)}
    try:
        proc = subprocess.Popen(argv, stdin=subprocess.DEVNULL, start_new_session=True, close_fds=True)
        if interrupted: stop(interrupted, None)
        deadline = time.monotonic()+seconds
        while not interrupted and time.monotonic()<deadline:
            try:
                rc=proc.wait(timeout=min(0.2,max(0.001,deadline-time.monotonic())))
                if not interrupted: return rc if rc >= 0 else 128-rc
            except subprocess.TimeoutExpired: pass
        # Kill the entire client group, including Compose children, not dockerd.
        try: os.killpg(proc.pid, signal.SIGTERM)
        except ProcessLookupError: pass
        try: proc.wait(timeout=3)
        except subprocess.TimeoutExpired: pass
        try: os.killpg(proc.pid, signal.SIGKILL)
        except ProcessLookupError: pass
        proc.wait()
        if not interrupted: print('Probe timed out', file=sys.stderr)
        return 128+interrupted if interrupted else 124
    finally:
        for s,h in previous.items(): signal.signal(s,h)

if __name__=='__main__':
    try:
        n=int(sys.argv[1]); assert 1<=n<=180 and len(sys.argv)>2
        sys.exit(run(n,sys.argv[2:]))
    except (OSError, ValueError, AssertionError, IndexError) as e:
        print('Cannot run probe:',e,file=sys.stderr);sys.exit(2)
