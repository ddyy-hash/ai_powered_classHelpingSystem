#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
ENV_FILE="${1:-$ROOT_DIR/deploy/env/local-prod.env}"

python3 "$ROOT_DIR/scripts/deploy_stack.py" prepare --env-file "$ENV_FILE"
