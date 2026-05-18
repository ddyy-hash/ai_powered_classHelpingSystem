# Local Deployment

This directory contains the production-oriented local deployment stack for the research-grade platform.

## Official Frontend

- The official deployable frontend is `frontend/` (Vue + Vite).
- The legacy root Next.js app is not part of this deployment flow.

## Files

- `compose.core.yml`: required services for the research-grade platform
- `compose.extend.yml`: optional services for async, observability, timeseries, and GPU VLM engine
- `env/*.example`: deployment environment templates
- `caddy/Caddyfile`: public reverse proxy entry
- `docker/*.Dockerfile`: production images
- `scripts/*.sh`: Ubuntu-friendly wrappers

## Quick Start

1. Copy an environment template:

```bash
cp deploy/env/local-prod.env.example deploy/env/local-prod.env
```

2. Validate environment and Docker:

```bash
python scripts/deploy_stack.py prepare --env-file deploy/env/local-prod.env
```

3. Start the core stack:

```bash
python scripts/deploy_stack.py up --env-file deploy/env/local-prod.env
```

4. Run health checks:

```bash
python scripts/deploy_stack.py check --env-file deploy/env/local-prod.env
```

## Optional GPU VLM Engine

To enable an OpenAI-compatible local GPU VLM engine for the sidecar:

```bash
docker compose \
  --env-file deploy/env/public-prod.env \
  -f deploy/compose.core.yml \
  -f deploy/compose.extend.yml \
  --profile vlm-engine \
  up -d --build
```

Set:

- `VLM_SIDECAR_ENGINE=openai_compat`
- `VLM_UPSTREAM_BASE_URL=http://vlm-engine:8000/v1`

The backend will continue to use `RESEARCH_VLM_ENDPOINT=http://vlm-sidecar:8010`.
