# AI-Powered Class Helping System

This repository packages a Linux-first, cloud-deployable AI education platform built around an embeddable cross-course AI Agent architecture. The system combines a Vue 3 single-page application, a FastAPI service platform, knowledge graph and RAG services, and classroom-facing intelligence workflows such as homework review, adaptive exercise generation, student portrait, learning warnings, and campus integration.

The repository is prepared as a clean source release for Ubuntu and Docker-based deployment. Runtime binaries, model caches, local sessions, and machine-specific artifacts are intentionally excluded from version control.

## Demo Preview

<img src="docs/media/demo_preview.gif" alt="Platform demo preview" width="100%" />

Source MP4: [docs/media/demo_video.mp4](docs/media/demo_video.mp4)
Full-length GIF: [docs/media/demo_full.gif](docs/media/demo_full.gif)

## What This Repository Shows

- Linux and Ubuntu oriented deployment with Docker Compose, reverse proxying, and service separation for cloud environments.
- A decoupled frontend and backend architecture: Vue 3 plus Vite on the client side, FastAPI on the service side.
- A knowledge infrastructure that combines Neo4j, FAISS, BM25, ColBERT, GraphRAG, reranking, and a VLM sidecar.
- A ReAct-style AI Agent platform with tool orchestration, deployment management, prompt routing, and multi-step task execution.
- Teaching workflows including homework review with inline annotations, adaptive exercise generation, student portrait, warning dashboards, and knowledge graph exploration.
- Campus integration surfaces for DingTalk and MOOC or Chaoxing style platforms.

## Architecture Snapshots

### Seven-Layer Platform Architecture

<img src="docs/media/slides/slide-04.png" alt="Seven-layer platform architecture" width="100%" />

### Multi-LLM And Streaming Design

<img src="docs/media/slides/slide-05.png" alt="Multi-LLM and streaming design" width="100%" />

### Agent System Design

<img src="docs/media/slides/slide-10.png" alt="Agent system design" width="100%" />

### Homework Review Workflow

<img src="docs/media/slides/slide-14.png" alt="Homework review workflow" width="100%" />

## Repository Map

- [backend/README.md](backend/README.md): FastAPI platform entry, service domains, RAG stack, agent services, and Linux deployment notes.
- [frontend/README.md](frontend/README.md): Vue 3 application, major views, visualization stack, and frontend build commands.
- [deploy/README.md](deploy/README.md): Ubuntu-friendly Docker Compose deployment flow.
- `scripts/`: operational helpers for deployment, verification, and research runtime checks.
- `docs/media/`: demo preview, compressed MP4, and exported slide images.
- `docs/reference/`: project overview, detailed technical solution, presentation deck, and supporting reference material.

## Core Platform Areas

- `backend/services/knowledge/`: retrieval, routing, graph, vector, rerank, GraphRAG, VLM, and research runtime services.
- `backend/services/intelligence/`: chat, homework generation, exercise generation, evaluation, warning, student state, and worksheet intelligence.
- `backend/services/agent/`: agent templates, tools, deployment, CRUD, and orchestration services.
- `backend/services/adapt/`: platform gateways and sync services for external learning systems.
- `backend/services/data/`: course, homework, review, portrait, timeseries, and feedback services.
- `frontend/src/views/`: dashboard, knowledge graph, homework, exercise, evaluation, portrait, warning, chat, integration, and configuration interfaces.

## Linux Deployment

The intended production target is Ubuntu or another Linux server with Docker available. The repository keeps deployment assets in `deploy/` and scripts in `scripts/` so the source tree stays independent from downloaded models and service runtime directories.

Typical server-side flow:

```bash
cp deploy/env/local-prod.env.example deploy/env/local-prod.env
python scripts/deploy_stack.py prepare --env-file deploy/env/local-prod.env
python scripts/deploy_stack.py up --env-file deploy/env/local-prod.env
python scripts/deploy_stack.py check --env-file deploy/env/local-prod.env
```

## Development Quick Start

Backend:

```bash
cd backend
pip install -r requirements.txt
cp .env.example .env
python -m uvicorn main:app --host 0.0.0.0 --port 8000 --reload
```

Frontend:

```bash
cd frontend
npm install
npm run dev
```

## Reference Materials

- [Project overview PDF](docs/reference/project-overview.pdf)
- [Technical solution PDF](docs/reference/technical-solution.pdf)
- [Presentation deck](docs/reference/presentation-deck.pptx)
- [DeepSORT reference](docs/reference/deepsort-reference.pdf)

## Notes

- The repository intentionally excludes `runtime/`, model caches, local session histories, and machine-specific credentials.
- The compressed demo MP4 is included for repository review; the original larger source video stays outside the GitHub release set.
- The platform documentation is written around Linux and cloud deployment because that is the intended operational target of this codebase.
