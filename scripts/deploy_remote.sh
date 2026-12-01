#!/usr/bin/env bash
# Executed as root through SSM. Only validated image digests and nonsecret settings
# appear in the SSM command; the Geodair key is read locally from Parameter Store.
set -Eeuo pipefail
exec 9>/run/airroute-control.lock
flock -n 9 || { echo 'Another AirRoute deployment/ETL is running'; exit 1; }
cloud-init status --wait >/dev/null
docker info >/dev/null
# Public GHCR packages: no registry credentials on the instance or in SSM history.
docker pull "$IMAGE"
common=(--read-only --tmpfs "/tmp:size=256m,mode=1777" --cap-drop ALL
        --security-opt no-new-privileges:true --log-driver json-file
        --log-opt max-size=5m --log-opt max-file=2 --cpus=1)

if [[ "$ACTION" == deploy ]]; then
    # Recover a previous interrupted rollout before accepting a new one.
    if docker inspect airroute-streamlit-previous >/dev/null 2>&1; then
        echo 'Previous rollback container exists; inspect/recover it before another deployment.'
        exit 1
    fi
    if ! docker network inspect airroute-web >/dev/null 2>&1; then
        docker network create --internal airroute-web >/dev/null
    fi
    [[ $(docker network inspect --format '{{.Internal}}' airroute-web) == true ]] || exit 1
    previous=0
    rollback() {
        code=$?
        trap - EXIT
        if (( code != 0 )); then
            docker rm -f airroute-streamlit >/dev/null 2>&1 || true
            if (( previous )); then
                docker rename airroute-streamlit-previous airroute-streamlit
                docker start airroute-streamlit >/dev/null
            fi
        fi
        exit "$code"
    }
    if docker inspect airroute-streamlit >/dev/null 2>&1; then
        docker stop airroute-streamlit >/dev/null
        docker rename airroute-streamlit airroute-streamlit-previous || { docker start airroute-streamlit; exit 1; }
        previous=1
    fi
    trap rollback EXIT
    docker run -d --name airroute-streamlit --restart unless-stopped \
        "${common[@]}" --network airroute-web --memory=384m --memory-swap=384m \
        -p 127.0.0.1:8501:8501 "$IMAGE" >/dev/null
    healthy=0
    for _ in $(seq 1 36); do
        state=$(docker inspect --format '{{.State.Health.Status}}' airroute-streamlit)
        if [[ "$state" == healthy ]]; then healthy=1; break; fi
        if [[ "$state" == unhealthy ]]; then break; fi
        sleep 5
    done
    if (( ! healthy )); then echo 'Streamlit health check failed; rolling back'; exit 1; fi
    if (( previous )); then docker rm airroute-streamlit-previous >/dev/null; fi
    trap - EXIT
    echo 'Streamlit ready on instance loopback port 8501. Use an SSM tunnel.'
elif [[ "$ACTION" == etl ]]; then
    if docker inspect airroute-etl >/dev/null 2>&1; then
        echo 'An ETL container already exists; inspect it before retrying.'
        exit 1
    fi
    resume=0
    secret_file=$(mktemp /run/airroute-etl.XXXXXX)
    chmod 600 "$secret_file"
    cleanup() {
        code=$?
        trap - EXIT
        docker rm -f airroute-etl >/dev/null 2>&1 || true
        rm -f "$secret_file"
        if (( resume )); then docker start airroute-streamlit >/dev/null; fi
        exit "$code"
    }
    trap cleanup EXIT
    trap 'exit 143' TERM
    trap 'exit 130' INT
    if [[ "$SKIP_INGESTION" == 0 ]]; then
        key=$(aws ssm get-parameter --region "$REGION" --name "$PARAMETER" \
            --with-decryption --query Parameter.Value --output text)
        if [[ -z "$key" || "$key" == *$'\n'* || "$key" == *$'\r'* ]]; then
            echo 'Geodair key must be a nonempty single line'; exit 1
        fi
        printf 'GEODAIR_API_KEY=%s\n' "$key" > "$secret_file"
        unset key
    fi
    if [[ $(docker inspect --format '{{.State.Running}}' airroute-streamlit 2>/dev/null || true) == true ]]; then
        docker stop airroute-streamlit >/dev/null
        resume=1
    fi
    args=()
    if [[ "$SKIP_INGESTION" == 1 ]]; then args+=(--skip-ingestion); fi
    docker run --name airroute-etl "${common[@]}" --memory=512m --memory-swap=512m \
        --tmpfs /app/logs:size=32m,uid=10001,gid=10001,mode=0700 \
        --env-file "$secret_file" -e AWS_DEFAULT_REGION="$REGION" \
        -e AIR_QUALITY_BUCKET="$BUCKET" "$IMAGE" "${args[@]}"
else
    echo 'Unknown action'; exit 1
fi
