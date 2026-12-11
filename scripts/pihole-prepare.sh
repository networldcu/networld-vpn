#!/usr/bin/env bash
# Only consume the exact Pi-hole image from the distribution manifest approved by CI.
# This is a local integrity/package-floor check, not a vulnerability scan.
set -Eeuo pipefail
cd "$(dirname "$0")/.."
[[ $# == 1 ]] || exit 1
ref=$1
[[ $(python3 scripts/pihole-ref.py) == "$ref" ]] || { echo 'Pi-hole manifest mismatch' >&2; exit 1; }
docker pull "$ref"
docker run --rm -i --network none --entrypoint /bin/sh "$ref" -s < pihole/verify-packages.sh
[[ $(python3 scripts/pihole-ref.py) == "$ref" ]] || { echo 'Pi-hole manifest changed; no deployment' >&2; exit 1; }
echo 'Pi-hole: release digest and package checks passed.'
