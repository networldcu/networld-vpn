#!/usr/bin/env bash
# Source from trusted deployment/kit, while in the current Compose project.
# Reuse the immutable image ID of the existing agent, no registry or mutable tag.
nwv_archive_prepare() {
    local cid
    cid=$(docker compose ps -a -q agent) || return 1
    [[ $cid =~ ^[a-f0-9]{12,64}$ ]] || { echo 'Archive helper: exactly one existing agent required' >&2; return 1; }
    NWV_ARCHIVE_IMAGE=$(docker inspect --format '{{.Image}}' "$cid") || return 1
    [[ $NWV_ARCHIVE_IMAGE =~ ^sha256:[0-9a-f]{64}$ ]] || return 1
    docker image inspect "$NWV_ARCHIVE_IMAGE" >/dev/null || return 1
    nwv_archive --entrypoint /bin/sh "$NWV_ARCHIVE_IMAGE" -ec 'command -v tar >/dev/null && command -v find >/dev/null' || return 1
}
nwv_archive() {
    docker run --rm --pull never --network none --read-only --user 0:0 \
        --cap-drop ALL --cap-add DAC_OVERRIDE --cap-add CHOWN --cap-add FOWNER --cap-add FSETID \
        --security-opt no-new-privileges "$@"
}
