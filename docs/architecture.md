# Architecture — AABOP

## Decision
Use a modular monolith with asynchronous workers for the first release. Module boundaries should allow future service extraction.

## Components
React/TypeScript client; FastAPI API; authentication/RBAC; application services; workflow manager; LangGraph orchestrator; five agents; deterministic policy/tool gateway; PostgreSQL/pgvector; Redis/Celery; audit and observability.

## Trust boundary
The LLM is untrusted and may propose typed actions only. Deterministic policy code checks actor, agent capability, resource scope, risk, approval state and input schema before executing a tool.

## Agent boundaries
Support: approved knowledge and constrained email.
Finance: invoice parsing and finance validation.
Analyst: read-only approved datasets.
Task manager: constrained task operations.
Security: read-only audit analysis and alert creation.

## Candidate tables
users, roles, permissions, user_roles, agents, agent_tool_permissions, workflows, workflow_runs, agent_runs, customers, invoices, tasks, approvals, audit_logs, notifications, knowledge_documents.

## Workflow states
pending, running, waiting_approval, completed, failed, cancelled, rejected, expired.

## Reliability
Bounded retries, timeouts, idempotency keys, dead-letter handling and persisted workflow state.
