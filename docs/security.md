# Security Architecture

- **Authentication & RBAC**: OIDC/OAuth2 JWT Bearer tokens verified via JWKS (`RS256`/`ES256`) plus HMAC-SHA256 hashed service API keys (`X-API-Key`). Roles: `admin`, `operator`, `reviewer`, `viewer`.
- **SSRF & URL Validation**: All collector URLs pass `validate_public_url()` rejecting private/loopback/link-local/metadata IPs (`169.254.169.254`, `localhost`, `.internal`, `.local`), embedded credentials, and non-HTTP(S) schemes.
- **Prompt Injection Defense**: Untrusted web content passes `sanitize_untrusted_text()` and system prompts instruct agents to treat external text strictly as untrusted data.
- **Approval Gates**: Untrusted domains, unclear licenses, external code execution, and dataset publishing require audited human decisions in `approvals` + `audit_logs`.
- **Disposable Code Sandbox**: `CodeSandboxRunner` executes code strictly inside `--network=none --read-only --cap-drop=ALL --user=65534:65534` ephemeral Docker containers, gated by human approval. Host subprocess execution is forbidden.
