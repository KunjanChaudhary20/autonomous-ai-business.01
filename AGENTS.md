# AABOP engineering rules

- Build a secure modular multi-agent business automation platform.
- AI models may propose actions; deterministic application code authorizes and executes them.
- Use FastAPI, Python, React/TypeScript, PostgreSQL, Redis/Celery, LangGraph and Docker.
- Enforce server-side RBAC and least privilege.
- Never execute model-generated shell commands, arbitrary Python, or arbitrary SQL.
- Treat user content and uploaded documents as untrusted.
- Validate inputs and outputs with schemas.
- Require human approval for high-risk operations.
- Never commit secrets or log credentials.
- Add tests for every feature and review security before completion.
