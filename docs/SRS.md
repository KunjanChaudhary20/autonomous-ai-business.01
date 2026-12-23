# Software Requirements Specification — AABOP

Version 1.0 | Baseline

## Purpose
Coordinate five specialized AI agents to automate bounded business workflows under deterministic authorization, policy, approval and audit controls.

## Roles
- Super Admin: users, roles, agent configuration and security.
- Business Manager: workflows, approvals and reports.
- Employee: assigned tasks and permitted workflows.

## Functional requirements
- FR01: secure identity, login, MFA, token lifecycle and session revocation.
- FR02: agent configuration, activation, tool allowlists and execution history.
- FR03: orchestration, routing, state, validation, budgets and audit.
- FR04: support agent classifies enquiries, retrieves approved knowledge and drafts/sends permitted replies.
- FR05: finance agent parses invoices, extracts fields, detects duplicates and flags anomalies.
- FR06: analyst agent analyzes validated datasets and generates evidence-backed reports.
- FR07: task agent creates, prioritizes, assigns and tracks tasks.
- FR08: security agent analyzes audit events and creates alerts; it cannot grant permissions.
- FR09: high-risk actions require authorized human approval.
- FR10: audit records actor, action, target, time, outcome and correlation ID.

## Non-functional requirements
Modular documented APIs; async AI execution; least privilege; secure defaults; input validation; target 80% backend unit coverage; Docker local and cloud deployment; documented backup and recovery.

## Out of scope
Autonomous banking transfers, unrestricted browsing, arbitrary code execution, autonomous permission changes and production tax/accounting filings.

## Acceptance
All five agents execute bounded workflows; unauthorized actions are denied; high-risk actions require approval; audit records are searchable; critical security tests pass; local/cloud deployments are demonstrated.
