#!/usr/bin/env bash
set -Eeuo pipefail
umask 077
cd "$(dirname "$0")/.."
command -v trivy >/dev/null || { echo 'Install Trivy from its official documentation first. No scan bypass.' >&2; exit 1; }
OUT=${1:?new report directory required}
[[ $OUT = /* && ! -e $OUT ]] || exit 1
mkdir -m 700 "$OUT"
image=$(python3 scripts/pihole-ref.py)
refs=$(python3 scripts/pihole-manifests.py "$image")
# Retry scanner/transport errors only. The policy gate is never retried or bypassed.
scan_retry() {
  local output=$1 attempt rc
  shift
  for attempt in 1 2 3; do
    echo "Trivy: intento / attempt $attempt/3: $(basename "$output")" >&2
    rm -f -- "$output"
    if timeout --kill-after=10s 12m trivy image --timeout 10m --output "$output" "$@"; then
      [[ -s $output ]] && return 0
      rc=1
    else rc=$?; fi
    echo "Trivy scan failed (exit $rc); no audit approval yet." >&2
    (( attempt == 3 )) || sleep "$((attempt * 5))"
  done
  return 1
}
for arch in amd64 arm64; do
  echo "=== Pi-hole $arch: vulnerability scan / auditoría ==="
  ref=$(sed -n "s/^$arch=//p" <<< "$refs")
  [[ $ref =~ ^ghcr\.io/networldcu/networld-vpn-pihole@sha256:[0-9a-f]{64}$ ]] || exit 1
  scan_retry "$OUT/$arch.json" --image-src remote --scanners vuln --format json --exit-code 0 --severity UNKNOWN,LOW,MEDIUM,HIGH,CRITICAL "$ref"
  python3 scripts/pihole-evidence.py report "$OUT/$arch.json" "$ref" "$arch"
  python3 scripts/security-gate.py "$OUT/$arch.json" pihole "$arch" "$OUT/policy-$arch.json"
  echo "=== Pi-hole $arch: SBOM ==="
  scan_retry "$OUT/sbom-$arch.json" --image-src remote --scanners vuln --format cyclonedx "$ref"
  python3 scripts/pihole-evidence.py sbom "$OUT/sbom-$arch.json"
done
[[ $(python3 scripts/pihole-ref.py) == "$image" ]] || { echo "Manifest changed during audit" >&2; exit 1; }
printf '%s\n' "$image" > "$OUT/image.txt"
echo "Pi-hole image audit passed: $OUT"
