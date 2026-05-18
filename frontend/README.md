# Frontend

The frontend is a Vue 3 and Vite single-page application that acts as the user-facing console for the platform. It brings together AI chat, knowledge graph visualization, homework review, exercise generation, student portrait, warning dashboards, integrations, and agent configuration flows.

## Main Views

- `Intro.vue`: landing and capability presentation.
- `Dashboard.vue`: operational overview.
- `Knowledge.vue` and `KnowledgeGraph.vue`: retrieval and graph exploration surfaces.
- `Homework.vue`, `Exercise.vue`, and `Evaluation.vue`: teaching workflow interfaces.
- `Portrait.vue` and `Warning.vue`: student portrait and alerting views.
- `Chat.vue`: AI interaction surface.
- `Integrations.vue` and `Settings.vue`: external platform and runtime configuration.

## Frontend Stack

- Vue 3
- Vite
- Element Plus
- Pinia
- Three.js
- vis-network
- Cytoscape

## Development

```bash
cd frontend
npm install
npm run dev
```

## Build

```bash
cd frontend
npm run build
```

## Notes

- The repository excludes `node_modules`, preview logs, and local Playwright inspection caches.
- Static models and media used by the application remain under `public/` when they are part of the product experience rather than local runtime downloads.
