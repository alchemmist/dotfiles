#!/bin/sh
# Pass through by default, including for remote contexts and client-only queries.
# Opt in to starting the local service with: docker.sh --start-service ps
case ${1-} in
    --start-service)
        shift
        systemctl is-active --quiet docker || {
            status=$?
            # systemctl reports inactive as 3. Don't elevate on an unknown state.
            [ "$status" -eq 3 ] || exit "$status"
            sudo systemctl start docker || exit $?
        }
        ;;
    --stop-project)
        usage() {
            echo 'Usage: docker.sh --stop-project PROJECT' >&2
            exit 2
        }
        [ "$#" -eq 2 ] || usage
        case $2 in
            ''|[-_]*|*[!a-z0-9_-]*) usage ;;
        esac
        exec docker compose --project-name "$2" stop
        ;;
esac

exec docker "$@"
