#!/usr/bin/env bash
# Promote only the verified index digests. Idempotent for partial previous runs.
set -Eeuo pipefail
[[ $# == 2 ]] || exit 1
manifest=$1; tag=$2
[[ $tag =~ ^v[0-9]+\.[0-9]+\.[0-9]+(-(beta|rc)\.[0-9]+)?$ ]] || exit 1
refs=$(python3 - "$manifest" "$tag" <<'PY'
import json,re,sys
m=json.load(open(sys.argv[1])); assert m['repository']=='networldcu/networld-vpn' and 'v'+m['version']==sys.argv[2]
for svc in ('agent','panel','caddy','pihole'):
    ref=m['images'][svc]; assert re.fullmatch(r'ghcr\.io/networldcu/networld-vpn-'+svc+r'@sha256:[0-9a-f]{64}',ref); print(ref)
PY
)
while IFS= read -r ref; do
  name=${ref%@*}; digest=${ref##*@}; dest="$name:$tag"
  actual=''; rc=0
  if inspection=$(docker buildx imagetools inspect "$dest" 2>&1); then
    actual=$(awk '$1 == "Digest:" && !found {print $2; found=1}' <<< "$inspection")
    if [[ $actual == "$digest" ]]; then echo "Already promoted: $dest@$digest"; continue; fi
    echo "::error::Existing tag $dest has a different or unreadable digest; refusing overwrite"; exit 1
  else
    if ! grep -Eqi 'manifest unknown|not found|name unknown' <<< "$inspection"; then
      echo "::error::Cannot determine existing tag state: $dest"; printf '%s\n' "$inspection" >&2; exit 1
    fi
  fi
  docker buildx imagetools create --tag "$dest" "$ref" || rc=$?
  actual=''
  for attempt in 1 2 3; do
    if inspection=$(docker buildx imagetools inspect "$dest"); then
      actual=$(awk '$1 == "Digest:" && !found {print $2; found=1}' <<< "$inspection")
      [[ $actual == "$digest" ]] && break
    fi
    sleep 2
  done
  [[ $actual == "$digest" ]] || { echo "::error::Promotion failed: $dest expected=$digest actual=$actual create_exit=$rc"; exit 1; }
  echo "Verified $dest@$digest"
done <<< "$refs"
