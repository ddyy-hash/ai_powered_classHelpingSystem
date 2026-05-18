# Backend

The backend is the primary FastAPI application for the platform. Its entry point is [main.py](main.py), which aggregates the platform routers and service modules into one deployable API surface.

## Responsibilities

- Expose platform APIs for authentication, configuration, registry, agent management, and workflow execution.
- Provide knowledge services for graph search, vector search, retrieval, reranking, GraphRAG, VLM access, and research runtime routing.
- Provide teaching intelligence services for chat, homework review, exercise generation, IRT and Fisher based diagnosis, student portrait, warning, and evaluation.
- Expose gateway and sync services for external systems such as DingTalk and MOOC or Chaoxing style integrations.
- Support Linux-first cloud deployment with PostgreSQL, Redis, Neo4j, MinIO, Elasticsearch, and optional GPU-backed VLM services.

## Service Domains

- `services/base/`: auth, config, registry, cache, flow, scheduler, and model credentials.
- `services/knowledge/`: RAG, graph, vector, BM25, ColBERT, rerank, GraphRAG, VLM, prompt, and monitoring services.
- `services/intelligence/`: chat, annotation, parsing, evaluation, exercise, homework generation, learning diagnosis, student state, warning, and worksheet services.
- `services/agent/`: template, tools, deploy, destroy, and CRUD services for the AI Agent platform.
- `services/adapt/`: external gateway and synchronization services.
- `services/data/`: course, homework, review, portrait, timeseries, and feedback services.
- `services/visual/`: presentation and display endpoints used by the frontend.

## Representative Capability Mapping

- `services/knowledge/rag/`, `search/`, `rerank/`, `vector/`, `bm25_search/`, and `colbert/`: hybrid retrieval and answer generation.
- `services/knowledge/graph/`, `graph_search/`, `graphrag/`, `graphiti/`, and `k2graph/`: knowledge graph construction, graph retrieval, temporal graph memory, and route planning.
- `services/intelligence/homework_gen/` and `services/data/homework_review/`: assignment generation, page analysis, OCR-assisted review, and inline annotation.
- `services/intelligence/exercise/`, `learning_diagnosis/`, `student_state/`, and `warning/`: IRT and Fisher driven recommendation, learner diagnosis, mastery prediction, and early warning analytics.
- `services/data/portrait/`: panoramic portrait, learning path, weak-point extraction, realtime mastery snapshots, teacher reports, and comparative learner views.
- `services/agent/`: ReAct-style tool use, agent configuration, deployment, and orchestration.
- `services/adapt/gateway/` and `services/adapt/sync/`: DingTalk and MOOC or Chaoxing style integration, binding, sync, and notification flows.

## Quick Start

```bash
cd backend
pip install -r requirements.txt
cp .env.example .env
python -m uvicorn main:app --host 0.0.0.0 --port 8000 --reload
```

## Verification

Fast syntax verification:

```bash
python -m compileall -q .
```

Project tests from the backend directory:

```bash
pytest
```

Or from the repository root:

```bash
python scripts/research_ops.py pytest
```

## Linux Deployment Notes

The production deployment path is rooted in the repository-level `deploy/` stack, not the older backend-local compose files. Use:

- [../deploy/README.md](../deploy/README.md)
- [../deploy/compose.core.yml](../deploy/compose.core.yml)
- [../deploy/compose.extend.yml](../deploy/compose.extend.yml)
- [../scripts/deploy_stack.py](../scripts/deploy_stack.py)

This backend repository copy intentionally excludes downloaded runtime models, local session histories, and local storage data so the source tree stays portable across Ubuntu servers and cloud environments.
