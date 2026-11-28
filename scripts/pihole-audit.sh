#!/usr/bin/env bash
set -Eeuo pipefail
umask 077
cd "$(dirname "$0")/.."
command -v trivy >/dev/null || { echo 'Install Trivy from its official documentation first. No scan bypass.' >&2; exit 1; }
OUT=${1:?new report directory required}
[[ $OUT = /* && ! -e $OUT ]] || exit 1
mkdir -m 700 "$OUT"
refs=$(python3 scripts/pihole-manifests.py)
for arch in amd64 arm64; do
  ref=$(sed -n "s/^$arch=//p" <<< "$refs")
  [[ $ref =~ ^ghcr\.io/networldcu/networld-vpn-pihole@sha256:[0-9a-f]{64}$ ]] || exit 1
  trivy image --image-src remote --scanners vuln --format json --output "$OUT/$arch.json" --exit-code 0 --severity UNKNOWN,LOW,MEDIUM,HIGH,CRITICAL "$ref"
  python3 scripts/security-gate.py "$OUT/$arch.json" pihole "$arch" "$OUT/policy-$arch.json"
  trivy image --image-src remote --scanners vuln --format cyclonedx --output "$OUT/sbom-$arch.json" "$ref"
done
python3 scripts/pihole-ref.py > "$OUT/image.txt"
echo "Pi-hole image audit passed: $OUT"
