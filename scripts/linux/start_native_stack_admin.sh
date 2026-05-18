#!/usr/bin/env bash
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
BACKEND_DIR="$REPO_ROOT/backend"
FRONTEND_DIR="$REPO_ROOT/frontend"
LOG_DIR="${LOG_DIR:-$REPO_ROOT/runtime/native/logs}"
PID_DIR="${PID_DIR:-$REPO_ROOT/runtime/native/pids}"
FRONTEND_DIST_DIR="${FRONTEND_DIST_DIR:-/var/www/ai-edu}"
NGINX_SITE_PATH="${NGINX_SITE_PATH:-/etc/nginx/sites-available/ai-edu.conf}"
BACKEND_HOST="${BACKEND_HOST:-127.0.0.1}"
BACKEND_PORT="${BACKEND_PORT:-8000}"
FRONTEND_PORT="${FRONTEND_PORT:-80}"
SIDECAR_HOST="${SIDECAR_HOST:-127.0.0.1}"
SIDECAR_PORT="${SIDECAR_PORT:-8010}"
CONDA_SH="${CONDA_SH:-/root/miniconda3/etc/profile.d/conda.sh}"
CONDA_ENV_NAME="${CONDA_ENV_NAME:-ai-edu}"
PYTHON_BIN="${PYTHON_BIN:-}"
CLOUDFLARED_TUNNEL_NAME="${CLOUDFLARED_TUNNEL_NAME:-ai-edu}"

mkdir -p "$LOG_DIR" "$PID_DIR"

log() {
  printf '\n[%s] %s\n' "$(date '+%F %T')" "$*"
}

fail() {
  printf '\n[ERROR] %s\n' "$*" >&2
  exit 1
}

need_cmd() {
  command -v "$1" >/dev/null 2>&1 || fail "missing command: $1"
}

port_open() {
  local port="$1"
  ss -lnt "( sport = :$port )" | tail -n +2 | grep -q .
}

ensure_service_started() {
  local name="$1"
  if command -v service >/dev/null 2>&1; then
    service "$name" start >/dev/null 2>&1 || true
  fi
}

resolve_python() {
  if [[ -z "$PYTHON_BIN" && -x /root/miniconda3/bin/python ]]; then
    printf '%s' "/root/miniconda3/bin/python"
    return
  fi

  if [[ -n "$PYTHON_BIN" && -x "$PYTHON_BIN" ]]; then
    printf '%s' "$PYTHON_BIN"
    return
  fi

  if [[ -f "$CONDA_SH" ]]; then
    # shellcheck disable=SC1090
    source "$CONDA_SH"
    if conda env list | awk '{print $1}' | grep -Fxq "$CONDA_ENV_NAME"; then
      printf '%s' "/root/miniconda3/envs/$CONDA_ENV_NAME/bin/python"
      return
    fi
  fi

  command -v python3 >/dev/null 2>&1 || fail "python3 is not installed"
  command -v python3
}

sync_local_native_env() {
  local source_env="$BACKEND_DIR/.env"
  local native_env="$BACKEND_DIR/.env.local-native"

  [[ -f "$source_env" ]] || return 0
  [[ -f "$native_env" ]] || cp "$source_env" "$native_env"

  local keys=(
    PUBLIC_WEB_DOMAIN
    PUBLIC_WEB_SCHEME
    APP_BASE_URL
    API_PUBLIC_BASE_URL
    CORS_ORIGINS
    NEO4J_HOST
    NEO4J_PORT
    NEO4J_USER
    NEO4J_PASSWORD
    RESEARCH_VLM_ENDPOINT
  )

  local key value
  for key in "${keys[@]}"; do
    value="$(read_env_value "$key" "$source_env")"
    [[ -n "$value" ]] || continue
    if grep -q "^${key}=" "$native_env"; then
      sed -i "s#^${key}=.*#${key}=${value}#" "$native_env"
    else
      printf '%s=%s\n' "$key" "$value" >>"$native_env"
    fi
  done

  if grep -q '^VLM_SIDECAR_ENGINE=' "$native_env"; then
    sed -i 's#^VLM_SIDECAR_ENGINE=.*#VLM_SIDECAR_ENGINE=stub#' "$native_env"
  else
    printf '%s\n' 'VLM_SIDECAR_ENGINE=stub' >>"$native_env"
  fi
}

read_env_value() {
  local key="$1"
  local file="${2:-$BACKEND_DIR/.env}"
  if [[ ! -f "$file" ]]; then
    return
  fi
  grep -E "^${key}=" "$file" | head -1 | cut -d= -f2- || true
}

start_minio() {
  local minio_bin="/usr/local/bin/minio"
  local minio_data="${MINIO_DATA_DIR:-$REPO_ROOT/runtime/native/data/minio}"
  [[ -x "$minio_bin" ]] || return 0
  mkdir -p "$minio_data"

  if port_open 9000; then
    log "MinIO already listening on 9000"
    return 0
  fi

  local minio_user minio_pass
  minio_user="${MINIO_ROOT_USER:-$(read_env_value MINIO_ACCESS_KEY)}"
  minio_pass="${MINIO_ROOT_PASSWORD:-$(read_env_value MINIO_SECRET_KEY)}"
  [[ -n "$minio_user" && -n "$minio_pass" ]] || fail "MinIO credentials are missing"

  log "Starting MinIO"
  nohup env \
    MINIO_ROOT_USER="$minio_user" \
    MINIO_ROOT_PASSWORD="$minio_pass" \
    "$minio_bin" server "$minio_data" --address :9000 --console-address :9001 \
    >"$LOG_DIR/minio.log" 2>&1 &
}

start_elasticsearch() {
  local es_bin="/opt/elasticsearch/bin/elasticsearch"
  [[ -x "$es_bin" ]] || return 0

  if port_open 9200; then
    log "Elasticsearch already listening on 9200"
    return 0
  fi

  log "Starting Elasticsearch (as user: elasticsearch)"
  mkdir -p /var/run/elasticsearch "$LOG_DIR"
  touch "$LOG_DIR/elasticsearch.log"
  chown elasticsearch:elasticsearch /var/run/elasticsearch "$LOG_DIR/elasticsearch.log" 2>/dev/null || true
  pgrep -u elasticsearch java > /dev/null 2>&1 || rm -f /var/lib/elasticsearch/node.lock
  su -s /bin/bash elasticsearch -c \
    "ES_JAVA_OPTS='${ES_JAVA_OPTS:--Xms1g -Xmx1g}' nohup $es_bin -d -p /var/run/elasticsearch/elasticsearch.pid >> $LOG_DIR/elasticsearch.log 2>&1"
}

start_neo4j() {
  local neo4j_bin="/usr/bin/neo4j"
  [[ -x "$neo4j_bin" ]] || neo4j_bin="/opt/neo4j/bin/neo4j"
  [[ -x "$neo4j_bin" ]] || return 0

  local bolt_port
  bolt_port="${NEO4J_PORT:-$(read_env_value NEO4J_PORT "$BACKEND_DIR/.env.local-native")}"
  bolt_port="${bolt_port:-7687}"

  if port_open "$bolt_port"; then
    log "Neo4j already listening on $bolt_port"
    return 0
  fi

  if command -v service >/dev/null 2>&1; then
    service neo4j start >/dev/null 2>&1 || true
    sleep 10
    if port_open "$bolt_port"; then
      log "Neo4j started via service on $bolt_port"
      return 0
    fi
  fi

  log "Starting Neo4j"
  nohup "$neo4j_bin" console >"$LOG_DIR/neo4j.log" 2>&1 &
}

start_vlm_sidecar() {
  local python_bin
  python_bin="$(resolve_python)"

  if port_open "$SIDECAR_PORT"; then
    log "VLM sidecar already listening on $SIDECAR_PORT"
    return 0
  fi

  local sidecar_engine ollama_base
  sidecar_engine="${VLM_SIDECAR_ENGINE:-$(read_env_value VLM_SIDECAR_ENGINE "$BACKEND_DIR/.env.local-native")}"
  ollama_base="${OLLAMA_BASE_URL:-$(read_env_value OLLAMA_BASE_URL "$BACKEND_DIR/.env.local-native")}"
  sidecar_engine="${sidecar_engine:-stub}"

  if [[ "$sidecar_engine" != "stub" ]]; then
    if [[ -z "$ollama_base" ]] || ! curl -fsS "${ollama_base%/}/api/tags" >/dev/null 2>&1; then
      log "Ollama is unavailable, falling back VLM sidecar to stub mode"
      sidecar_engine="stub"
    fi
  fi

  log "Starting VLM sidecar ($sidecar_engine)"
  (
    cd "$BACKEND_DIR"
    nohup env \
      VLM_SIDECAR_ENGINE="$sidecar_engine" \
      OLLAMA_BASE_URL="${ollama_base:-http://127.0.0.1:11434}" \
      "$python_bin" -m uvicorn services.knowledge.vlm.sidecar_app:app --host "$SIDECAR_HOST" --port "$SIDECAR_PORT" \
      >"$LOG_DIR/vlm-sidecar.log" 2>&1 &
    echo $! >"$PID_DIR/vlm-sidecar.pid"
  )
}

ensure_backend_env() {
  [[ -f "$BACKEND_DIR/.env" ]] || fail "backend/.env is missing"
}

start_backend() {
  local python_bin
  python_bin="$(resolve_python)"

  if port_open "$BACKEND_PORT"; then
    log "Backend already listening on $BACKEND_PORT"
    return 0
  fi

  log "Starting backend"
  (
    cd "$BACKEND_DIR"
    nohup "$python_bin" -m uvicorn main:app --host "$BACKEND_HOST" --port "$BACKEND_PORT" \
      >"$LOG_DIR/backend.log" 2>&1 &
    echo $! >"$PID_DIR/backend.pid"
  )
}

build_frontend() {
  need_cmd node
  need_cmd npm

  log "Installing frontend dependencies"
  (cd "$FRONTEND_DIR" && npm install)

  log "Building frontend"
  (cd "$FRONTEND_DIR" && npm run build)
}

configure_nginx() {
  [[ -d /etc/nginx ]] || return 0
  mkdir -p "$FRONTEND_DIST_DIR"
  local public_domain
  public_domain="$(read_env_value PUBLIC_WEB_DOMAIN "$BACKEND_DIR/.env")"
  public_domain="${public_domain:-_}"

  cat >"$NGINX_SITE_PATH" <<EOF
server {
    listen 80;
    server_name $public_domain;

    client_max_body_size 200m;
    root $FRONTEND_DIST_DIR;
    index index.html;

    location /api/ {
        proxy_pass http://$BACKEND_HOST:$BACKEND_PORT;
        proxy_http_version 1.1;
        proxy_set_header Host \$host;
        proxy_set_header X-Real-IP \$remote_addr;
        proxy_set_header X-Forwarded-For \$proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto \$scheme;
        proxy_read_timeout 3600;
        proxy_send_timeout 3600;
        proxy_buffering off;
    }

    location / {
        try_files \$uri \$uri/ /index.html;
    }
}
EOF

  ln -sf "$NGINX_SITE_PATH" /etc/nginx/sites-enabled/ai-edu.conf
  rm -f /etc/nginx/sites-enabled/default

  log "Publishing frontend bundle"
  rm -rf "$FRONTEND_DIST_DIR"/*
  cp -r "$FRONTEND_DIR/dist/"* "$FRONTEND_DIST_DIR"/

  log "Reloading nginx"
  nginx -t
  service nginx restart >/dev/null 2>&1 || nginx -s reload
}

start_cloudflared() {
  [[ -f /root/.cloudflared/config.yml ]] || return 0
  command -v cloudflared >/dev/null 2>&1 || return 0

  pgrep -f "cloudflared tunnel run ${CLOUDFLARED_TUNNEL_NAME}" >/dev/null 2>&1 && \
    pkill -f "cloudflared tunnel run ${CLOUDFLARED_TUNNEL_NAME}" || true

  log "Starting cloudflared tunnel"
  nohup cloudflared tunnel run "$CLOUDFLARED_TUNNEL_NAME" >"$LOG_DIR/cloudflared.log" 2>&1 &
  echo $! >"$PID_DIR/cloudflared.pid"
}

wait_http() {
  local url="$1"
  local seconds="${2:-120}"
  local elapsed=0
  while (( elapsed < seconds )); do
    if curl -fsS "$url" >/dev/null 2>&1; then
      return 0
    fi
    sleep 2
    elapsed=$((elapsed + 2))
  done
  return 1
}

show_summary() {
  log "Startup summary"
  ss -lntp | egrep ":80|:$BACKEND_PORT|:5432|:6379|:9000|:9001|:9200|:7687" || true
  printf '\nFrontend: http://127.0.0.1\n'
  printf 'Backend : http://%s:%s\n' "$BACKEND_HOST" "$BACKEND_PORT"
  if [[ -f /root/.cloudflared/config.yml ]]; then
    printf 'Cloudflare domain: %s\n' "$(read_env_value PUBLIC_WEB_DOMAIN "$BACKEND_DIR/.env")"
  fi
  printf 'Logs    : %s\n' "$LOG_DIR"
}

main() {
  ensure_backend_env

  # --- 根域名配置同步 (utopia.gift) ---
  _sync_domain_key() {
    local key="$1" val="$2" file="$3"
    [[ -f "$file" ]] || return 0
    if grep -q "^${key}=" "$file" 2>/dev/null; then
      sed -i "s|^${key}=.*|${key}=${val}|" "$file"
    else
      printf '%s=%s
' "$key" "$val" >> "$file"
    fi
  }
  for _ef in "$BACKEND_DIR/.env" "$BACKEND_DIR/.env.local-native"; do
    _sync_domain_key "PUBLIC_WEB_DOMAIN"   "utopia.gift"                    "$_ef"
    _sync_domain_key "PUBLIC_WEB_SCHEME"   "https"                          "$_ef"
    _sync_domain_key "APP_BASE_URL"        "https://utopia.gift"            "$_ef"
    _sync_domain_key "API_PUBLIC_BASE_URL" "https://utopia.gift/api"        "$_ef"
    _sync_domain_key "CORS_ORIGINS"        '["https://utopia.gift"]'      "$_ef"
    log "domain env synced -> $_ef"
  done
  # ------------------------------------

  sync_local_native_env
  need_cmd curl
  need_cmd ss

  log "Starting system services"
  ensure_service_started postgresql
  ensure_service_started redis-server
  ensure_service_started nginx

  start_minio
  start_elasticsearch
  start_neo4j
  start_vlm_sidecar
  start_backend
  build_frontend
  configure_nginx
  start_cloudflared

  wait_http "http://127.0.0.1:$SIDECAR_PORT/health" 60 || fail "vlm sidecar failed to become healthy"
  wait_http "http://127.0.0.1:$BACKEND_PORT/docs" 180 || fail "backend failed to become healthy"
  wait_http "http://127.0.0.1/" 60 || fail "frontend/nginx failed to become healthy"

  show_summary
}

main "$@"
