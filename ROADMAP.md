# TechMart AI Support engineering roadmap

[Setup and current behavior](README.md) · [Live application](https://multi-ai-agent-customer-support.vercel.app/) · [API health](https://multi-ai-agent-customer-support.vercel.app/api/health)

The Next.js login screen queries the FastAPI service through a same-origin proxy. The API checks the user and session tables. Retrieval defaults to disabled. Chat reports generation and evidence failures explicitly. Treat database health, retrieval readiness and model access as separate checks.

The tasks below are proposed work. Complete each phase’s checks before expanding the release.

## Phase 1 · Immediate hardening and technical debt

Distinguish generated replies, missing evidence and provider outages.

- [x] Replace silent production templates in `backend/agents/llm_client.py` with a typed unavailable result. Show retry and human escalation in `frontend/pages/chat.js`. Bound retries to transient errors and mask provider exception bodies.
- [x] In `backend/rag/retriever.py`, tie each index to document hashes, embedding model and chunking settings. Check the manifest before serving citations. Reject a missing or stale index when retrieval is required.
- [x] In `backend/api/routes.py`, reconcile the single-session and archive-all flags. Test authorization for archived sessions and move per-user limits from process memory to shared storage before adding replicas.

**Acceptance check** — With no key and no index, a test account sees an explicit unavailable state. With a valid index, cited chunks resolve to their source. Archive-all and single archive produce equivalent session state.

**Phase 1 verification** — Run `python -m unittest test_hardening test_setup test_readiness` and `npm test`. Set `TECHMART_TEST_DATABASE_URL` only to an isolated disposable database. The suite tests unavailable replies, bounded retries, archived session access, shared limits and FAISS provenance with a deterministic test embedder.

## Phase 2 · Production infrastructure and CI/CD

Make the Vercel proxy and Render API reproducible in CI.

- [x] Add multi-stage Dockerfiles for the Next.js frontend and Python API, plus Docker Compose for PostgreSQL and a rebuildable index. Run the API as a non-root user. Separate index generation from web startup.
- [x] Create GitHub Actions jobs for Ruff, `python -m unittest test_readiness`, JavaScript lint, `npm ci`, `npm test` and `npm run build`. Also build from `frontend/` to exercise both Vercel root layouts.
- [ ] Test `frontend/next.config.js` against an isolated preview API. Check user registration, login, chat history, ticket creation and logout with outbound notifications disabled. Promote the Render service and Vercel client only after the proxy passes. Keep the prior API, index and client releases together for rollback.

**Acceptance check** — A clean startup with empty storage initializes the schema. Both client builds pass the same session test. A broken database fails readiness with 503 and the previous release can load existing sessions.

**Phase 2 implementation** — Actions exercise both build layouts against isolated PostgreSQL and check registration, login, history, tickets and clearing the session token. The lightweight production API does not load or rebuild an index.

## Phase 3 · Observability and benchmarking

Evaluate routing, citation accuracy and provider cost together.

- [ ] Emit structured JSON logs with a request ID, agent, index version, retrieval count, result type, retry count and component durations. Track input and output tokens from provider usage, prompt-to-response p95 and cold-start time. Exclude chats, customer names and access tokens.
- [ ] Review expected intents in `datasets/techmart_test_queries.json`. Add policy questions with expected sources and unanswerable examples. Run routing macro-F1, recall at four retrieved chunks, citation support and escalation accuracy on a fixed split.
- [ ] Publish per-agent regressions and token changes with each candidate release. Keep provider-backed runs separately authorized and report unavailable usage fields as unknown.

**Acceptance check** — Deliberately removing a refund-policy document reduces retrieval recall or triggers an unavailable result. Template replies never count as model successes.

## Phase 4 · Advanced features

Use reviewed feedback to improve escalation and knowledge coverage.

- [ ] Group low ratings by intent, missing source and escalation reason. Let authorized reviewers approve a redacted example or propose a knowledge-base correction. Record the index version each correction addresses.
- [ ] Add a ticket timeline showing ownership, notification attempts and resolution. Deduplicate retries using a ticket event ID and allow a human to take over uncertain cases.

**Acceptance check** — An approved correction changes the intended answer on the next evaluation run. A rejected correction cannot reach the index. Retrying an escalation creates one ticket.
