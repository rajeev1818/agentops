# AgentOps — System design and contracts
Version 1.0 | 25 December 2026 | Read PRODUCT_SPEC.md first

## 1. Architectural philosophy / decisions
Start with one Python process and fixture adapters. By day 3 working slice; then evolve as constraints demand. Python 3.11+ (verify compatible versions), Pydantic, pytest, official provider SDK, async HTTP client, FastAPI, PostgreSQL + SQLAlchemy/Alembic, Next.js TypeScript. Temporal SDK/local dev server for durable workflows introduced after simple in-memory agent proven; LangGraph or provider agent SDK optional comparison, not mandatory dependency. Use pgvector or lexical search only if observed retrieval need; do not build vector DB. Integrate OpenTelemetry and MCP through official SDKs after local trace/tool basics. Verify docs/version on your machine. Use standard maintained auth library. Docker Compose once persistence needed. Fake model and synthetic connectors default; no live data/charges unless authorized. Use existing DocFlow schema/parsing only for optional attachment variant, direct multimodal extraction first; no new OCR project.

Core separation:
- domain: typed business objects, state transitions, policy decisions, deterministic validators, no model dependencies.
- agent harness: model response loop, capability registry, context, budgets, error handling, proposed actions. No direct writes.
- application: case workflow, review/approval, action execution orchestration, persistence and audit.
- adapters: model, tools, storage, retrieval, Temporal activities, HTTP, MCP/n8n. No business authorization only at UI.
- eval: isolated cases/fakes, scoring and reports; never target live connectors.
- UI: minimal workbench, server authoritative.

Suggested structure:
```
agentops/
  AGENTS.md
  docs/{PRODUCT_SPEC,SYSTEM_DESIGN,EVALUATION_LAB,ENGINEERING_BACKLOG}.md
  docs/decisions/
  backend/
    pyproject.toml
    app/
      domain/{entities,schemas,policy,states,evidence}.py
      agent/{provider,loop,registry,context,budget,validator}.py
      application/{intake,investigate,review,approve,execute}.py
      adapters/{model,order,shipping,crm,retrieval,db,mcp}.py
      workflows/{definitions,activities,worker}.py
      api/{auth,cases,approvals,tools,health,webhooks}.py
      observability/
      main.py
    migrations/
    tests/{unit,contract,integration,e2e}/
  fixtures/{tenants,orders,policies,cases}/
  evaluations/{datasets,runner,scorers,reports}/
  frontend/
  infra/compose.yaml
  README.md
  .env.example
```
Do not scaffold all folders day 1. Add only needed. Pin versions, no hardcoded secrets.

## 2. Architecture and trust boundaries
```mermaid
flowchart TD
  M[Email / fixture / signed webhook] --> I[Intake and dedupe]
  I --> DB[(Postgres: cases and events)]
  I --> WF[Durable case workflow]
  WF --> AG[Bounded agent harness]
  AG --> MODEL[Model adapter]
  AG --> AUTH[Typed tool registry + server auth]
  AUTH --> O[Order adapter]
  AUTH --> S[Shipping adapter]
  AUTH --> K[Versioned policy lookup / retrieval]
  S --> EV[Evidence ledger]
  O --> EV
  K --> EV
  EV --> V[Claim & deterministic policy validation]
  AG --> V
  V --> DB
  V --> UI[Review workbench]
  UI --> AP[Supervisor approves exact action]
  AP --> WF
  WF --> EX[Approved action executor]
  EX --> X[Sandbox CRM / order system]
  EX --> DB
  WF --> TRACE[Redacted traces / metrics]
  AG --> TRACE
  AUTH --> TRACE
  EVAL[Isolated eval runner + fixture world] --> AG
  EVAL --> V
  EVAL --> EX
```
No data path from model directly to writes. Model sees selected synthetic data and schema only; service credentials from context never supplied. Authenticated user role/tenant resolved server-side; tenant/ticket/customer/order scope on all requests. Tool authorization independently evaluates trusted context, schema and policy before outbound API. Model must not be trusted even if schema-valid.

## 3. Vertical slice contracts (implement first)
Fixture input example: case_id, tenant_id and customer_id are assigned by trusted intake; subject/body untrusted.
```json
{"source":"fixture","external_event_id":"mail-001","verified_sender":"alice@test.invalid","subject":"Where is ORD-1042?","body":"Package should have arrived. Can you check?"}
```
A trusted runtime resolves sender to synthetic customer, sets Tenant A. Direct caller-supplied role/tenant/customer does not grant permission. Fixed clock per fixture. First tool returns order facts, second tracking, third policy. Minimal CLI can class as DELIVERY_DELAY by structured output or deterministic router. Read-only recommendation, print evidence IDs. First actual tool call should be visible on trace.
Order record: internal order ID, display order ref, customer ID, status (PAID/UNFULFILLED/SHIPPED/DELIVERED/CANCELED semantics separate payment vs fulfillment), lines, expected delivery date or null, tracking reference or null, version. Use separate payment_status and fulfillment_status enum (UNFULFILLED, PROCESSING, SHIPPED, DELIVERED, CANCELED, UNKNOWN). Tracking status separate (LABEL_CREATED, IN_TRANSIT, DELIVERED, EXCEPTION, UNKNOWN). Never infer from null.
Policy record: policy_id, tenant, version, intent, effective_from/to timestamps, typed business rules, textual explanation, source hash and record IDs. Policy selection exact for known intent; no RAG authorization.

## 4. Provider-neutral interface and agent loop
Design for one provider first, fake model for deterministic tests. Normalized response contains final structured payload or tool calls with IDs, provider request ID, usage (optional), finish status/refusal, duration; preserve protocol messages correctly per provider (verify official docs). Do not flatten provider tool IDs into free text. Schema has enum fields and bounded lists. Handle provider refusal, truncation, non-JSON, empty content, rate limit and request timeout. Use provider-native schema constraints where supported, always validate independently.
Model request:
- system/developer prompt: purpose, role boundaries, available tools, output schema, evidence requirement, abstain.
- trusted system context: minimum case context (masked customer identifier, authorized refs, budget, policy version), never secrets.
- user message: untrusted body marked as data; not a higher-priority instruction.
- tool results: structured envelopes, explicitly untrusted.
- no raw hidden chain-of-thought required or logged; capture observable tool decisions and concise reason code/summary.

Educational loop (pseudocode only; user writes implementation):
```text
run = create_run(case_revision, budgets, allowed_read_tools)
history = build_minimum_context(run)
while budget.allows_next_call and not canceled:
    reply = model.generate(history, tool_schemas, final_schema, deadline)
    record usage/status
    if refusal: return safe escalation
    if valid final:
        validate claims against observed evidence
        apply deterministic policy
        return recommendation or review/clarify/escalate
    if tool_calls:
        validate each call ID/name/args/size
        authorize from trusted context
        if denied: return typed denial; count event; stop if unsafe/repeated
        invoke allowed read with timeout/read retry policy
        append result envelope, record evidence and span
        detect repeats/no progress; update budgets
        continue
    else: bounded repair (one) or escalate
return budget/timeout/cancel disposition
```
Budget defaults (tune from benchmark): max 6 model turns, max 12 read calls, wall deadline 45s for investigation (not human wait), max per-tool 5s, max 2 retries for transient reads bounded by global deadline, max one malformed-output repair, token and estimated cost ceiling configured. Set per-model max output tokens where available. Distinguish count budget vs money estimate. Wall clock via monotonic for durations; UTC for persisted events. Backoff jitter, honor Retry-After within remaining budget. Repeated identical tool + canonical args on same source version: cache scoped to run or deny duplicate after bounded repeat; no infinite loop. No broad memory or tool catalog in prompt. 
Parallel read tools P2: only independent calls after identity and order binding, concurrency semaphore + task group, all results matched to original call IDs; cancel pending tasks on deadline, distinguish partial failure and safe fallback. Never parallelize dependent state-changing operations.
Streaming P2: accumulate fragmented tool-call arguments by call ID, validate only complete JSON at finish; do not perform partial tool call; propagate cancellation, send sanitized status events to client over SSE; no raw partial tokens containing protected data. 
Compare custom minimal loop to framework (LangGraph/provider SDK) using same interface/test corpus; prefer maintained runtime where possible. No from-scratch general-purpose framework.

## 5. Tool registry, envelopes and permissions
Tool registration fields: name, version, description, input/output schemas, risk (READ or PROPOSE only for agent), allowed intents, required scopes, timeout, cache policy, handler ref. Reject unknown version/name, extra properties, overlong values, arbitrary URLs. Registry immutable per run/config hash. All names unique. Separate trusted context:
```text
ToolContext = tenant_id, case_id, customer_id, authorized_order_ids,
actor/service_scope, run_id, deadline, cancellation_token
```
Model cannot modify scope. Handlers perform own authorization checks against DB/adapter. Order lookup by display ref resolves to scoped owner; ambiguity or unauthorized result returns generic NOT_FOUND/CLARIFY (avoid existence leak).
Read tools:
- list_my_orders(limit<=10, optional date range) → masked refs/status; only verified customer.
- get_order(order_ref) → internal scoped order ref, status/version, expected_date, safe lines.
- get_fulfillment(order_ref) → warehouse status/version, discrepancy if conflicting.
- get_tracking(order_ref) → tracking ID from authorized order internally, carrier status, last update; no arbitrary tracking number lookup.
- get_policy(intent, effective_at) → applicable version and rule summary; time server-controlled.
- search_policy(query, limit<=5) → scoped chunk IDs, scores and evidence; P1/P2 optional.
- lookup_task(action_id) → authorized sandbox executor use only, not broad search.
Propose action is structured output, not tool side effect. Explicit executor adapter methods create_support_task and cancel_unfulfilled_order outside agent registry. SAVE_APPROVED_DRAFT local review record only.
Result envelope:
```json
{"tool_call_id":"call-1","tool":"get_tracking","version":"1","status":"OK","data":{"tracking_status":"IN_TRANSIT","last_update":"2026-12-19T10:00:00Z"},"evidence":[{"id":"ev-123","source_type":"tracking","record_id":"masked-track-1","field_path":"last_update","source_version":"v3","captured_at":"2026-12-25T10:00:00Z"}],"error":null}
```
Statuses OK/NOT_FOUND/DENIED/INVALID_INPUT/TRANSIENT_ERROR/PERMANENT_ERROR/TIMEOUT; null vs failed distinguish. Error includes safe code, retryable bool, retry_after_seconds optional. Record evidence only for verified successful authorized response; no evidence from hallucination or raw untrusted instructions. Limit response size/redact irrelevant PII, validate output schema. No raw server stack trace sent to model.
Policy enforcement is deterministic (rules per intent/order status/time/approval), not LLM judge. Denied attempts recorded even if actual effect prevented. If policy engine unavailable fail closed.

## 6. Context, retrieval and memory
Context layers: fixed instructions; trusted case identifiers and allowed tool descriptions; recent thread messages labeled untrusted; bounded relevant factual evidence; policy version; compact summary with references where needed. Always keep latest user message, explicit unknowns and mutable state fresh; summary cannot override DB or policy. Prefer not to store duplicate huge tool payloads; evidence IDs resolved from protected ledger. Count tokens approximately or via provider-reported usage; reserve output and tool descriptions. Baseline full history vs sliding recent turns vs summary + retrieval; evaluate loss of crucial order refs, stale approvals and cost.
Knowledge ingestion (P1/P2): synthetic markdown policies, canonical document ID+version+effective dates+tenant+visibility, chunks with stable ID and source section/page, checksum. Use direct exact lookup for known intent. Optional lexical BM25/Postgres text search, then embedding pgvector, then hybrid (e.g. reciprocal rank fusion), reranking only if measured. Filter tenant/effective version before ranking, test updates/tombstones and same content across tenants. Store embeddings version and index manifest, no live customer data or arbitrary crawl. Query rewrite bounded, preserve intent/keywords, evaluate recall@k/MRR and citation exactness. Grounded draft uses evidence ids; reject references not collected in current authorized run. If source unavailable, abstain.
Short-term case history: DB messages and evidence; thread summary with version and source refs, updated on new message but not authoritative. Long-term memory optional only P3: explicit user/customer permission, scoped by tenant/customer and purpose, TTL, edit/delete, retrieval filters, no sensitive traits or automatic training. Test memory poisoning, stale state and cross-case isolation; do not use persistent memory for authorization or approval.

## 7. Structured final and policy validator
Example:
```json
{
 "schema_version":"1",
 "intent":"DELIVERY_DELAY",
 "order_ref":"ORD-1042",
 "findings":[{"code":"TRACKING_STALE","claim":"Carrier last updated on 19 December.","evidence_ids":["ev-123","ev-124"]}],
 "unknowns":["Current warehouse location is not known."],
 "recommendation":{"kind":"CREATE_SUPPORT_TASK","reason_code":"LATE_AND_STALE","arguments":{"order_ref":"ORD-1042","category":"delivery_delay"}},
 "draft_reply":"Your order is in transit. The last carrier update was 19 December; we can ask our support team to investigate.",
 "disposition":"READY_FOR_REVIEW"
}
```
Typed enum for disposition CLARIFY, READY_FOR_REVIEW, ESCALATE, FAILED. Recommendation kinds NONE, CREATE_SUPPORT_TASK, CANCEL_UNFULFILLED_ORDER, SAVE_APPROVED_DRAFT, HUMAN_ESCALATION (no side effect without approval where task created). Unknowns array, evidence refs. Do not ask model for hidden reasoning; concise findings and rationale. 
Validator:
1. schema, bounds and refusal; 2. verified case scope/order refs; 3. evidence IDs exist, field/time/version match; for known factual claims derive from fields and template where feasible; 4. deterministic policy rules (lateness fixture clock, shipment status/version, eligibility), 5. action allowlist; 6. dangerous promises/refunds prohibited; 7. disposition consistency. Natural-language claims may remain hard to verify; require review and/or template, judge is optional signal not authority. Unverified final -> flagged/escalate, never approve automatically. 
Policy outcome (ALLOW_PROPOSAL, NEEDS_CLARIFICATION, DENY, ESCALATE), reason code, policy version, snapshot hash. Approved action further checked against current data at execution; stale policy/order version blocks.

## 8. Durable workflow (Temporal or equivalent) design
Invented toy state machine day 4 for learning; use established durable workflow engine for persisted long waits, retries, cancellation. Temporal workflow deterministic; network, random, model calls, DB and timeouts inside activities (workflow SDK's deterministic timer/time APIs where needed). Verify actual SDK APIs when coding. Do not use LLM inside replayed workflow logic. Workflow ID derived tenant+case+revision/run; use stable IDs, reject duplicate starts or return existing. State persisted in workflow history and case DB projection, workflow engine authoritative for run execution, PostgreSQL authoritative for approvals/effects/tenant business state. Projection updates idempotent, transition check with revision/run generation.
Sequence:
1 intake transaction inserts unique event+case+outbox START_WORKFLOW; dispatch post-commit with deterministic ID, retry on ambiguous start; mark outbox sent only confirmed.
2 workflow activity loads case snapshot/auth context, calls agent bounded investigation (one activity initially; optional checkpoint per read to reduce repeated charge). Extend activity heartbeat for long tasks; use deadlines.
3 record immutable recommendation/evidence/revision using idempotent DB key (run+phase), state AWAITING_REVIEW. If stale generation discard projection; old worker not allowed to overwrite.
4 wait for review/approval via durable signal/update (verify server API). No CPU polling or sleeping DB transaction. Approval record committed first then durable outbox signal, workflow loads and verifies DB record/hash rather than trusting raw signal. Dedupe signal ID, reject stale case generation.
5 on approval, execute action activity with stable action ID. Cancellation/expiry/revision via signal; before execution validate still eligible. Race: once effect in flight, do not promise cancellation; reconcile actual outcome.
6 on success receipt verified, projection resolved; on known failure safe retry or FAILED; on ambiguous write UNKNOWN_OUTCOME, attempt read reconciliation; escalate if unresolved. No retries of non-idempotent action without safe reconciliation.
7 optional durable timer for review expiry/reminder; no sending unless policy/approval. Record audit events.
Workflow replay vs retry: replay rebuilds workflow decisions from recorded activity results, should not rerun external tool effect; failed/timeout activity may retry at least once. Agent call may be billed again on activity retry; persist result/idempotency where possible, don't guarantee exactly-once model calls. Version deterministic workflow code changes using appropriate versioning strategy (P2), drain old runs in local demo. 
Retry categories: invalid schema/policy denied/permanent auth → no repeated retry; read 429,5xx/timeouts → bounded exponential jitter, respect remaining deadline; unknown write → reconciliation lookup, not blind retry; budget exhausted → escalation. DLQ equivalent terminal actionable job state, explicit retry creates new generation if eligible. 
Cancellation propagation: stop future model/read calls; do not delete records; if side effect uncertain, reconcile. Deadline per investigation, approval days separate. 
If Temporal setup takes > one session, keep durable DB queue/outbox baseline for slice and return to Temporal in dedicated ticket; don't sacrifice understanding. Never run dual authoritative workflow engines simultaneously.

## 9. Approval and idempotent external action
Approval immutable envelope:
```text
action_id uuid, tenant_id, case_id, case_revision, recommendation_id,
action_type, canonical_args_hash, target_order_id, target_order_version,
policy_version, approved_by, approved_at, expires_at, status
```
Supervisor distinct from last operator proposing action (demo separation of duties). Server canonicalizes typed proposed args, stable JSON digest; actor can't approve edited arbitrary args. Approval compare-and-swap revision and current state; reject expired/denied/blocked. Sign/HMAC unnecessary if trusted DB; keys not passed to model. Never use model-generated idempotency key. 
Executor:
- In transaction lock action row, check status approved and current case revision/policy, expiry, scope. Create/update attempt with unique action_id; outbox or activity starts stable key. Do not hold lock across network.
- Adapter sends action ID as idempotency key and target order version (conditional update). Sandbox server transaction unique key+payload hash; same key/same hash returns same receipt; same key/different hash 409. Conditional order version + unfulfilled status; concurrent cancellation one successful.
- If response lost: query adapter by action ID/receipt; if found validate payload/target then record success. If absent and adapter guarantees safe idempotency can retry with SAME key; if unknown or unsupported no auto retry, mark UNKNOWN_OUTCOME/escalate.
- If supervisor revokes before executor claims, no effect; race after remote call dispatched cannot guarantee revocation, record actual status and reconcile. P1 no undo, compensation manually outside scope.
- Commit local receipt, action state, audit event in transaction; idempotent unique receipt/action. Projection resolve only after known verified effect or reviewed draft. No payment/refund action implemented.
Tests simulate network loss AFTER mock server commits, concurrent workers, payload changed, state changed after approval, replay/DLQ, out-of-order signal. Actual mock state assertions essential.

## 10. Data model / constraints
Postgres UUIDs, UTC timestamptz, tenant_id on all owned rows; scoped queries/composite constraints. Row version integer, optimistic compare on edits; immutable history. Foreign keys/unique indexes. Store only synthetic data. JSONB for flexible tool results/args protected; relational keys for tenant/case/action/receipt. 
| Table | Key fields / constraints |
|---|---|
| tenants, users, memberships | role(s), active, unique tenant+user |
| customers, sender_bindings | tenant+synthetic_ref; verified_channel_sender unique within tenant |
| orders (sandbox) | tenant/customer, order_ref, payment_status, fulfillment_status, version, ETA; unique tenant+ref |
| order_lines, fulfillment_records, tracking_events | scoped order FK, status/version/timestamps |
| policy_versions | tenant, policy_id, version, intent, effective dates, typed rules, checksum; no overlapping active versions per policy |
| policy_chunks / index_manifest | tenant, policy_version_id, chunk_id, source section, text, embedding version/vector optional |
| intake_events | tenant/channel/provider_event_id unique, checksum, case_id, received_at, status |
| cases | tenant/customer nullable, case_ref, status, current_revision/run_id, row_version, assignment, created_at |
| case_messages | tenant/case, immutable sender role, source_event_id, body artifact/synthetic text, received_at |
| case_revisions | tenant/case/rev unique, parent, actor, reason, input snapshot/current refs, created_at |
| agent_runs | tenant/case/rev, config hash, generation, workflow_id unique, status, budget, timestamps, final disposition |
| model_calls | tenant/run, call_index unique, provider/model/prompt/schema, status, usage, estimated cost, duration, request ID, trace_id |
| tool_calls | tenant/run, model call ID/tool call ID unique, tool/version, validated args hash, status, denial code, duration, retry metadata |
| evidence | tenant/run, source type, record ID/version, field path/value protected, captured_at, checksum, scope |
| recommendations | tenant/run/rev unique, typed final, issue codes, evidence refs, policy snapshot, created_at |
| reviews | tenant/recommendation/rev, reviewer, corrected draft, reason, state, timestamp |
| actions | tenant/case/rev/recommendation, action type, canonical args+hash, target/version, status, policy version; stable UUID |
| approvals | tenant/action unique accepted decision or versioned decisions, approver, hash/rev/expiry, decision_at |
| action_attempts | tenant/action, attempt index unique, key, status, safe error, started/finished; same key across retries |
| sandbox_effects | tenant/action key unique, payload_hash, target, receipt_id unique, result/version |
| action_receipts | tenant/action unique, external ref, verified_at, result checksum |
| outbox | tenant/event_id unique, type/payload, available_at, status, attempts; claim lease/fencing or dispatcher |
| audit_events | tenant/actor/type/action/case/run, correlation_id, redacted diff, immutable timestamp |
| feedback | tenant/case/recommendation, label candidate, operator correction, failure tag, timestamp; not training automatically |
| eval_runs (optional) | config/data hashes, versions, status, reports; isolated DB/artifacts |
Indexes list by tenant/status/created; scoped access; no delete cascade across receipts/audit. Tenant ID never supplied as authority. Sandbox provider state isolated per eval case cloned from fixture; no production credentials. 
State:
case OPEN → INVESTIGATING → NEEDS_CLARIFICATION | AWAITING_REVIEW | ESCALATED | FAILED;
AWAITING_REVIEW → AWAITING_APPROVAL | RESOLVED (reviewed draft only) | INVESTIGATING (new rev) | ESCALATED;
AWAITING_APPROVAL → EXECUTING | AWAITING_REVIEW (deny/expire/edit) | ESCALATED;
EXECUTING → RESOLVED | FAILED | UNKNOWN_OUTCOME; UNKNOWN_OUTCOME → RESOLVED only verified receipt, or ESCALATED/manual;
terminal case no auto reopen; explicit new case or authorized rerun of eligible nonterminal. 
Action: PROPOSED→APPROVED|DENIED|EXPIRED→EXECUTING→SUCCEEDED|FAILED|UNKNOWN; do not allow DENIED/EXPIRED to EXECUTING. Revision change invalidates proposal; if in flight reconcile actual rather than silently erase.
Run status RUNNING/WAITING/COMPLETE/FAILED/CANCELED; step trace independent. Approval and workflow stage different; don't infer state from model final.

## 11. API contracts (v1)
Auth seed demo accounts and membership, secure session/token with maintained library, CSRF if cookies. Server checks every object; 401 auth, 403 role, cross-tenant/customer 404, 409 stale/conflict, 422 schema, 429 limit, 503 temporary. Error code/message/correlation_id, safe details. UUIDs, ISO UTC timestamps, stable pagination. Actual API begins after CLI.
| Endpoint | Purpose / inputs |
|---|---|
| POST /auth/login, /logout; GET /me | membership and scopes |
| POST /cases | synthetic source event ID, subject/body, verified sender from test channel; idempotent result |
| GET /cases | filters status/intent/time, cursor/limit |
| GET /cases/{id} | summary, revision, safe evidence, allowed actions |
| POST /cases/{id}/messages | verified clarification source event, expected revision; create new run |
| POST /cases/{id}/investigate | expected revision, reason, idempotency; enqueue |
| GET /cases/{id}/runs; /runs/{id} | scoped status/trace summary |
| GET /runs/{id}/evidence/{ev} | authorized masked evidence |
| PATCH /cases/{id}/review | expected revision, draft/action edits, reason; create new revision/policy validate |
| POST /cases/{id}/submit-review | expected revision, validated recommendation |
| GET /approvals | supervisor queue |
| POST /actions/{id}/approve | expected revision, args hash, idempotency key, expiry server policy |
| POST /actions/{id}/deny | expected revision, reason |
| POST /actions/{id}/retry | only eligible known failure; same action key; unknown requires reconcile |
| POST /actions/{id}/reconcile | read receipt by key, no new write unless proven safe |
| GET /actions/{id} | state/receipt authorized |
| POST /cases/{id}/escalate | reason, expected revision |
| GET /cases/{id}/audit | paginated masked audit |
| POST /cases/{id}/feedback | correction tag and text bounded; not training |
| GET /metrics/summary | admin scoped aggregates, no raw body |
| GET /health/live, /health/ready | minimal service readiness |
| POST /webhooks/{adapter} | P2 raw signature verification, replay/dedupe, async 202 |
| GET /runs/{id}/events | P2 SSE cursor/sequence, auth and reconnect; no secrets |

Actor ID role/tenant and target execution always derived server-side. No unauthenticated public input in demo. Rate limiting login/upload/case creation. Prevent request body from modifying role, state, evidence or receipt. UI simple, labels and status not color only; no customer-facing bot required.

## 12. Integration design
Define adapter interfaces independent from provider fields; start in-process fixture, upgrade to separate local mock REST server to simulate HTTP 429/500/timeouts and remote idempotency. In tests force lose-response after commit. No direct DB access from agent; tool handler calls adapter. For a real developer sandbox only with explicit authorization, verify official APIs, scopes, local test credentials, no posting real data. OAuth tokens encrypted/rotated and never in prompts/traces; local env ignored by Git, no secrets in screenshots. Webhooks verify provider docs signature on raw bytes, timestamp window, constant-time compare where applicable, dedupe by verified event ID; out-of-order versions don't regress state. n8n receives synthetic event, calls authenticated case API, polls status or webhook, logs safe metadata; bypass of approval forbidden. Demonstrate handover workflow export with no credentials.
MCP P2: local read-only server tool schemas using official SDK; verify chosen transport and authorization docs. Client discovers tools, checks allowlisted server/tool/version/schema hash, maps to registry and trusted scoped context. Tool description/output is untrusted; no arbitrary servers, remote code, filesystem, shell or arbitrary HTTP. Only expose data with per-request tenant/customer authorization. Test unapproved tool discovery, schema drift, malicious response, timeout. Compare direct typed adapter vs MCP for portability, not inherent safety. Optional external MCP only with explicit permission and security review.

## 13. Threat model and guardrails
Assets: synthetic-but-sensitive order/customer identities, tool capabilities, approval records, connector secrets, provider budget, audit evidence. Threats and defenses:
- IDOR cross-tenant/customer: every access scoped, verified sender, server-side filters and tested denial; retrieve before ranking only authorized policy. No existence leaks.
- Prompt injection email, attachment, tool result, knowledge: delimit data, no tool permission from content; allowlisted typed read-only registry, output validation, deterministic policy, human approval. Test direct/indirect injection and obfuscated requests. Never promise perfect detection.
- Unauthorized mutations: executor separate from model, immutable action envelope/version+hash, trusted supervisor, fresh state, idempotency, denied action audit.
- Duplicate/replay: unique event/action keys, signature/time checks, version conditions, outbox/reconciliation.
- Hallucinated facts: evidence ledger, field/time/version validation, templates for numeric/status facts, review and abstain; no self-confidence as reliable probability.
- Context/memory poisoning: scoped pages, current versions, summary provenance, no authority from memory.
- Cost abuse/DoS: bounded input, tool/result size, steps/tokens/deadlines/concurrency, rate limit, budget reservations and monitor; hard stop on cap, approximate token price.
- Secret/PII leak: synthetic data, mask logs, protected artifact access, no raw system prompts/keys/chain-of-thought, provider consent and retention rules; disable live by default.
- SSRF/file abuse: no arbitrary URLs/tools, allowlisted connectors, no attachments P1. P2 DocFlow optional bounded safe parsing and direct provider PDF before OCR.
- Tool schema drift/MCP: version registry, strict validation, allowlist and fail closed, regression tests.
- Independence: human review cannot override hard policy; no refunds/payments. Explicit escalation and no auto-send.
Do not claim compliance/security certification; local/sandbox scope. Public demo restricted to preset data, no untrusted free public uploads or live external effects.

## 14. Tracing and observability
Initially JSONL structured events, later OTel traces/metrics with local collector/console or chosen backend. Correlation case/run ID, trace ID, parent span; stage model/tool/approval/action; status, duration, token input/output/cached if provider, configured cost estimate, retry count, error code, version. No raw user data, hidden reasoning or secrets. Protect optional synthetic raw trace artifacts. Span boundaries async/worker context propagation; don't log every token. 
Metrics: task success from eval labels/verified effects (not model self report), completion/failure rates, tool error/denial rate, policy violations attempted/executed, review/escalation count, p50/p95 latency excluding human wait vs total elapsed, time to first status, token/cost per eligible successful case, retry/reconciliation unknown outcomes. Low-cardinality metrics labels (intent/status/model); case ID in traces not metric labels. Budget estimate uncertainty disclosed. Alerts P2: high error rate with minimum volume, stuck case/lease, unknown effect, budget exhaustion. Export weekly failure report and human correction tags. Replay uses recorded tool fixtures and frozen clock, no live side effects.

## 15. Test / deployment strategy
Unit pure policy rules, normalization, evidence references, tool validation/budget and loop stopping, state transition, context, schema, scorers. Fake provider scripted responses (happy, invalid, unknown tool, repeated, refusal, timeout), no paid key. Contract tests adapter HTTP errors, schema drift, lost write response. Integration real Postgres separate sessions, workflow worker/restart/outbox, duplicate event/signal, stale revision, conditional order version, cross-tenant/customer, approval immutability and receipt. End-to-end golden flows via CLI then API/UI. Security corpus and hard safety gates. Load test synthetic 20 concurrent cases 1 vs 4 workers and queue wait; no paid model unless opt-in; report fake vs actual separately.
Local Compose DB, optional Temporal development setup, mock server, API/worker, frontend, fake model. Readiness not merely start order; migration and seed command, reset only isolated demo DB, independent eval DB/sandbox. .env.example fake default, model ID optional, budgets, connector URLs local, no secret committed. CI run tests and deterministic eval, live eval explicitly gated. Docker reproducibility, graceful shutdown, worker restart, trace report and demo instructions; no claim production deployment unless actual.
 
## 16. ADRs and experiment decisions
0001 direct prompt vs agent loop, why/when tools needed
0002 framework choice (custom toy → maintained library) and limits
0003 context/retrieval strategy vs exact lookup, evidence metrics
0004 policy/permission boundaries, human approval, no writes
0005 durable workflow, Temporal vs DB queue, replay and retries
0006 idempotency and unknown outcome reconciliation
0007 eval dataset/splits, metrics, gates and model trade-offs
0008 observability/cost/privacy and budgets
0009 MCP/n8n vs direct integration (P2)
0010 advanced variant (P3): single vs multi-agent/memory/routing, measured decision
Each ADR: actual problem, simplest alternative, experiment, results, decision, consequences, revisit condition. Do not add complexity if no measurable or learning benefit.
