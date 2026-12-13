#!/usr/bin/env bash
# CI readiness only: do not retry authorization assertions or bypass TLS.
# Arguments are curl's trusted connection options followed by a known allowed URL.
nwv_ci_wait_https() {
    local code rc attempt
    for ((attempt=1; attempt<=15; attempt++)); do
        if code=$(curl --silent --show-error --connect-timeout 3 --max-time 5 \
            -o /dev/null -w '%{http_code}' "$@"); then
            if [[ $code == 200 ]]; then
                echo 'Caddy HTTPS ready (certificate verified)'
                return 0
            fi
            printf 'Unexpected HTTP status during HTTPS readiness: %s\n' "$code" >&2
            return 1
        else
            rc=$?
        fi
        case "$rc" in
            7|28|35|52|56) ;; # transient TCP/TLS startup or connection reset
            *) printf 'Non-retryable HTTPS readiness error: curl %s\n' "$rc" >&2; return "$rc" ;;
        esac
        if (( attempt < 15 )); then sleep 1; fi
    done
    echo 'Caddy HTTPS did not become ready after 15 attempts' >&2
    return 1
}
