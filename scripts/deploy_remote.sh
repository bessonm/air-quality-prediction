#!/usr/bin/env bash
# Executed as root through SSM. Only validated image digests and nonsecret settings
# appear in the SSM command; the Geodair key is read locally from Parameter Store.
set -Eeuo pipefail
exec 9>/run/aifs-control.lock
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
    if docker inspect aifs-streamlit-previous >/dev/null 2>&1; then
        echo 'Previous rollback container exists; inspect/recover it before another deployment.'
        exit 1
    fi
    # A separate bridge allows migration from the old internal aifs-web network.
    if ! docker network inspect aifs-public >/dev/null 2>&1; then
        docker network create --opt com.docker.network.bridge.name=aifs-public0 aifs-public >/dev/null
    fi
    [[ $(docker network inspect --format '{{.Internal}}' aifs-public) == false ]] || exit 1
    [[ $(docker network inspect --format '{{index .Options "com.docker.network.bridge.name"}}' aifs-public) == aifs-public0 ]] || exit 1
    # Permit browser responses, but block connections initiated by Streamlit,
    # including IMDS credentials. Restore the rule after Docker restarts.
    cat > /etc/systemd/system/aifs-web-firewall.service <<'UNIT'
[Unit]
Description=AirRoute dashboard egress isolation
After=docker.service
Requires=docker.service
PartOf=docker.service

[Service]
Type=oneshot
RemainAfterExit=yes
ExecStart=/bin/sh -c 'iptables -C DOCKER-USER -i aifs-public0 -m conntrack ! --ctstate ESTABLISHED,RELATED -j DROP 2>/dev/null || iptables -I DOCKER-USER 1 -i aifs-public0 -m conntrack ! --ctstate ESTABLISHED,RELATED -j DROP'

[Install]
WantedBy=docker.service
UNIT
    systemctl daemon-reload
    systemctl enable aifs-web-firewall.service >/dev/null
    systemctl restart aifs-web-firewall.service
    [[ "$RELEASE_ID" =~ ^[a-f0-9]{32}$ ]] || { echo 'Invalid model release ID'; exit 1; }
    # Download to a unique path: a failed preparation never changes the active release.
    release_dir=$(mktemp -d /var/lib/aifs/release.XXXXXX)
    chown 10001:10001 "$release_dir"
    docker run --rm --name aifs-prepare "${common[@]}" \
        --memory=768m --memory-swap=768m --entrypoint python \
        -v "$release_dir:/models" -e AWS_DEFAULT_REGION="$REGION" \
        -e AIR_QUALITY_BUCKET="$BUCKET" "$IMAGE" scripts/prepare_release.py \
        --release "$RELEASE_ID" --image "$IMAGE" --output /models
    previous=0
    rollback() {
        code=$?
        trap - EXIT
        if (( code != 0 )); then
            docker rm -f aifs-streamlit >/dev/null 2>&1 || true
            if (( previous )); then
                docker rename aifs-streamlit-previous aifs-streamlit
                docker start aifs-streamlit >/dev/null
            fi
        fi
        exit "$code"
    }
    if docker inspect aifs-streamlit >/dev/null 2>&1; then
        docker stop aifs-streamlit >/dev/null
        docker rename aifs-streamlit aifs-streamlit-previous || { docker start aifs-streamlit; exit 1; }
        previous=1
    fi
    trap rollback EXIT
    docker run -d --name aifs-streamlit --restart unless-stopped \
        "${common[@]}" --network aifs-public --memory=768m --memory-swap=768m \
        -v "$release_dir:/models:ro" -e AWS_EC2_METADATA_DISABLED=true \
        -p 0.0.0.0:8501:8501 "$IMAGE" >/dev/null
    healthy=0
    for _ in $(seq 1 36); do
        state=$(docker inspect --format '{{.State.Health.Status}}' aifs-streamlit)
        if [[ "$state" == healthy ]]; then healthy=1; break; fi
        if [[ "$state" == unhealthy ]]; then break; fi
        sleep 5
    done
    if (( ! healthy )); then echo 'Streamlit health check failed; rolling back'; exit 1; fi
    if (( previous )); then docker rm aifs-streamlit-previous >/dev/null; fi
    trap - EXIT
    echo 'Streamlit ready at http://<EC2-public-IP>:8501 (see infra status).'
elif [[ "$ACTION" == etl ]]; then
    if docker inspect aifs-etl >/dev/null 2>&1; then
        echo 'An ETL container already exists; inspect it before retrying.'
        exit 1
    fi
    resume=0
    secret_file=$(mktemp /run/aifs-etl.XXXXXX)
    chmod 600 "$secret_file"
    cleanup() {
        code=$?
        trap - EXIT
        docker rm -f aifs-etl >/dev/null 2>&1 || true
        rm -f "$secret_file"
        if (( resume )); then docker start aifs-streamlit >/dev/null; fi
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
    if [[ $(docker inspect --format '{{.State.Running}}' aifs-streamlit 2>/dev/null || true) == true ]]; then
        docker stop aifs-streamlit >/dev/null
        resume=1
    fi
    args=()
    if [[ "$SKIP_INGESTION" == 1 ]]; then args+=(--skip-ingestion); fi
    docker run --name aifs-etl "${common[@]}" --memory=512m --memory-swap=512m \
        --tmpfs /app/logs:size=32m,uid=10001,gid=10001,mode=0700 \
        --env-file "$secret_file" -e AWS_DEFAULT_REGION="$REGION" \
        -e AIR_QUALITY_BUCKET="$BUCKET" "$IMAGE" "${args[@]}"
else
    echo 'Unknown action'; exit 1
fi
