#!/usr/bin/env bash
# Review this script and the selected release before running as root.
set -Eeuo pipefail
umask 077
VERSION=${1:-}; ACTION=${2:-install}
[[ $EUID == 0 && $VERSION =~ ^[0-9]+\.[0-9]+\.[0-9]+(-(beta|rc)\.[0-9]+)?$ && ( $ACTION == install || $ACTION == upgrade ) ]] || { echo 'Usage (root): bash bootstrap.sh VERSION [install|upgrade]'; exit 1; }
missing=()
for pair in curl:curl python3:python3 sha256sum:coreutils; do
  command -v "${pair%%:*}" >/dev/null || missing+=("${pair#*:}")
done
if ((${#missing[@]})); then
  . /etc/os-release
  [[ ${ID:-} == ubuntu && ( ${VERSION_ID:-} == 24.04 || ${VERSION_ID:-} == 26.04 ) ]] || exit 1
  read -rp 'Install required packages / Instalar dependencias? [y/N]: ' ans; [[ $ans == [yYsS] ]] || exit 1
  apt-get update; apt-get install --no-remove -y "${missing[@]}"
fi
for cmd in curl python3 sha256sum; do command -v "$cmd" >/dev/null || { echo "Missing $cmd. Install curl, python3 and coreutils if needed, then retry."; exit 1; }; done
NAME=networld-vpn-$VERSION.zip
BASE=https://github.com/networldcu/networld-vpn/releases/download/v$VERSION
TMP=$(mktemp -d); trap 'rm -rf -- "$TMP"' EXIT
cd "$TMP"
for f in "$NAME" "$NAME.sha256"; do curl --proto '=https' --proto-redir '=https' --fail --silent --show-error --location --connect-timeout 15 --max-time 300 "$BASE/$f" -o "$f"; done
# Optional independently anchored signed manifest. Never trust a key fetched from this release.
if [[ -n ${NWV_RELEASE_KEYRING:-} ]]; then
  [[ $NWV_RELEASE_KEYRING = /* && -f $NWV_RELEASE_KEYRING ]] || { echo 'Independent absolute keyring path required'; exit 1; }
  command -v gpgv >/dev/null || { echo 'Install gpgv first'; exit 1; }
  manifest="networld-vpn-$VERSION.signed.sha256"
  for f in "$manifest" "$manifest.sig"; do curl --proto '=https' --proto-redir '=https' --fail --silent --show-error --location --connect-timeout 15 --max-time 300 "$BASE/$f" -o "$f"; done
  mkdir -m 700 "$TMP/verify-home"
  gpgv --homedir "$TMP/verify-home" --keyring "$NWV_RELEASE_KEYRING" "$manifest.sig" "$manifest"
  python3 - "$manifest" "$NAME" <<'VERIFY'
import hashlib,pathlib,re,sys
manifest,name=sys.argv[1:]; lines=pathlib.Path(manifest).read_text().splitlines(); expected=[name,name+'.sha256',name.removesuffix('.zip')+'.bootstrap.sh',name.removesuffix('.zip')+'.security-report.zip']
if len(lines)!=len(expected): sys.exit('Invalid signed manifest')
for line,filename in zip(lines,expected):
    if not re.fullmatch(r'[0-9a-f]{64}  '+re.escape(filename),line): sys.exit('Invalid signed manifest entry')
    if filename in (name,name+'.sha256') and hashlib.sha256(pathlib.Path(filename).read_bytes()).hexdigest()!=line[:64]: sys.exit('Signed asset mismatch')
VERIFY
  echo 'Signed ZIP verified with independently supplied keyring.'
fi
EXPECTED=$(awk 'NR==1 {print $1}' "$NAME.sha256")
[[ $EXPECTED =~ ^[a-fA-F0-9]{64}$ ]] || exit 1
printf '%s  %s\n' "$EXPECTED" "$NAME" | sha256sum -c -
python3 - "$NAME" "networld-vpn-$VERSION" <<'PY'
import sys,zipfile,stat,pathlib
with zipfile.ZipFile(sys.argv[1]) as z:
    if sum(x.file_size for x in z.infolist()) > 100*1024*1024: sys.exit('Oversized release')
    for x in z.infolist():
        p=pathlib.PurePosixPath(x.filename)
        if not p.parts or p.parts[0]!=sys.argv[2] or '..' in p.parts or '\\' in x.filename or stat.S_ISLNK(x.external_attr>>16): sys.exit('Unsafe archive entry')
    z.extractall()
    for x in z.infolist():
        if not x.is_dir() and x.external_attr>>16 & 0o111:
            pathlib.Path(x.filename).chmod(0o700)
PY
cd "networld-vpn-$VERSION"
[[ $(cat VERSION) == "$VERSION" && -f release-images.json ]] || { echo 'Invalid release kit'; exit 1; }
echo "Verified release $VERSION. Action: $ACTION."
echo 'Run only releases you trust. The ZIP checksum verifies integrity, not an independent signature.'
read -rp 'Escribe / Type PROCEED: ' response
[[ $response == PROCEED ]] || exit 1
NWV_RELEASE_REQUIRED=1 bash "$ACTION.sh"
