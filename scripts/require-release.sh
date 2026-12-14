#!/usr/bin/env bash
# Source only from a previously authenticated kit or explicitly reviewed source.
nwv_require_release() {
  local src=$1 version=$2
  if [[ -e $src/release-images.json || -L $src/release-images.json || ${NWV_RELEASE_REQUIRED:-0} == 1 || -n ${NWV_RELEASE_BUNDLE:-} ]]; then
    [[ -f $src/release-images.json && ! -L $src/release-images.json && ${NWV_RELEASE_BUNDLE:-} = /* ]] || { echo 'Official kit requires the signed bundle; use the authenticated bootstrap' >&2; return 1; }
    bash "$src/bootstrap.sh" --verify-tree "$version" "$NWV_RELEASE_BUNDLE" "$src"
  else
    [[ ${NWV_SOURCE_BUILD:-0} == 1 ]] || { echo 'Unsigned source build refused. For reviewed development source only: NWV_SOURCE_BUILD=1' >&2; return 1; }
    echo 'WARNING: Explicit local source build; not an authenticated official distribution.' >&2
  fi
}
