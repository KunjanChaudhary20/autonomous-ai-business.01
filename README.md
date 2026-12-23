# Autonomous AI Business Operations Platform (AABOP)

AABOP is a staged project to build a controlled AI business-operations platform. Its planned modules are customer support, finance, business analysis, task management, and security/compliance. AI agents may propose actions; deterministic application policy authorizes execution, and high-risk actions require human approval.

## Current milestone
This repository contains the initial FastAPI service scaffold, health/readiness endpoints, baseline architecture and security documentation, and a Render deployment blueprint. It is not yet the complete multi-agent application; authentication, database persistence, frontend, agents and approval workflows remain planned implementation milestones.

## Deploy on Render
The `render.yaml` file defines a Docker web service for the API. In Render, choose **New → Blueprint**, connect this repository, and apply the blueprint. Render will build the backend Dockerfile and expose `/health` as the health check. No database or Redis is used by the current scaffold; add managed services when those features are implemented.

## Run locally
From the repository root:

```bash
cd backend
python -m venv .venv
# Windows: .venv\\Scripts\\activate
# macOS/Linux: source .venv/bin/activate
pip install -e ".[dev]"
```

Create a `.env` file in the repository root with a random `APP_SECRET_KEY` of at least 32 characters, then run:

```bash
uvicorn app.main:app --app-dir backend --reload
```

Check `/health`, `/ready`, and `/docs` on the local server.

## Project documents
See `docs/` for the requirements, architecture, security design, and 12-week development plan. Never commit real secrets or credentials.