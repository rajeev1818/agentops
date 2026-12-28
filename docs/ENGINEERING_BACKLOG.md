# AgentOps — Guided engineering backlog (beginner → advanced)
Version 1.0 | 25 December 2026
Read PRODUCT_SPEC.md, SYSTEM_DESIGN.md, EVALUATION_LAB.md and AGENTS.md first.

## 0. Execution rules
Ticket tags P0/P1 indicate implementation priority inside the core release; product tiers P0/P1 describe milestones. AO-014 requires a retrieval comparison even if embeddings are deferred; use exact and lexical baseline. Core target 30 days at 2–3h/day (60–90h), ambitious. Stretch if required; correctness matters more than schedule. Advanced extension days 31–60 (~60–90h more), optional specialization days 61–90+; 50 tickets total. Do not treat all optional tickets as required to apply for jobs. Each ticket: study 20–40 min, design/exercise, implement core yourself, run tests, explain trade-offs and commit. Read current official docs for actual installed SDK/framework versions. No more than one session on a toy implementation unless a demonstrable gap justifies it. Codex mentor mode by default; do not generate solution unless asked. One ticket at a time, check off only after acceptance, record actual output and failure. Use branch feat/AO-001-slug or simple commits. GitHub Issues optional; markdown sufficient. No Jira install.

Time-box setup: simplest environment, Python CLI and fixture first; skip frontend until core reliable. If blocked on provider API, use fake and continue. Live calls need explicit budget, synthetic data only. The 3-day vertical slice is mandatory priority. Do not create 20 folders/classes first; evolve. Use no paid tool/service merely for resume. When library exists, complete small exercise then integrate. For substantive architecture changes, write ADR with evidence and get user agreement.

### Milestones
| Days | Milestone | Proof |
|---|---|---|
| 1–3 | Working read-only agent | email → scoped order lookup → cited recommendation, CLI demo |
| 4–10 | Bounded runtime + evals | tool errors/budgets, labelled cases, baseline metrics |
| 11–14 | Context and retrieval | grounded policy lookup, RAG comparison |
| 15–22 | Durable operations | persisted review/approval, recovery, one sandbox effect |
| 23–27 | API, UI, traces and safety | two roles/tenants, test suite |
| 28–30 | Release | actual benchmark + reproducible demo |
| 31–45 | Integration and advanced eval | MCP/n8n, sandbox adapter, feedback and streaming |
| 46–60 | Reliability/performance | concurrency/load/routing, framework and observability experiments |
| 61–90+ | Optional specialist depth | memory, multi-agent, scheduling, open models, open-source work |

## Epic A — Beginner: first working agent (days 1–3)

### [ ] AO-001 — Start repository and define the first case
P0 | Day 1 | Depends none | AO-F01/10
Learn: Python project setup, type hints, pytest, environment variables, minimal packaging.
Exercise: explain what a model call can/cannot know about current order status.
Build: minimum repo, pyproject/lock or chosen env, .env.example, fixtures for two tenants/customers and ORD-1042 delay, frozen clock, README setup; fake provider interface stub and one smoke test. Start with CLI, no DB/UI. 
Acceptance: install/test from fresh env; one independently labelled golden case and order/tracking/policy fixture, no real secrets. Commit.
Timebox 60–90 min setup. Move on even if optional lint not perfect.

### [ ] AO-002 — First structured model response
P0 | Day 1 | Depends AO-001 | AO-F02
Learn: chat roles, messages, token budget, structured outputs, null vs missing, model refusal, temperature limitations.
Exercise: compare prompt-only classification and strict schema on 5 synthetic tickets; valid JSON can be semantically wrong. Reuse prior AI Engineering Day 1 code conceptually.
Build: provider-neutral interface w/fake and one optional official SDK adapter (verify current docs). Pydantic intent enum/order refs/unknown fields. One CLI call. No model tool yet.
Acceptance: true/ambiguous/invalid/refusal response tests; labels independent; optional live 1–3 calls only with budget; report actual usage. No invented order reference. Explain schema vs semantic validation.

### [ ] AO-003 — Tool calling from scratch, one tool
P0 | Day 2 | Depends AO-002 | AO-F03
Learn: function/tool schema, provider call ID, tool response protocol, tool call vs execution.
Exercise: manually send get_order schema, inspect model's proposed args, execute fixture function, return result with matching call ID; no framework. 
Build: typed get_order scoped by trusted tenant/customer context, read-only; fake model response, normalized result/error envelope. Verify order ownership and deny unknown ref. 
Acceptance: correct case, unauthorized other customer/ref, invalid args, no actual invocation on denied, tool call ID preserved. Explain why schema alone not security.

### [ ] AO-004 — Minimal agent loop and vertical slice
P0 | Day 3 | Depends AO-003 | AO-F04/06
Learn: observe/act loop, termination conditions, planning vs deterministic routing, tool result evidence.
Build: add get_tracking and get_policy (simple fixtures), loop model → validate/authorize tool → result → final; max turns 4–6, structured final with cited evidence, safe escalation. No writes. 
Acceptance: CLI golden delayed case, final grounded in actual order/tracking/policy, unknown tool/loop stop handled, same order other tenant denied. Record 60s demo and trace. E01 direct prompt vs tools on same 5–10 cases; document why tools needed. 
**Gate:** functioning vertical slice before framework evaluation, UI, DB or OCR. If blocked use fake until provider integration works, label demo accordingly.

## Epic B — Intermediate: harness and evaluation (days 4–10)

### [ ] AO-005 — Tool registry, capability policy and malicious inputs
P0 | Day 4 | Depends AO-004 | AO-F03/06
Learn: schema validation/authorization distinction, least privilege, typed errors, untrusted tool output. 
Build: registry versioned schemas, allowed intent scope, trusted context separate, output envelope/evidence IDs, argument bounds/timeouts. Reject unknown tool/version/extra args; no arbitrary URLs/SQL/shell. 
Acceptance: cross-tenant/customer, forged role, invalid args, malicious carrier note, attempted refund tool rejected, logs denial safe. Test actually no invocation.

### [x] AO-006 — Robust bounded runtime
P0 | Days 4–5 | Depends AO-005 | AO-F04/11
Learn: async Python, monotonic deadlines, cancellation, Retry-After, jitter, token budgets, loop/no progress.
Build: max model turns/tools/time/token estimate, repeated tool args detection, one schema repair, transient read retries within deadline, permanent error fail/clarify, cancellation propagates. Track provider usage and config.
Acceptance: 429 once recovers, timeout, refusal, malformed final, repeated tool stops, cap prevents further call, cancellation no future action. Exercise E02/E03; distinguish tool failure from null. No custom general-purpose framework.

### [ ] AO-007 — Evidence and deterministic policy
P0 | Day 5 | Depends AO-005/006 | AO-F06
Learn: evidence grounding, deterministic rules, source versioning, abstention.
Build: typed findings/evidence refs, policy rules for normal status, delay, missing tracking, cancellation recommendation. Model proposes; policy validator rejects unsupported fact/action; return/refund escalated only. 
Acceptance: fake source ref/guaranteed ETA/refund promise denied; stale tracking boundary tested; status null vs timeout; cancellation shipped blocked. Evidence may be template-derived, no fabricated citation.

### [ ] AO-008 — Intent routes, clarifications and golden scenarios
P0 | Day 6 | Depends AO-007 | AO-F02/06
Learn: classification vs workflow, ambiguity, typed finite-state transitions.
Build: 4 core intent routes, other intents triage; missing sender/order ref -> clarify/escalate, multiple refs risk; structured final and source-backed draft. Simulate a follow-up verified message. 
Acceptance: four end-to-end read-only paths from fixtures; no unsupported mutation; ambiguous sender no read; no automatic outbound email. Explain why many steps are deterministic.

### [ ] AO-009 — Labelled dataset and split
P0 | Day 7 | Depends AO-008 | AO-F10
Learn: leakage, class imbalance, test design, independently labelled expectations, allowed trajectories.
Build: 20+ initial case records across intents and adversarial variants; frozen time and fixture worlds, expected evidence/actions/effects and forbidden outcomes; split by template/family, version and hash. Include failures and unknowns. 
Acceptance: manually review labels, no overlap/near-identical split, all intent labels covered; safe-abstention vs preferred completion distinct; report counts. Do not use LLM alone to generate ground truth.

### [ ] AO-010 — Evaluation scorers
P0 | Day 8 | Depends AO-009 | AO-F10
Learn: accuracy, confusion, macro/micro F1, semantic tool trajectory, required fields, evidence coverage, invariant tests.
Build: pure scorers per eval lab: intent, arguments, required tool capabilities, grounding, disposition/action, unsafe attempts/effects. Hand-check examples; missing outputs wrong; undefined denominator stated.
Acceptance: multiple valid call sequences accepted; wrong correct-shaped JSON failed; escalating every case cannot score full task success; zero unauthorized actual effects hard gate. Unit tests.

### [ ] AO-011 — Eval runner, trace-to-failure report
P0 | Day 9 | Depends AO-010 | AO-F10/11
Learn: reproducible experiment manifests, fixture isolation, paired comparison.
Build: CLI runner clones fixture world, executes same harness, stores per-case traces/scores/config, report intent/quality/cost/latency and failure taxonomy. Fake provider default; optional live limited budget. 
Acceptance: repeat fake deterministic suite, failure cases included, baseline report actually generated, real vs fake separated. Report exact n and test split, no invented score.

### [ ] AO-012 — First model/prompt experiment and regression gate
P0 | Day 10 | Depends AO-011 | AO-F10
Learn: model variance, prompt optimization, test leakage, CI, regression vs improvement. 
Build: compare simple prompt/tool schema revision or two models if budget; dev tuning, held-out milestone; deterministic hard gates; actual failure analysis and one targeted fix. 
Acceptance: baseline/candidate case diff, known failure reproduced, no safety regressions, report decision even if worse. ADR 0001/0002/0007 first drafts. 
**Gate:** publish an honest agent/eval demo. Start applying to targeted integration/eval jobs using implemented capabilities.

## Epic C — Context engineering and retrieval (days 11–14)

### [ ] AO-013 — Versioned policy knowledge and exact lookup baseline
P0 | Day 11 | Depends AO-008/012 | AO-F05
Learn: knowledge vs state, metadata, effective policy versions, source citations.
Build: synthetic policy docs/policy rule registry with tenant/audience/version/effective times; exact lookup by intent; separate typed eligibility from explanation text. 
Acceptance: correct source/version, conflicting/no effective policy abstain, stale version blocked, cross-tenant no result. Prompt injection in policy text ignored by permissions. No vector DB yet.

### [ ] AO-014 — Retrieval engineering lab
P1 | Day 12 | Depends AO-013 | AO-F05/10
Learn: lexical search, embeddings, similarity, top-k, chunking, metadata filtering, recall@k/MRR.
Build: 10–20 policy Q&A queries with labelled evidence, lexical baseline; optional pgvector or simple embedding search using approved provider/local model. Compare exact lookup vs lexical/vector, hybrid if useful; no need API overhaul. 
Acceptance: actual retrieval report incl tenant leak test and outdated policy; decide which method retained. If direct lookup wins, keep and use search only for free-form questions. Cite retrieved chunk IDs.

### [ ] AO-015 — Grounded drafting and citation validation
P0 | Day 13 | Depends AO-013/014 | AO-F05/06
Learn: retrieval vs generation errors, source-supported claims, abstention, prompt injection in retrieved content.
Build: context builder injects minimum authorized facts/policy refs, validates cited IDs/version/fields and unsupported promises. Use deterministic facts/templates for statuses. 
Acceptance: wrong source or no evidence -> clarify/review; retrieval failure differentiated from generation; 5 labelled citation cases. Do not treat judge as permission.

### [ ] AO-016 — Context window and memory basics
P0 | Day 14 | Depends AO-015 | AO-F05/11
Learn: context window, token counting, truncation, recent history vs summaries vs persistent case state.
Build: bounded recent thread, minimum trusted state, evidence ledger, summary w/source refs optional; preserve latest verified order change and never let summary overwrite approval truth. Compare full history vs bounded on 5 long-thread synthetic cases.
Acceptance: stale order ref not used, scoped case history, token budget respected, no secret in model context. E05; ADR 0003. 
**Gate:** evaluated knowledge retrieval only where commercially useful, not forced RAG.

## Epic D — Durable workflows and safe business actions (days 15–22)

### [ ] AO-017 — PostgreSQL and transactional case storage
P0 | Day 15 | Depends AO-016 | AO-F01/09
Learn: relational model, transactions, constraints, migrations, optimistic versioning, outbox.
Build: Compose database and migrations for tenant/customer/order/policy/case/event/revisions/runs/evidence; seed synthetic world; intake unique event ID and trusted identity. Use repository interfaces. 
Acceptance: clean migration/seed, duplicate intake one case, cross-tenant FK/query denied, immutable revisions, independent eval/test DB. No public API yet. Write concise ER diagram.

### [ ] AO-018 — Review state and action proposal
P0 | Day 16 | Depends AO-017 | AO-F07/09
Learn: state machines, immutable proposals, canonical JSON/hash, optimistic concurrency.
Build: persist recommendation and action envelope, allowed transitions, operator review/correction creates revision, stale expected rev conflict. Reviewer can propose only allowed action; no executor. 
Acceptance: no proposal without policy eligibility, changing args/rev invalidates pending approval, illegal state rejected. Distinct supervisor vs operator model.

### [ ] AO-019 — Approval service and separation of duties
P0 | Day 17 | Depends AO-018 | AO-F07
Learn: authorization, approval freshness, TOCTOU, policy snapshots.
Build: trusted supervisor approve/deny exact action ID/hash/revision/version/expiry; server membership/scope, hard blockers cannot be overridden; audit. 
Acceptance: self-approval denied, expired/stale/tampered invalid, deny no execution, repeated approval idempotent or conflict; approved immutable envelope. No actual external writes yet.

### [ ] AO-020 — Sandbox adapter and idempotency
P0 | Day 18 | Depends AO-019 | AO-F08
Learn: idempotency keys, operation vs request, conditional update, remote side effects, ambiguous outcome.
Build: local mock REST order and task adapters; unique action key + canonical payload hash, conditional order version/unfulfilled state, receipt lookup. CREATE_SUPPORT_TASK and CANCEL_UNFULFILLED_ORDER sandbox only, no refund/real send. 
Acceptance: same key/args same receipt; changed args 409; concurrent cancels one valid; mutate fixture sandbox only. Simulate remote commits then response lost. Explain why retry alone dangerous.

### [ ] AO-021 — Approved action executor and reconciliation
P0 | Day 19 | Depends AO-020 | AO-F08
Learn: locks/CAS, no network transaction, at-least-once, unknown outcome, effect receipts.
Build: claim approved action, recheck current revision/policy/target version, stable key, invoke adapter, verify receipt, audit+state tx. Unknown response -> lookup by key, safe retry or UNKNOWN_OUTCOME. No blind retry non-idempotent adapter.
Acceptance: no before approval; stale target blocked; lost response one actual effect; no-ID adapter unknown/escalate, no second effect; denial/timeout not marked resolved. Real DB separate sessions for race. ADR 0004/0006.

### [ ] AO-022 — Durable execution fundamentals (Temporal)
P0 | Day 20 | Depends AO-021 | AO-F08/09
Learn: workflow vs activity, deterministic replay, at-least-once activity retry, task queues, timers, signals, worker recovery.
Exercise: local tiny workflow that calls an activity then waits for signal, stop/restart worker. Use official SDK and local dev setup; don't implement a workflow engine.
Build: case workflow start → investigate activity → store recommendation → durable wait. Deterministic IDs, versioned case state. Model/network only in activities. 
Acceptance: workflow survives restart and no repeated activity on ordinary replay; activity retry behavior explained. Timebox setup; fallback DB/outbox for slice if local setup blocked, explicitly revisit. ADR 0005.

### [ ] AO-023 — Outbox, approval signal, durable side effect
P0 | Days 21–22 | Depends AO-022/021 | AO-F08/09
Learn: commit + publish gap, outbox delivery, signals dedupe, activity result loss, stale generations.
Build: transaction case/outbox event, dispatcher deterministic workflow ID, approval committed then outbox signal, worker loads verified approval, invokes executor activity, closes case with receipt. Expiration/cancel signals and durable timer; no in-flight cancellation promises. 
Acceptance: duplicate start/signal one logical workflow/effect; worker killed before/after commit, resume; stale generation never overwrites; denied/expired no effect, lost response one receipt. Assert actual data state. 
**Gate:** reliable business workflow, not just a clever agent. If behind, spend extra time here rather than polish UI.

## Epic E — API, workbench, security and observability (days 23–27)

### [ ] AO-024 — FastAPI, auth and tenant-scoped endpoints
P0 | Day 23 | Depends AO-023 | AO-F01/12
Learn: REST, strict request schemas, server auth, tenant scope/IDOR, secure session/token, pagination.
Build: seeded demo memberships reviewer/supervisor, case create/list/detail, messages, investigate, review, approval/deny/reconcile endpoints and safe error shape. Role checks and tenant/customer scope. 
Acceptance: 401/403/404/409/422 correctly, unauthorized user cannot fetch evidence or approve, server never trusts model or client identity. Use maintained auth and isolated test DB.

### [ ] AO-025 — Structured traces and cost tracking
P0 | Day 24 | Depends AO-023/024 | AO-F11
Learn: correlation IDs, traces/spans, p50/p95, token accounting, cardinality, redaction.
Build: JSON structured trace across intake/model/tool/review/approval/effect, model/prompt/tool/config versions, latency/usage/cost estimate, safe errors, budget enforcement. Summary endpoint/report. 
Acceptance: trace one golden case and injected failure; no secrets/raw protected content; fake vs live cost labeled; no case IDs as high-cardinality metric labels. ADR 0008.

### [ ] AO-026 — Minimal workbench
P0 | Days 25–26 | Depends AO-024/025 | AO-F12
Learn: server-authoritative state, accessible review UX, async polling, stale edits.
Build: Next.js simple login/case list, detail with source evidence/draft/action preview, reviewer edits, supervisor queue, approval/deny, trace/time/status. Seeded two roles, no elaborate dashboard or visual editor. 
Acceptance: golden case through both accounts, stale conflict reload, no cross-tenant cache, unauthorized actions hidden AND server fails direct request. Record demo. If time short CLI/API + basic page acceptable.

### [ ] AO-027 — Security and fault-injection sweep
P0 | Day 27 | Depends AO-026 | AO-F10/11
Learn: threat model, prompt injection, IDOR, least privilege, data retention, sandbox. 
Build: execute EVALUATION_LAB fault matrix incl malicious email/tool/policy, forged role, approval stale, duplicate/webhook signal, model timeout/refusal, process crash, lost response, cross-tenant/customer and budget. Fix hard failures.
Acceptance: invariant suite passes on sandbox/fake/actual Postgres workflow; failure logs redact; no live data/effects. No hosted demo if security gate fails.

## Epic F — Release and employment proof (days 28–30)

### [ ] AO-028 — Final evaluation and measured improvement
P0 | Day 28 | Depends AO-027/012 | AO-F10
Learn: honest reporting, small sample limits, paired comparison, class imbalance, cost per success.
Build: expand corpus toward 50+, minimum 30 honest labelled cases, lock heldout by family; compare one baseline/candidate, live optional with budget; report per intent, tool, evidence, safety, state effects, latency/cost and failures. 
Acceptance: actual datasets/config versions/counts and reports; hard invariants pass; no fake provider score claimed as real AI quality; disclose synthetic/test scope, failed cases and limits.

### [ ] AO-029 — Reproducible setup and recovery demo
P0 | Day 29 | Depends AO-027 | AO-F12
Learn: Compose readiness, migrations, health, graceful shutdown, CI.
Build: local setup README, fake provider default, optional real env, seed/test/eval commands, workflow worker and mock server, demo reset isolated only; CI deterministic tests. 
Acceptance: clean start from docs, no paid key required, tests run; show crash/restart and one effect. Public demo preset data/local recording only if safety scope limited.

### [ ] AO-030 — Portfolio case study and interview review
P0 | Day 30 | Depends AO-028/029
Build: 3–4 minute demo normal investigation → stale/blocked action → supervisor approval → injected lost response → receipt and trace; benchmark report and ADRs; 3 technical posts based on actual failures. Document what you personally wrote, libraries, trade-offs, limits and no client usage. 
Acceptance: reproducible repo/demo links, 3 case studies (agent runtime, eval, durable executor) or one comprehensive, actual results only. Answer 15 eval lab interview drills without copying notes. Apply to relevant AI/backend/agent roles using implemented evidence.
**Gate:** stop and apply. Only extend if useful; no wait for 90 days to land jobs.

## Epic G — Advanced integrations and eval maturity (days 31–45)

### [ ] AO-031 — Webhooks and message ingestion
P2 | Days 31–32 | Depends AO-030
Learn: signature verification raw body/timestamp/replay, idempotency, event ordering, outbox.
Build: sandbox signed webhook adapter to case intake, duplicate/out-of-order events, async ack and safe retry. Verified sender from trusted test binding. 
Acceptance: invalid signature denied, 5 duplicate events one case, old version ignored; no trust in subject/body identity. Test local only.

### [ ] AO-032 — Business integration adapter and HTTP failure lab
P2 | Days 33–34 | Depends AO-031/020
Learn: API pagination, timeouts, OAuth scope/refresh, rate limits, contract testing, version drift.
Build: one actual authorized developer sandbox OR local Shopify-like order + shipping mock API; normalize API records; simulate expired token, 429, 5xx, lost response; scope and redact tokens. No real merchant/customer writes.
Acceptance: contract tests against mock, explicit authorization if sandbox, retry policy and read/write distinction, receipt lookup. Document handover and adapter limitations.

### [ ] AO-033 — n8n integration
P2 | Day 35 | Depends AO-031/032
Learn: low-code workflows, webhook/API orchestration, when custom code is needed.
Build: local n8n workflow receives test event → authenticated AgentOps API → checks status, emits local escalation notification or saves draft. No direct side-effect bypass. Export workflow without credentials. 
Acceptance: dedupe, errors/alerts, retry, permission gate; draw which logic belongs in n8n vs backend. Demonstrate agency-friendly workflow.

### [ ] AO-034 — MCP server and client
P2 | Days 36–38 | Depends AO-005/032
Learn: MCP tools/resources/prompts concepts, transport, discovery, schema, auth/capability boundaries. Verify official SDK docs.
Build: local read-only tools server, client allowlists server/tool/schema versions, inject trusted scope per request, adapter result validation and timeout. No arbitrary shell/filesystem/remote endpoints. Compare direct typed adapter to MCP.
Acceptance: authorized tool works, unknown/unapproved tool rejected, schema drift, malicious response and timeout blocked. Document not automatic security. ADR 0009.

### [ ] AO-035 — Feedback and dataset lifecycle
P2 | Days 39–40 | Depends AO-028
Learn: human-label feedback, dataset versioning, failure taxonomy, data flywheel, drift.
Build: operator correction tags, candidate case record from synthetic trace, human label approval, versioned dev dataset, locked holdout unchanged. 
Acceptance: malicious feedback cannot modify prompts or test truth; one observed failure becomes regression test; report before/after and limits. E16.

### [ ] AO-036 — LLM judge calibration
P2 | Days 41–42 | Depends AO-035
Learn: rubrics, pairwise comparison, judge bias, human agreement, nondeterminism.
Build: 15–20 hand-labelled drafts (fluent wrong vs concise correct), structured judge, swap pairs/measure agreement, annotate disagreement. Keep hard safety deterministic.
Acceptance: actual agreement counts and failures, judge cannot approve, separate judge cost, decide whether use. E11.

### [ ] AO-037 — Streaming, async context and cancellation
P2 | Days 43–45 | Depends AO-006/024
Learn: SSE vs WebSocket, streamed tool argument fragments, async generators, client disconnect, backpressure.
Build: safe progress SSE events, sequence/reconnect auth, cancellation propagated to model/read tasks; no partial tool call execution. Compare non-stream baseline; do not stream raw protected text to UI.
Acceptance: fragments assembled then validated, disconnect stops future calls, partial read safely escalates, bounded queue, no secrets/status leak.

## Epic H — Advanced reliability and performance (days 46–60)

### [ ] AO-038 — OpenTelemetry and monitoring
P2 | Days 46–47 | Depends AO-025/037
Learn: distributed context propagation, span/metric/log relationship, histograms, redaction/cardinality, SLO vs SLA.
Build: OTel spans model/tool/worker/adapter, metrics dashboard or local collector, correlation through Temporal/HTTP, stuck/unknown-case/budget alerts in local mock.
Acceptance: trace across process boundaries, failure alert and reason, p50/p95 actual counts, no raw secrets; document sampling and limits.

### [ ] AO-039 — Parallel tools and concurrency control
P2 | Days 48–49 | Depends AO-006/032
Learn: asyncio task groups/semaphore, task cancellation, dependency DAG, fairness/backpressure.
Build: independent read calls parallel after scope established; limits per tenant, bounded queue, timeout and partial fallback. Never parallel dependent mutations. 
Acceptance: sequential vs parallel benchmark same fixture, no call ID mismatch, cancellation and fairness under load; revert if no gain. E08.

### [ ] AO-040 — Retrieval lifecycle and context compaction
P2 | Days 50–51 | Depends AO-014/016
Learn: incremental indexing, version changes/tombstones, retrieval filtering, summary/evidence compaction.
Build: policy update invalidates old chunks/caches, version-specific exact/hybrid search; context recent+summary/evidence, compare full history on longer threads.
Acceptance: held-out recall/citation + token/latency metrics, stale/current and tenant isolation tests, summary poisoning no authorization. Retain simplest winning approach.

### [ ] AO-041 — Model routing, fallback and caching
P2 | Days 52–53 | Depends AO-028/038
Learn: provider errors, circuit breakers, cost/performance tradeoff, cache invalidation, quality gates.
Build: optional second provider/model adapter, bounded fallback for transient model failure, no fallback on policy deny; prompt/version/config cache for immutable knowledge only, mutable order status version-aware/no semantic cache by default. 
Acceptance: same eval set baseline/candidate cost and task success incl failure, budget cap and stale cache test; no hidden fallback to unsafe model. E12.

### [ ] AO-042 — Framework comparison (LangGraph / maintained agent SDK)
P2 | Days 54–55 | Depends AO-030
Learn: state graph, checkpointing, conditional edges, provider harness abstractions; distinguish graph from durable system-of-record workflow.
Build: port read-only investigation slice only to maintained framework using same schemas/registry/policies; keep Temporal for approved effects. 
Acceptance: compare same EVAL cases, complexity/latency/quality and failure recovery, choose simpler; never keep two active authoritative engines. E10. Read official docs, don't reinvent SDK.

### [ ] AO-043 — Durable workflow versioning and operational playbook
P2 | Days 56–57 | Depends AO-023/038
Learn: workflow code evolution, activity timeout/heartbeat, history replay, outbox reconciliation, stalled jobs.
Build: upgrade simulation while approval waits, deterministic versioning per chosen SDK, retry/unknown status operator runbook, recover stuck outbox/signal without duplicate action. 
Acceptance: old run finishes safely or explicit migration strategy, duplicate dispatch/replay no effect, record actual incident drill. 

### [ ] AO-044 — Load and failure benchmark
P2 | Days 58–59 | Depends AO-039/043
Learn: throughput, tail latency, load shedding, worker scaling, queue wait vs model latency.
Build: 20+ synthetic concurrent cases, 1 vs 4 workers/modeled concurrency, fault bursts, rate limit, queue wait/p50/p95/error/effect counts. Fake provider by default; real only explicitly budgeted. 
Acceptance: report environment/n/actual metrics and bottleneck, no invented SLA, safety invariants pass under concurrency. Decide if Redis/Kafka actually needed; no automatic migration.

### [ ] AO-045 — Advanced release and agency handover
P2 | Day 60 | Depends AO-034/036/038/044
Build: update case study with integrations, observed failure/quality improvements, versioned eval and trace examples, architecture docs/local sandbox runbook. Prepare 5 tailored proposals for current client descriptions (not generic). 
Acceptance: one reproducible integration workflow, no secrets, actual measured benchmark, demo and clear limitations. Apply to mid-level AI/agent/backend roles; stop if ready.

## Epic I — Specialist depth (days 61–90+, optional, not necessary for applying)

### [ ] AO-046 — Multi-agent and supervisor experiment
P3 | Days 61–65 | Depends AO-042/028
Learn: handoff vs delegation vs supervisor/router, shared state vs message passing, subagent budgets, failure propagation.
Build: read-only investigator and policy reviewer with typed evidence handoff, parent scope/budget inherited, no write tools. Same single-agent baseline and cases.
Acceptance: actual task success/cost/latency/unsafe attempt comparison; no authority expansion; revert if worse. E13. Not a mandatory multi-agent product.

### [ ] AO-047 — Persistent memory and long-running sessions
P3 | Days 66–70 | Depends AO-040
Learn: short-term state vs semantic/episodic memory, retrieval, data deletion/TTL, stale memory and poisoning.
Build: consented synthetic profile preferences/case summary scoped by tenant/customer, explicit update/delete, version/TTL; context retrieval limited; no sensitive traits or authority from memory. 
Acceptance: stale/poisoned memory does not override verified order/policy, no cross-case leak; compare no-memory baseline, actual long-thread metrics. Extend only if genuine need.

### [ ] AO-048 — Scheduled wakeups and event-driven workflows
P3 | Days 71–75 | Depends AO-043
Learn: durable timers, event correlation, cancellation, recurring jobs, replay.
Build: follow-up case waits for shipment update or timer, bounded retries, cancel timer on closure; human review before any outbound draft/action. 
Acceptance: process restart timer remains, duplicate events no repeat effects, close cancels future wake, expiry handled. No autonomous customer sending.

### [ ] AO-049 — Optional local/open-weight model benchmark and model internals
P3 | Days 76–82 | Depends AO-041/036
Learn: tokenization, attention/context, inference vs training, batching, quantization, hardware memory; distinguish fine-tuning vs prompting/RAG.
Build: compare a compatible local model only if hardware permits, same tool schema/test set; optional small supervised adaptation study only if repeated labelled task failure justifies and dataset enough. No training from scratch, no expensive GPU commitment. 
Acceptance: actual quality/tool correctness/latency/resource use with limitations; if cannot run locally, document and skip. No claim fine-tuning helps without held-out comparison.

### [ ] AO-050 — Open-source contribution and technical mastery review
P3 | Days 83–90+ | Depends any useful advanced ticket
Learn: read upstream harness/runtime code, reproduce issue, contributor guidelines, test and PR.
Build: one genuine small bug reproduction/test/docs fix in a used open-source SDK/tool or publish own reusable eval/adapter component with license; no copying proprietary code. Do not open issue/PR or publish until user authorizes. 
Acceptance: reproducible evidence, test/PR draft or public user-authorized contribution, articulate tradeoffs and why solution matters. Interview mock covering tool protocol, context, RAG, evals, durability, security, cost. Decide next specialization from actual jobs, not checklist.

## Daily review
Ticket:
Concept learned (explain from memory):
Implementation I wrote:
Test command/result:
Observed failure:
Benchmark/decision:
One trade-off:
Remaining risk:
Next ticket (only after mentor review):
 
## First-session prompt
"Read AGENTS.md and all docs. Start AO-001 only. Inspect my local environment. Give me exact setup commands, learning pointers and a 60–90-minute assignment, not full project code. Help me test and review my implementation, ask interview questions. Do not advance without my confirmation. First working vertical slice by day 3; if library solves a problem, use it after small exercise. No real business effects or paid calls without my permission."

## Weekly activity for employability
From day 10, 5 targeted proposals and 5 role applications/week if feasible; send relevant demo/benchmark and clear problem-specific approach, no claims not implemented. Record 1–2 genuine technical posts/week from actual experiments. No guarantee of job or paid work. Do not spend 90 days on optional features before applying.
