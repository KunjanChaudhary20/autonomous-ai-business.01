# Security Design — AABOP

## Principles
Least privilege, deny by default, defense in depth, separation of duties, secure defaults, data minimization and auditability.

## Controls
- Argon2id password hashing, MFA, short-lived access tokens and rotating/revocable refresh tokens.
- Server-side RBAC and resource-level authorization.
- Strict input/output schemas and parameterized database access.
- Tool allowlists and deterministic policy checks.
- No arbitrary model-generated shell, Python or SQL.
- Treat email, documents and retrieved content as untrusted.
- High-risk operations require human approval.
- Secrets outside source control and logs.
- File type/size validation and malware scanning.
- Restrict outbound destinations to reduce SSRF.
- TLS, encrypted backups, restricted audit access and integrity monitoring.

## Threats
Prompt injection, broken access control, credential theft, SQL injection, malicious uploads, SSRF, data leakage, runaway agents, API abuse and audit tampering.

## Test scenarios
Invalid credentials; employee access to admin endpoint; unauthorized tool call; prompt injection in email; invalid/expired token; duplicate invoice; expired approval; oversized upload; SQL injection payload; rate-limit threshold.

This is a design baseline, not a security certification. Production release requires independent review, dependency scanning, penetration testing, operational controls and verified backup recovery.
