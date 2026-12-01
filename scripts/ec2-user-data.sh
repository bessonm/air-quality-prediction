#!/bin/bash
set -euo pipefail
# Amazon Linux 2023 x86_64. SSM Agent is supplied by the official AMI.
dnf install -y docker awscli-2
systemctl enable --now docker
systemctl enable --now amazon-ssm-agent
# Runtime state; the security group exposes only the Streamlit application port.
install -d -m 0700 /var/lib/aifs
