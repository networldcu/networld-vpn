#!/usr/bin/env bash
# Authenticate this script independently BEFORE executing it, including as root.
set -Eeuo pipefail
umask 077
export LC_ALL=C
readonly SIGNER=0A5F53C6F5BF8F6445E862658404EE9360B5EBAA
readonly KEY_URL=https://networldcu.com/security/networld-release.gpg
valid_version() { [[ ${#1} -le 50 && $1 =~ ^(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)(-(beta|rc)\.[1-9][0-9]*)?$ ]]; }
fetch() { curl --proto '=https' --proto-redir '=https' --fail --silent --show-error --location --connect-timeout 15 --max-time 300 "$1" -o "$2"; }
verify_bundle() {
  local bundle=$1 home=$2 name=networld-vpn-$VERSION key manifest signature status fingerprints secret f
  key="$bundle/networld-release.gpg"; manifest="$bundle/$name.signed.sha256"; signature="$manifest.sig"
  for f in "$key" "$manifest" "$signature" "$bundle/$name.zip" "$bundle/$name.zip.sha256" "$bundle/$name.bootstrap.sh" "$bundle/$name.security-report.zip"; do
    [[ -f $f && ! -L $f && -s $f ]] || { echo "Missing or invalid signed asset: $f" >&2; return 1; }
  done
  mkdir -m 700 "$home"
  fingerprints=$(gpg --no-options --homedir "$home" --batch --with-colons --show-keys "$key" | awk -F: '$1=="pub"{p=1;next} $1=="fpr" && p{print $10;p=0}')
  [[ $fingerprints == "$SIGNER" ]] || { echo 'Unexpected release signing fingerprint' >&2; return 1; }
  gpg --no-options --homedir "$home" --batch --import "$key" >&2
  secret=$(gpg --no-options --homedir "$home" --batch --with-colons --list-secret-keys)
  [[ $secret != *sec:* && $secret != *ssb:* ]] || { echo 'Public key only required' >&2; return 1; }
  status=$(gpg --no-options --homedir "$home" --batch --no-auto-key-retrieve --status-fd 1 --verify "$signature" "$manifest")
  # Require exactly the pinned signing key (not an arbitrary subkey); reject invalid/expired/revoked status.
  [[ $(awk '$2=="VALIDSIG"{print $3}' <<< "$status") == "$SIGNER" ]] || return 1
  if grep -Eq '^\[GNUPG:\] (BADSIG|ERRSIG|EXPSIG|EXPKEYSIG|REVKEYSIG|KEYEXPIRED|SIGEXPIRED|KEYREVOKED|NO_PUBKEY)' <<< "$status"; then return 1; fi
  python3 - "$bundle" "$name" <<'PY'
import pathlib,re,sys
b=pathlib.Path(sys.argv[1]); n=sys.argv[2]
expected=[n+'.zip',n+'.zip.sha256',n+'.bootstrap.sh',n+'.security-report.zip']
lines=(b/(n+'.signed.sha256')).read_bytes().splitlines()
if len(lines)!=4 or any(not re.fullmatch(rb'[0-9a-f]{64}  '+re.escape(f.encode()),line) for f,line in zip(expected,lines)):
    sys.exit('Invalid signed manifest')
PY
  (cd "$bundle"; sha256sum -c --strict "$name.signed.sha256")
  python3 - "$bundle" "$name" <<'PY'
import pathlib,sys
b=pathlib.Path(sys.argv[1]); n=sys.argv[2]; first=(b/(n+'.signed.sha256')).read_bytes().splitlines()[0]
if (b/(n+'.zip.sha256')).read_bytes().splitlines()!=[first]: sys.exit('ZIP checksum disagrees with signed manifest')
PY
}
archive_tree() {
  python3 - "$1" "networld-vpn-$VERSION" "$2" "$3" <<'PY'
import hashlib,os,pathlib,re,stat,sys,zipfile
archive,root,mode,dest=sys.argv[1:]; dest=pathlib.Path(dest)
def digest(stream):
    h=hashlib.sha256()
    for chunk in iter(lambda:stream.read(1024*1024),b''): h.update(chunk)
    return h.digest()
with zipfile.ZipFile(archive) as z:
    entries=z.infolist(); seen=set(); files={}
    if len(entries)>10000 or sum(x.file_size for x in entries)>100*1024*1024: sys.exit('Oversized release')
    for x in entries:
        name=x.filename.rstrip('/'); parts=name.split('/'); kind=stat.S_IFMT(x.external_attr>>16)
        if x.orig_filename!=x.filename or not parts or parts[0]!=root or any(p in ('','.','..') for p in parts) or '\\' in name or name in seen or kind not in (0,stat.S_IFDIR if x.is_dir() else stat.S_IFREG): sys.exit('Unsafe archive entry')
        seen.add(name)
        if not x.is_dir():
            if len(parts)<2: sys.exit('Unsafe root')
            files['/'.join(parts[1:])]=x
    if not {'VERSION','REVISION','release-images.json','bootstrap.sh','install.sh','upgrade.sh'}<=files.keys(): sys.exit('Invalid release kit')
    if z.read(files['VERSION']).decode().strip()!=root.removeprefix('networld-vpn-'): sys.exit('Wrong release version')
    if mode=='extract':
        os.chdir(dest)
        z.extractall()
        for x in files.values():
            pathlib.Path(x.filename).chmod(0o700 if x.external_attr>>16 & 0o111 else 0o600)
    else:
        if not dest.is_dir() or dest.is_symlink(): sys.exit('Invalid extracted tree')
        actual=set()
        for p in dest.rglob('*'):
            if p.is_symlink() or not (p.is_file() or p.is_dir()): sys.exit('Unexpected extracted entry')
            if p.is_file():
                rel=p.relative_to(dest).as_posix(); actual.add(rel)
                if rel not in files: sys.exit('Extra extracted file: '+rel)
                with p.open('rb') as a,z.open(files[rel]) as b:
                    if digest(a)!=digest(b): sys.exit('Modified extracted file: '+rel)
        if actual!=files.keys(): sys.exit('Incomplete extracted tree')
PY
}
# Offline verification is also called by install.sh and upgrade.sh before host changes.
if [[ ${1:-} == --verify-tree ]]; then
  [[ $# == 4 ]] || exit 1
  VERSION=$2; valid_version "$VERSION" || exit 1
  [[ $3 = /* && $4 = /* ]] || exit 1
  TMP=$(mktemp -d); trap 'rm -rf -- "$TMP"' EXIT
  verify_bundle "$3" "$TMP/gpg"
  archive_tree "$3/networld-vpn-$VERSION.zip" compare "$4"
  exit 0
fi
VERSION=${1:-}; ACTION=${2:-install}
[[ $EUID == 0 && $# -le 3 && ( $ACTION == install || $ACTION == upgrade ) ]] && valid_version "$VERSION" || { echo 'Usage (root): bash bootstrap.sh VERSION [install|upgrade] [ABSOLUTE_VERIFIED_BUNDLE]'; exit 1; }
for cmd in curl python3 sha256sum gpg; do command -v "$cmd" >/dev/null || { echo "Missing $cmd. Install curl python3 coreutils gnupg first."; exit 1; }; done
NAME=networld-vpn-$VERSION
BASE=https://github.com/networldcu/networld-vpn/releases/download/v$VERSION
TMP=$(mktemp -d); trap 'rm -rf -- "$TMP"' EXIT
mkdir -m 700 "$TMP/bundle" "$TMP/extracted"
BUNDLE="$TMP/bundle"
if [[ $# == 3 ]]; then
  [[ $3 = /* ]] || exit 1
  for f in networld-release.gpg "$NAME.zip" "$NAME.zip.sha256" "$NAME.bootstrap.sh" "$NAME.security-report.zip" "$NAME.signed.sha256" "$NAME.signed.sha256.sig"; do
    [[ -f $3/$f && ! -L $3/$f ]] || exit 1
    cp -- "$3/$f" "$BUNDLE/$f"
  done
else
  fetch "$KEY_URL" "$BUNDLE/networld-release.gpg"
  for f in "$NAME.signed.sha256" "$NAME.signed.sha256.sig" "$NAME.zip" "$NAME.zip.sha256" "$NAME.bootstrap.sh" "$NAME.security-report.zip"; do fetch "$BASE/$f" "$BUNDLE/$f"; done
fi
verify_bundle "$BUNDLE" "$TMP/gpg"
# This is a consistency check, not a substitute for authenticating this script before execution.
cmp -- "${BASH_SOURCE[0]}" "$BUNDLE/$NAME.bootstrap.sh"
archive_tree "$BUNDLE/$NAME.zip" extract "$TMP/extracted"
cd "$TMP/extracted/$NAME"
echo "Authenticated release $VERSION. Action: $ACTION."
read -rp 'Escribe / Type PROCEED: ' response
[[ $response == PROCEED ]] || exit 1
NWV_RELEASE_BUNDLE="$BUNDLE" NWV_RELEASE_REQUIRED=1 NWV_SOURCE_BUILD=0 bash "$ACTION.sh"
