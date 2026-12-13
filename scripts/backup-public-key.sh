#!/usr/bin/env bash
# Sourced by the root backup command; no private key is imported into a persistent home.
nwv_public_configure() (
    set -Eeuo pipefail
    local source=${1:?public key file required} fp=${2:?full fingerprint required}
    [[ $fp =~ ^[A-F0-9]{40}$ && -f $source && ! -L $source && ! -e $BASE/backup.recipient && ! -L $BASE/backup.recipient ]] || return 1
    local tmp; tmp=$(mktemp -d "$BASE/key.XXXXXXXX"); trap 'rm -rf -- "$tmp"' EXIT
    mkdir -m 700 "$tmp/home"
    local packets
    packets=$(LC_ALL=C gpg --homedir "$tmp/home" --batch --list-packets "$source")
    [[ $packets == *':public key packet:'* && $packets != *':secret key packet:'* && $packets != *':secret sub key packet:'* ]] || { echo 'Public key export required' >&2; return 1; }
    gpg --homedir "$tmp/home" --batch --import-options import-clean --import "$source"
    # Reject any input containing secret keys and any keyring with multiple primary keys.
    local secret keys
    secret=$(gpg --homedir "$tmp/home" --batch --with-colons --list-secret-keys)
    [[ -z $(grep '^sec:' <<< "$secret") ]] || { echo 'Secret key refused; export public key only' >&2; return 1; }
    keys=$(gpg --homedir "$tmp/home" --batch --with-colons --list-keys)
    [[ $(grep -c '^pub:' <<< "$keys") == 1 && $(awk -F: '$1=="fpr" {print $10;exit}' <<< "$keys") == "$fp" ]] || { echo 'Unexpected recipient fingerprint' >&2; return 1; }
    printf 'NETWORLD VPN encryption probe\n' > "$tmp/probe"
    gpg --homedir "$tmp/home" --batch --trust-model always --recipient "$fp" --encrypt --output "$tmp/probe.gpg" "$tmp/probe"
    gpg --homedir "$tmp/home" --batch --export "$fp" > "$tmp/recipient.gpg"
    test -s "$tmp/recipient.gpg"
    printf '%s\n' "$fp" > "$tmp/fingerprint"
    mkdir -m 700 "$tmp/recipient"
    mv "$tmp/recipient.gpg" "$tmp/fingerprint" "$tmp/recipient/"
    mv -T "$tmp/recipient" "$BASE/backup.recipient"
    echo 'Public-key mode configured. Test decryption OFF HOST before deleting the legacy passphrase.'
)
nwv_public_encrypt() (
    set -Eeuo pipefail
    local config=$BASE/backup.recipient plain=$1 out=$2 home=$3 fp
    [[ -d $config && ! -L $config && $(stat -c '%u:%a' "$config") == 0:700 ]] || return 1
    for f in recipient.gpg fingerprint; do [[ -f $config/$f && ! -L $config/$f && $(stat -c '%u:%a' "$config/$f") == 0:600 ]] || return 1; done
    fp=$(cat "$config/fingerprint"); [[ $fp =~ ^[A-F0-9]{40}$ ]] || return 1
    mkdir -m 700 "$home"
    gpg --homedir "$home" --batch --import "$config/recipient.gpg"
    local secret keys
    secret=$(gpg --homedir "$home" --batch --with-colons --list-secret-keys)
    [[ -z $(grep '^sec:' <<< "$secret") ]] || return 1
    keys=$(gpg --homedir "$home" --batch --with-colons --list-keys)
    [[ $(grep -c '^pub:' <<< "$keys") == 1 && $(awk -F: '$1=="fpr" {print $10;exit}' <<< "$keys") == "$fp" ]] || return 1
    gpg --homedir "$home" --batch --trust-model always --recipient "$fp" --encrypt --output "$out" "$plain"
    test -s "$out"
)
