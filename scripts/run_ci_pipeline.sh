#!/usr/bin/env bash
# OIDC credentials are inherited by the process, never written into an image.
set -euo pipefail
[[ "$IMAGE" =~ ^ghcr\.io/${GITHUB_REPOSITORY,,}-(etl|streamlit)@sha256:[a-f0-9]{64}$ ]] || { echo 'Expected this repository image by digest'; exit 1; }
credentials=(-e AWS_ACCESS_KEY_ID -e AWS_SECRET_ACCESS_KEY -e AWS_SESSION_TOKEN
             -e AWS_DEFAULT_REGION -e AIR_QUALITY_BUCKET -e AWS_EC2_METADATA_DISABLED=true)
if [[ "$OPERATION" == data ]]; then
    [[ "$IMAGE" == *-etl@sha256:* ]] || exit 1
    if [[ "${DATA_MODE:-update}" == bootstrap ]]; then
        git lfs pull --include='data/raw/geodair/*.csv,data/raw/meteofrance/*.csv.gz' --exclude='data/raw/geodair/*_chunks/**'
        docker run --rm "${credentials[@]}" --entrypoint python \
            -v "$PWD/data:/historical:ro" "$IMAGE" scripts/upload_historical_data.py --data-dir /historical
    elif [[ "${DATA_MODE:-update}" != update ]]; then
        echo 'Unknown data mode'; exit 1
    fi
    args=()
    if [[ "${SKIP_INGESTION:-false}" == true ]]; then
        args+=(--skip-ingestion)
    else
        GEODAIR_API_KEY=$(aws ssm get-parameter --region "$AWS_DEFAULT_REGION" \
            --name "/${PROJECT}/geodair-api-key" --with-decryption --query Parameter.Value --output text)
        export GEODAIR_API_KEY
        trap 'unset GEODAIR_API_KEY' EXIT
    fi
    docker run --rm "${credentials[@]}" -e GEODAIR_API_KEY "$IMAGE" "${args[@]}"
elif [[ "$OPERATION" == train ]]; then
    [[ "$IMAGE" == *-streamlit@sha256:* ]] || exit 1
    output_dir=$(mktemp -d)
    chmod 0777 "$output_dir"
    trap 'rm -rf "$output_dir"' EXIT
    docker run --rm "${credentials[@]}" -e SOURCE_IMAGE="$IMAGE" \
        -e RELEASE_OUTPUT=/output/release-id -v "$output_dir:/output" \
        --entrypoint python "$IMAGE" scripts/train_models.py
    release=$(cat "$output_dir/release-id")
    [[ "$release" =~ ^[a-f0-9]{32}$ ]] || exit 1
    printf 'release=%s\n' "$release" >> "$GITHUB_OUTPUT"
    printf 'Model release: %s\n' "$release" >> "$GITHUB_STEP_SUMMARY"
else
    echo 'Unknown pipeline operation'; exit 1
fi
