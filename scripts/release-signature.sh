#!/usr/bin/env bash
# Run on a trusted signing/recovery workstation, never on GitHub Actions with private keys.
set -Eeuo pipefail
umask 077
[[ $# == 4 && $1 =~ ^(sign|verify)$ && $2 =~ ^[0-9]+\.[0-9]+\.[0-9]+(-(beta|rc)\.[0-9]+)?$ ]] || { echo 'Usage: release-signature.sh sign|verify VERSION DIRECTORY SIGNER_FINGERPRINT|TRUSTED_KEYRING'; exit 1; }
mode=$1; name=networld-vpn-$2; directory=$3; key=$4
if [[ $mode == verify ]]; then key=$(realpath -- "$key"); [[ -f $key ]] || exit 1; fi
cd "$directory"
files=("$name.zip" "$name.zip.sha256" "$name.bootstrap.sh" "$name.security-report.zip")
manifest=$name.signed.sha256; signature=$manifest.sig
for f in "${files[@]}"; do [[ -f $f && ! -L $f ]] || exit 1; done
TMP=$(mktemp -d); trap 'rm -rf -- "$TMP"' EXIT
sha256sum -- "${files[@]}" > "$TMP/expected"
if [[ $mode == sign ]]; then
  [[ $key =~ ^[A-F0-9]{40}$ && ! -e $manifest && ! -L $manifest && ! -e $signature && ! -L $signature ]] || exit 1
  gpg --batch --local-user "$key" --detach-sign --output "$TMP/signature" "$TMP/expected"
  install -m 0644 "$TMP/expected" "$manifest"
  install -m 0644 "$TMP/signature" "$signature"
else
  [[ -f $manifest && ! -L $manifest && -f $signature && ! -L $signature ]] || exit 1
  mkdir -m 700 "$TMP/home"
  gpgv --homedir "$TMP/home" --keyring "$key" "$signature" "$manifest"
  cmp "$TMP/expected" "$manifest"
  echo 'Authenticity and all four asset hashes verified using the independently trusted keyring.'
fi
