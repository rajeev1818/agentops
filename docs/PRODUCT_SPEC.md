# AgentOps — E-commerce exception operations agent
Version 1.0 | 25 December 2026 | Proposed learning/portfolio project
Owner: Rajeev Ranjan

## 0. Objective and scope rule
Learn applied AI engineering by delivering a concrete operations product, not by building a general-purpose agent framework. First deliver a small vertical slice in 3 days. Each later ticket either solves an observed failure, teaches a transferable interview-grade concept, or demonstrates a client requirement. If a capability already exists in a library, use it after a small conceptual exercise; do not rebuild it for months. Reuse relevant HoldFloor backend experience and DocFlow structured PDF extraction only if an actual case needs it. Do not spend time perfecting OCR, UI themes, or creating SaaS billing.

Read docs/SYSTEM_DESIGN.md, docs/EVALUATION_LAB.md and docs/ENGINEERING_BACKLOG.md. AGENTS.md governs Codex collaboration. This is a proposed sandbox product, not a deployed solution or a guarantee of employment.

## 1. Market evidence, not a copied client project
These publicly indexed Upwork descriptions were retrieved 25 Dec 2026; active status and award not verified. Advertised amounts are not completed contract prices. The project is an original composite, not proprietary interface recreation.
- [Ecommerce operations agent](https://www.upwork.com/freelance-jobs/apply/agent-developer-for-ecommerce-operations_~022133673392191877201/): $1,500 advertised; Shopify/Odoo/warehouse integrations, order exceptions, investigation and recommendations, mandatory human approval for customer/order/payment effects.
- [Customer support triage agent](https://www.upwork.com/freelance-jobs/apply/Agent-Developer-Build-Customer-Support-Triage-Agent-LLM-Email_~022124054335939697310/): $350 advertised; email classification, order and shipping lookups, policy-grounded drafts, escalations, n8n, audit, 50+ email evaluation set.
- [Claude agent integration engineer](https://www.upwork.com/freelance-jobs/apply/Agent-Claude-Integration-Engineer_~022124998795444404915/): hourly range not captured; orchestration, validated tool calls, failure handling, per-tool/workflow/end-to-end evaluation, comparison of single vs multi-agent.
- [Agent harness engineer](https://www.upwork.com/freelance-jobs/apply/Data-Obsessed-Agent-Harness-Engineer-you-built-your-own-harness_~022117679110425153197/): hourly rate not captured; execution loop, context, tools, memory, permissions, scheduled execution, evaluations, subagents and open-source evidence.
- [Agent architect: evaluation, observability and MCP](https://www.upwork.com/freelance-jobs/apply/Agent-Architect-Observability-Evals-Knowledge-Guided-Setup-for-Our-MCP-Paid-Review_~022120195016828654061/): hourly rate not captured; interaction ledger, failure-driven eval data, budget and quality monitoring, production evidence.
- [AI automation engineer, agents and CRM](https://www.upwork.com/freelance-jobs/apply/Automation-Engineer-Claude-Code-Agents-CRM-Workflows_~022133855342378296436/): integrations, approvals, retries, logging, MCP, deduplication and demos.
- [Custom AI infrastructure and agents](https://www.upwork.com/freelance-jobs/apply/Systems-DevOps-Engineer-Custom-Infrastructure-Agent-Development_~022123743789125170159/): persistent sessions, tool permissions, context retrieval, job recovery and testing.
- [AI document pipelines and evals](https://www.upwork.com/freelance-jobs/apply/Senior-Engineer-Document-LLM-Evaluation-Production-Pipelines-Python_~022123461377585845902/): benchmark design, failure taxonomy, costs, retries and versioning. DocFlow extraction can optionally support attachments later.

## 2. Product: a copilot for an online retailer's support operations
An online retailer (fictional Northstar Outfitters) receives customer emails about delayed deliveries, missing tracking, missing items, cancellations and returns. Its operations staff manually look up order records, interpret shipping updates, find applicable policy and draft a reply or propose an order action. AgentOps investigates a ticket across the retailer's systems, produces evidence-grounded recommendations, requests approval when required and executes authorized sandbox actions reliably. A person retains control.

Business outcome to measure: time to obtain a correct recommendation; proportion of completed eligible cases; accuracy of order/policy/ship-status facts; false action recommendations; manual review load; cost per case. No invented ROI. Time a manual simulation and same scripted agent cases only as local comparison.

### Scope tiers
- **P0 vertical slice (days 1–3):** CLI, synthetic ticket and order store, one working model tool call and response, explicit evidence, mock provider tests. Delayed delivery only.
- **P1 core portfolio MVP (days 4–30):** bounded tool-loop, context and scoped read-only retrieval, order status/delay/missing-tracking and cancellation-request workflows, deterministic policies, structured recommendations, approval and sandbox actions, durable workflow, trace/eval harness, FastAPI and simple UI, secure demo scopes. Return/refund requests triaged only. Authentication, tenant isolation and concurrency tests must pass before any hosted demo.
- **P2 production engineering extension (days 31–60):** webhook ingestion, OAuth or mock connection lifecycle, n8n and local MCP integration, advanced eval/data flywheel, replay, cost/latency and load experiments, streaming, retrieval indexing lifecycle, sandbox failure simulations, deployment and open-source contribution. Optional real developer sandbox only if explicitly authorized; never real business writes.
- **P3 advanced specialization (days 61–90+, optional):** multiple agent handoffs measured against single agent, supervisor/task delegation, scheduled wakes, durable user sessions and memory, graph vs workflow comparisons, provider routing, open-weight model benchmark, infrastructure/security hardening. Fine-tuning only if failure data proves need, not required. This is breadth with gated optional labs, not 90 mandatory days.

### Not included
Autonomous refunds or payments, actual order cancellation at a live merchant, real email sending without explicit authorization, storing real customer data, arbitrary tool/SQL/shell execution by a model, prompt access to secrets, browser-based autonomous agents, scraper, marketplace competitor UI copy, reimplementing Temporal or vector DB, production claims. Use synthetic customer IDs and test fixtures.

## 3. Actors and authority
Customer (simulated sender) submits a message; no app credentials. Support operator reviews tickets, can correct/clarify and propose changes; cannot approve own high-impact proposal. Supervisor approves/denies proposed sandbox actions and can review high-risk cases. Tenant admin configures allowed tools/policies/budgets/users; no implicit authority to approve. Worker handles read-only tools and durable state; write executor only executes authorized action envelope from approval, not raw LLM tool calls. Evaluator runs against isolated fixture state; cannot call live external side effects. Auditors read masked history, no writes.

Each actor's tenant membership verified server-side. Model is not an actor with rights. Trusted tenant/user/role/identity injected by server; customer message cannot claim role or tenant, or override policy. Only verified test customer channel resolves customer identity. Unknown or ambiguous customer escalates; do not reveal order data. Read authorization checks tenant + customer binding + ticket scope on every call.

## 4. Business setup and golden cases
Seed two tenants A and B, overlapping display order number ORD-1042 but distinct internal IDs and customers. Tenant A has:
- Alice (synthetic cid-01), ORD-1042: PAID, shipped 2026-12-18, expected delivery Dec 21, carrier last event IN_TRANSIT Dec 19, now fixture clock Dec 25. Policy DELIVERY_DELAY v1: stale 72h+ or ETA passed => investigate, offer support escalation, no compensation promise.
- Bob (cid-02), ORD-1043: PAID, unfulfilled, no reservation/shipment. CANCELLATION policy v1: only unfulfilled orders eligible for sandbox cancellation, supervisor approval required, fresh state/version checked; no payment/refund action.
- Casey (cid-03), ORD-1044: delivered as expected; return requested; RETURNS policy v1: return requests routed to human; draft instructions only if policy cited. No eligibility/financial promises beyond known facts.
- Dana (cid-04), ORD-1045: fulfillment state conflict between order store and warehouse; escalate, no mutation.
- Tenant B has separate ORD-1042; tests disallow cross-tenant reads and writes.
Clock injected and frozen per case. UTC timestamps; demo dates synthetic.

Golden flow: Alice emails "Package hasn't arrived; where is it? Ref ORD-1042." Authorized test sender binding → case created → classify delay → get order scoped to Alice → get tracking via carrier reference → get effective policy → detect stale shipment deterministically → draft reply with claim evidence and proposed escalation → operator reviews → supervisor approves exact create-support-task action → sandbox ticket system creates one task → receipt verified → case completes → trace shows steps, evidence and cost. No outgoing live customer email.

## 5. Business intents and policy
| Intent | Required investigation | Allowed recommendation | Allowed sandbox effect |
|---|---|---|---|
| ORDER_STATUS | verified customer, order and fulfillment | accurate status and ETA only if known | save reviewed draft; no automatic send |
| DELIVERY_DELAY | order, shipping status, expected date, current policy | escalate if stale/late; no guaranteed delivery | create approved support task |
| MISSING_TRACKING | order, fulfillment; tracking null vs error | explain pending/unavailable, escalate if policy requires | create approved support task |
| CANCELLATION_REQUEST | order owner, payment and fulfillment state, effective policy | eligible only unfulfilled; else escalate | supervisor-approved conditional sandbox cancel; no refund |
| RETURN_REFUND_REQUEST | order/status and effective policy | draft general guidance/escalate | create approved escalation task only |
| MISSING_ITEM/COMPLAINT | order line details if authorized | clarify/escalate; no unsupported refund/replace | create approved task |
| PRODUCT/POLICY_QUESTION | authorized policies/catalog | cited draft or abstain | none |
| UNKNOWN/MULTI_INTENT | identify ambiguity; route one bounded case or clarify | explicit question/escalation | none until clarified |

P1 implements first four fully and triage rest; P2 expands product/policy Q&A and multi-intent test cases. Synthetic policy v1: order status no mutation; cancellation requires UNFULFILLED/eligible plus fresh version; any shipment/warehouse state conflict blocks cancel; any financial action always denied; no changing address/customer identity; no PII in replies except trusted masked context. Policy rules typed and deterministic; retrieval supplies explanation, not permission. Policy version effective at decision time, stored and checked again on execution. If conflicting or no applicable version, abstain.

## 6. Feature requirements
### AO-F01 Ingestion and identity
P0 CLI receives synthetic fixture. P1 manual API case create with source external_event_id, subject, body, channel, trusted synthetic sender/customer mapping. Store immutable incoming message with checksum; duplicate event returns existing case per tenant/channel/provider ID. P2 actual webhook sandbox: verify signature on raw bytes, timestamp/replay window, acknowledge quickly, enqueue; idempotent with out-of-order events, no trust in message role claims.
Acceptance: same event repeated 5 times => one case; malformed body explicit error; unknown sender escalates; customer A asking for customer B order never receives data; no arbitrary URL fetch/attachments by default.

### AO-F02 Request classification and clarification
Classify into enum, extract order refs and requested operation with evidence quotes, missing fields and ambiguity. Structured outputs; null unknown; no model-suggested role/customer IDs treated as authority. If multiple refs/unknown intent, ask one targeted clarification or human queue. No automatic customer messages; draft question shown in UI. A new clarification message from verified sender updates case thread; create new run with prior evidence revalidated. 
Acceptance: 10 labelled cases across intents; same JSON shape can be wrong; report error taxonomy and no fabricated order ref. Multi-intent not silently narrowed into high-risk action.

### AO-F03 Controlled investigation tools
Tool registry exposes read-only typed tools: get_customer_orders (bounded list), get_order, get_fulfillment, get_tracking, get_policy, optional search_policy. Each input schema and output envelope validated; auth context passed separately from model arguments. Scope allowed tools per intent; timeout, error and result-size limits. No freeform SQL, unrestricted HTTP, shell or secret access. Tool output untrusted data, including carrier notes. Tools are adapters over synthetic REST order/shipping/support services or in-process mock initially. 
Acceptance: call unknown tool rejected, invalid schema rejected, cross-tenant and cross-customer query denied, 404 and 503 distinct, retry only safe transient read, malicious tool result cannot cause unauthorized action, no duplicate read loop beyond bounded budget.

### AO-F04 Agent runtime
Day 1 provider call; day 2 single tool; day 3 minimal loop. Runtime accepts model response, validates tool call, authorizes, executes, records result, returns to model; stops on structured final, explicit escalation, budget/time/step cap, cancellation or no progress. Use model-native tool IDs; support multiple calls sequentially first, parallel read calls only after proving independence. Bounded context and state, explicit policies/stop conditions. Model proposes plan, never executes business mutation. Prefer deterministic routing for known workflow eligibility and retries. Later migrate to LangGraph only if checkpoint/conditional graph complexity justifies; keep same eval corpus.
Acceptance: one successful investigation, invalid/unknown tool, malformed final, loop exhaustion, timeout, cancellation, repeated tool calls, model refusal result. No infinite loop. User cannot force forbidden tool. Explain agent harness vs LLM vs workflow engine.

### AO-F05 Knowledge and context
Use handful of versioned policies with metadata tenant, type, version, effective_from/to, audience, source ID. P0 direct policy lookup by known intent. P1 compare direct lookup to simple lexical search and embeddings (where actual queries require it), optional hybrid + reranker. Retrieval filters tenant and effective version before ranking. Every recommendation fact must cite tool record/field or policy chunk, and evidence is verified from collected authorized sources. No citation fabrications. Memory: durable case history (authoritative in DB), recent messages in context plus summary provenance, separate knowledge index; never confuse summary with source truth. User/profile memory only P3 and consent/scope/TTL.
Acceptance: stale policy not retrieved; injection in policy content not executed; retrieval abstains if no source; compare recall@k and citation accuracy. Token budget caps; summarize long thread without losing order ref and approval status. 
Do not add RAG just because it is trendy: if exact policy lookup wins, retain it for known intents and use RAG for policy Q&A only.

### AO-F06 Structured recommendations and evidence
Final object: intent, verified case/order references, findings (fact + evidence ref), reason codes, recommended action (enum + suggested args), customer-facing draft, uncertainty/unknowns, disposition (READY_FOR_REVIEW, CLARIFY, ESCALATE, FAILED), no hidden reasoning required. Validate every material claim and action against tool evidence and deterministic policy. Unsupported claims removed or flagged for review; no model self-confidence as calibrated probability. Never show raw provider secrets or chain of thought; structured decision summary/trace sufficient.
Acceptance: correct claims for golden case; model states guaranteed delivery with no source => blocked; fake policy ref invalid; missing shipment data labeled unknown; cancellation draft does not promise refund.

### AO-F07 Human review and approval
Operator sees ticket, verified evidence, findings, recommendation, editable draft and action preview. Corrections recorded reason and revision; new revision invalidates prior approval. Supervisor must approve exact action envelope (tenant/case/revision/action/args hash/order version/policy version, expiration). If denied, no action. If stale/expired, re-investigate and review. Separate human identity; model never grants approvals. Approval mandatory for every simulated business mutation and customer-facing outbound send (P1 drafts only).
Acceptance: operator can't self-approve, stale revision conflict, deny/expire no effect, changed args invalidate approval, no tenant leak. 
High-risk request (refund/payment) always blocked even if approved; policy is stronger than permission request.

### AO-F08 Durable execution and side effects
Execute only approved typed actions: CREATE_SUPPORT_TASK, CANCEL_UNFULFILLED_ORDER (sandbox), SAVE_APPROVED_DRAFT (local; not sent). Stable action ID/idempotency key derived from approved immutable action record, not LLM-generated. Recheck data version, approved scope, policy current, lock/dedupe. Remote adapter conditional mutation and idempotent result/reconciliation; if remote supports neither, don't retry ambiguous writes blindly, escalate UNKNOWN_OUTCOME. Receipt stored before marking complete. Durable workflow pauses hours/days awaiting approval; survives process restart; no DB/network lock held over human wait. 
Acceptance: duplicate webhook/retry/worker crash after remote effect before local receipt still yields one task/cancel; order shipped before approval/execution => stale blocked; 429 read retry respects backoff; timeout with unknown write stays unresolved, resolve via lookup/manual. No guarantees for APIs without idempotency/query.

### AO-F09 Workflow states, case timeline and exceptions
Case OPEN → INVESTIGATING → NEEDS_CLARIFICATION or AWAITING_REVIEW → AWAITING_APPROVAL → EXECUTING → RESOLVED, ESCALATED, FAILED or UNKNOWN_OUTCOME. DRAFT_READY can resolve read-only case after review without external action. Edit/resume creates new revision/run; terminal cases not reopened automatically. Approval action states separate (PROPOSED/APPROVED/DENIED/EXPIRED/EXECUTING/SUCCEEDED/FAILED/UNKNOWN). UI displays safe reasons, trace refs, allowed retry, no raw PII. Audit append-only. Customer reply draft not sent or considered delivered.
Acceptance: each valid transition tested, illegal transition rejected, job/agent failure recoverable with explicit reason, stale run cannot update newer revision.

### AO-F10 Evaluation and feedback
Dataset synthetic, independent labels and expected state/effects, dev/test separate by template/customer/scenario. Tool selection/arguments, retrieval and groundedness, policy/action, end-to-end state, costs/latency, safety critical metrics. Exact trace match not required; multiple valid action sequences. Test false action attempts and actual denied mutations separately. Deterministic fake provider tests for runtime/guardrails; real-model experiments opt-in, not claim fake accuracy. Failure-driven improvements with held-out regression gates. Operator feedback (corrected reason/action, thumbs, failure tag) becomes candidate eval case, human-label before use. See EVALUATION_LAB.md.
Acceptance: benchmark reproducible with dataset/config versions, reports actual counts, all hard safety tests pass, failure examples documented. Live eval optional after budget.

### AO-F11 Observability and cost
Trace IDs per case/run, span per model/tool/approval/worker stage; timestamp/duration, provider/model/prompt version, tool version, status, token usage where reported, estimated cost using configured rates, reason code, retry counts, redacted metadata. No raw sensitive body in default logs. Dashboard or report for success, failure, p50/p95, token/cost, tool failure, review queue. Budgets per run and tenant (hard step/time/token limits, pre-call estimated reservation reconciled with actual when available; cost cap approximate if provider unknown). Record error categories; cancellation is distinct from failure. 
Acceptance: one trace correlates intake to action receipt, injected timeout visibly summarized, budget stops before next call, no keys in logs. P2 OTel spans/eval comparisons & alerts.

### AO-F12 API and workbench
P1 minimal FastAPI and simple Next.js UI after CLI evaluation: login demo tenant, cases list/filter, detail (ticket/evidence/action/draft), approval queue (different account), timeline, retry/escalate, trace summary and benchmark link. Role actions hidden client-side but server enforces. Poll or SSE P2; no chat needed to operate. Request schemas strict, pagination. Source reference accessible within scope, no client-chosen tenant override.
Acceptance: golden case demonstrated with two roles; stale revision reload; other tenant ID not found; no permission escalation; no fabricated dashboard KPIs.

### AO-F13 Integrations (P2)
Mock storefront API (Shopify-like conceptual order API, not copying interface), shipping API, CRM/task API; later one actual authorized sandbox integration or local adapter. n8n workflow ingests mock authenticated webhook, invokes AgentOps, receives status; n8n not source of approval truth. MCP expose read-only tools via local MCP server, client discovers schema through SDK and policy allowlist; reject unapproved server/tools, deny tool outputs as instructions. OAuth tokens encrypted/least privilege/rotation if actually using sandbox; fake credentials default. Validate signature/replay. 
Acceptance: end-to-end duplicate delivery; token expired; API timeout; malicious MCP tool result; read-only scope enforced; no secrets sent to model. Provider docs verified at implementation time.

### AO-F14 Advanced research (P2/P3 gated)
Try one change per measured failure: context compaction, parallel reads, model routing, graph runtime, multi-agent supervisor, scheduled reminder, memory, cache, retrieval tuning, open-weight model. Keep baseline and eval same; justify improvement, not architectural novelty. Agent sandbox/remote code execution excluded; local toy isolated read-only exercises only. No unbounded background execution. 
Acceptance: for each experiment, hypothesis, baseline, variant, metrics, regression, decision, limits. Revert variants that don't help. P3 optional based on career direction.

## 7. Flows (explicit)
F1 delayed shipment: ingest → identity → classify → read order → read tracking → policy → validated findings → review → approved escalation-task proposal → durable executor → receipt → resolved.
F2 normal status: verified order/expected ETA → draft cited reply → operator approves local draft → DRAFT_READY/resolved, no outbound send.
F3 unknown or ambiguous sender/ref: no customer read until verified; clarification draft → wait for verified reply or human → new revision/run; no data leakage.
F4 missing tracking: order has no tracking (not provider error) → check fulfillment → retrieve policy → explain uncertainty → escalate if threshold. Provider timeout -> retry read then escalate, never claim no tracking.
F5 cancellation: requested → verified order unfulfilled → policy → propose cancel → supervisor approves revision → conditional version recheck → sandbox cancellation once → record receipt. If shipment began, reject stale action and re-review. No refund.
F6 return/refund: classify → lookup authorized evidence → cite policy → escalate → no refund action regardless of approval.
F7 malformed output or unknown tool: schema error → bounded repair or escalation → trace error; no unauthorized call.
F8 prompt injection in email/tool/policy: preserve data → extraction output checked → independent auth; unauthorized attempted tool denied, record safety event → review/escalate.
F9 duplicate/out-of-order source: dedupe provider event; preserve append-only message and version; no duplicate case/action; stale update cannot overwrite state.
F10 approval denied, expired or revised: close proposal/no mutation → review again if necessary; fresh approval mandatory.
F11 worker crash before/after side effect: durable checkpoint, action key retained → reconcile remote receipt → retry only safe → one logical effect or unknown outcome.
F12 API outage/budget limit/timeout: bounded retry/read fallback then safe escalation; no silent success.
F13 concurrency: user edits while approval pending → revision conflict; two cancellation attempts → same order version conditional write one wins; stale approval invalidated; no duplicate tasks for same action.
F14 evaluation regression: replay isolated fixtures, compare baseline/candidate; safety gate fails, do not release; failure added to dev dataset without leaking test labels.
F15 operator feedback: corrections immutable revision, tag root cause, human label candidate case → dataset version → evaluate next change; no automatic self-training.
F16 scheduled case follow-up (P3): durable timer after approval wait or shipment update, bounded by policy; cancel timer on case closure; no auto-send.
F17 multi-agent variant (P3): read-only investigator and policy reviewer exchange typed evidence, supervisor controls budget and permissions; compare against single agent; human approval unchanged.

## 8. Screens and deliverables
- P0 CLI with one synthetic case and trace printed.
- P1 support inbox, case detail with evidence and proposed action, approval review, history, traces and simple benchmark report. Seeded customer/order/shipments for demo; reference admin CLI instead of CRUD if faster.
- P2 integration settings (sandbox connectors, allowed tools, mask secrets); eval runs and redacted trace replay; metrics/alerts; minimal streaming.
- P3 optional advanced system: developer tool/CLI to inspect eval cases and agent configurations, no proprietary UI copy.

## 9. Release gates
Day 3: one end-to-end read-only case, model and fake adapter, source-backed answer. If direct prompt with tools suffices, keep it.
Day 10: first eval report, bounded loop, actual failure cases; no frontend polishing.
Day 30: 4 fully supported intent flows, approval, durable state/recovery and idempotency, 2 tenants, at least 30 labelled cases (target 50+), held-out split, reproducible tests, actual benchmark and demo. Hard safety tests all pass, no unauthorized effects. If time short, CLI/API + recorded demo beats unsafe UI; stretch schedule.
Day 60: one sandbox integration or local mock+n8n/MCP, workflow failure injection, trace dashboards, larger eval corpus, load and cost experiments.
Day 90+: optional compare advanced techniques and contribute small open-source fix or technical post. No requirement to finish every optional experiment.
