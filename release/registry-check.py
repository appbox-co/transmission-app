#!/usr/bin/env python3
"""Require an authenticated, definitive absent release tag before publication."""
import subprocess
import sys

EXPECTED = 'repo.cylo.net/transmission:4.1.5-1'
# The published 4.1.5 image (app_versions 1746), the default this release replaces.
PREVIOUS = 'repo.cylo.net/transmission@sha256:d91f68ab49bcdb27b36debc3d632f1db38d128046676a7ff5ee85b059297e21d'


def require_absent(image):
    if image != EXPECTED:
        raise RuntimeError('Unexpected image reference')
    known = subprocess.run(['docker', 'manifest', 'inspect', PREVIOUS], capture_output=True, text=True, timeout=60)
    if known.returncode:
        raise RuntimeError('Registry baseline read failed; state is indeterminate')
    result = subprocess.run(['docker', 'manifest', 'inspect', image], capture_output=True, text=True, timeout=60)
    if result.returncode == 0:
        raise RuntimeError('Release tag exists; refusing replacement')
    if result.stderr.strip() != 'no such manifest: ' + image:
        raise RuntimeError('Registry did not report definitive tag absence; refusing publication')
    print('Registry verified: baseline readable; release tag definitively absent', flush=True)


if __name__ == '__main__':
    if len(sys.argv) != 2:
        raise SystemExit('Usage: registry-check.py IMAGE')
    require_absent(sys.argv[1])
