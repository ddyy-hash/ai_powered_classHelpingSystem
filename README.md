# AI-Powered Class Helping System

This repository packages a Linux-first, cloud-deployable AI education platform built around an embeddable cross-course AI Agent architecture. The system combines a Vue 3 single-page application, a FastAPI service platform, knowledge graph and RAG services, and classroom-facing intelligence workflows such as homework review, adaptive exercise generation, student portrait, learning warnings, and campus integration.

The repository is prepared as a clean source release for Ubuntu and Docker-based deployment. Runtime binaries, model caches, local sessions, and machine-specific artifacts are intentionally excluded from version control.

## Full Demo

<img src="docs/media/demo_full.gif" alt="Full platform demo" width="100%" />

Source MP4: [docs/media/demo_video.mp4](docs/media/demo_video.mp4)
Quick preview GIF: [docs/media/demo_preview.gif](docs/media/demo_preview.gif)

## What This Repository Shows

- Linux and Ubuntu oriented deployment with Docker Compose, reverse proxying, and service separation for cloud environments.
- A decoupled frontend and backend architecture: Vue 3 plus Vite on the client side, FastAPI on the service side.
- A knowledge infrastructure that combines Neo4j, FAISS, BM25, ColBERT, GraphRAG, reranking, and a VLM sidecar.
- A ReAct-style AI Agent platform with tool orchestration, deployment management, prompt routing, and multi-step task execution.
- Teaching workflows including homework review with inline annotations, IRT and Fisher based diagnosis, mastery prediction, adaptive exercise generation, student portrait, warning dashboards, and knowledge graph exploration.
- Campus integration surfaces for DingTalk and MOOC or Chaoxing style platforms.

## Core Product Modules

- Knowledge base system: five-stage hybrid retrieval, reranking, semantic cache, and hallucination suppression for course-grounded question answering.
- Knowledge graph system: static course graph, temporal dynamic graph, and personalized mastery layer, plus shortest-path learning route planning and community detection.
- AI Agent system: ReAct reasoning loop, built-in toolchain, task delegation, deployment management, and session memory.
- Learning diagnosis and student portrait: IRT and Fisher-information based capability estimation, mastery scoring, seven-day mastery prediction, six-dimensional learner profiling, and graph-backed learning path generation.
- Homework review center: document preprocessing, layout analysis, VLM understanding, OCR assistance, inline annotation, report generation, and batch review workflows.
- Intelligent warning system: rule-based and model-assisted alerts, six-dimensional risk scoring, predictive warning analytics, intervention suggestions, and trend dashboards.
- Exercise center: IRT and Fisher driven adaptive recommendation, difficulty stratification, rotating question-bank generation, and closed-loop update from learner responses.
- External platform integration: DingTalk single sign-on and push flows, MOOC or Chaoxing style synchronization, and cross-platform data fusion.

## Technical Highlights

- Five-stage hybrid RAG pipeline with query rewrite, four-path retrieval, reciprocal rank fusion, cross-encoder reranking, and streaming generation.
- Three-layer graph architecture that combines K2-18 static course graphs, Graphiti temporal memory, and personalized mastery coverage.
- Multi-LLM adaptation with Kimi as the primary generation model and Qwen, OpenAI, Claude, DeepSeek, and Ollama style backends as switchable providers.
- Parallel AI Agent delegation based on a ReAct loop, with runtime tool selection and subtask fan-out for complex teaching workflows.
- IRT and Fisher-information based learner modeling for adaptive exercise recommendation, capability estimation, and mastery prediction.
- Student portrait and warning analytics that connect weak knowledge points, predicted mastery drift, learning-path planning, and early intervention signals.
- Homework review pipeline that joins VLM page understanding, OCR, anchored issue localization, inline annotation, and structured feedback output.
- Linux-first deployment path with Docker Compose, reverse proxying, object storage, graph storage, cache, search engine, and optional GPU-backed VLM serving.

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

## Microservice Coverage

- Base platform services: auth, registry, configuration, scheduler, cache, and model credentials.
- Knowledge services: vector retrieval, BM25 retrieval, ColBERT retrieval, reranking, graph search, GraphRAG, K2 graph building, VLM sidecar access, prompt services, and runtime routing.
- Intelligence services: chat, annotation, parsing, evaluation, exercise generation, homework generation, learner diagnosis, mastery prediction, student state analysis, warning, and worksheet orchestration.
- Agent services: template management, tool registration, CRUD, deployment, destroy, memory, and prompt orchestration.
- Data services: course, homework, homework review, portrait, feedback, timeseries, and teacher-report data flows.
- Adaptation services: DingTalk integration, MOOC or Chaoxing gateway flows, synchronization, notification, and platform data fusion.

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
