# Embedded vs. Distributed AI Agents — Evaluation Rubric

> **Purpose:** Concise, citation-backed architectural rubric distilled from the five documents in [`research/sources/`](./sources/). Every evaluation focuses strictly on **where the agent loop should be placed** (**Embedded** vs. **Distributed**) from a software architecture and engineering productivity perspective. Enterprise governance platforms and organizational mandates are explicitly **out of scope** for deciding placement (second-order priority vs. architecture and productivity). MCP servers are analyzed to understand the **exposed tool surface** available to each agent loop, **not** to decide where MCP servers themselves should be hosted.

**Citation Keys:** `[S1]` = `architecting-enterprise-ai-agents.md` · `[S2]` = `embedded-vs-distributed-ai-agents-2.md` · `[S3]` = `embedded-vs-distributed-ai-agents-architecture-analysis.md` · `[S4]` = `embedded-vs-distributed-ai-agents-in-enterprise-domain-systems.md` · `[S5]` = `embedded-vs-distributed-ai-agents.md`

---

## 1. Core Architectural Principles

1. **Logical boundary ≠ deployment boundary:** A DDD Bounded Context is a semantic boundary, not a mandatory microservice. Moving an agent onto a separate runtime does not create a new bounded context, and embedding an agent does not justify bypassing domain application services `[S2][S3][S4]`.
2. **Orchestration ≠ model inference:** Foundation model inference is remote in almost every enterprise design. The real architectural decision is whether the **agent loop** and **domain tools** share a process and transaction boundary `[S1][S2][S3][S4]`.
3. **Single remote agent ≠ multi-agent decomposition:** Hosting one agent remotely adds a network hop; decomposing into multiple cooperating agents adds coordination failure modes (MAST: 14 failure modes across 1,642 traces; Anthropic: ~15× token usage vs. chat, ~4× for single agents). For enterprise writes, prefer a single writer inside the bounded context `[S1][S4]`.
4. **Distribution is a trade-off, not a maturity level:** Per Fowler's First Law (*"don't distribute your objects"*), Waldo et al. (1994), and the Fallacies of Distributed Computing, every new network boundary adds irreducible latency, partial failure, memory separation, and concurrency complexity `[S1][S2][S3][S4][S5]`.
5. **Architecture quantum test:** If an agent calls domain tools synchronously and must change whenever domain semantics change, it belongs to the same architecture quantum regardless of the deployment diagram. Splitting it produces a *distributed monolith* `[S4]`.
6. **End-to-end responsibility:** Transport auth, gateways, and external policies provide defense in depth, but only the domain owning the aggregate invariants can enforce business-level correctness (Saltzer, Reed & Clark) `[S2][S4]`.
7. **Standardize outcomes, not topology:** Standardize security controls, telemetry, evaluation, and interfaces across teams—not mandatory relocation of every agent loop `[S1][S2][S4]`.

---

## 2. Four Placement Dimensions (Focus: Agent Loop)

Never evaluate "deploying an agent" as a single undifferentiated choice. Separate the four technical dimensions `[S1][S4]`—our verdict decides **Dimension 1 (Agent Loop placement)**:

| Dimension | Embedded (In-Process) | Distributed (Dedicated Runtime) | Architecturally Decisive? |
| --- | --- | --- | --- |
| **1. Agent Loop** (`plan → act → observe`) | Runs inside the owning domain process (e.g., Strands Agents, Spring AI, LangGraph) or an intra-context worker pool | Runs in an isolated runtime (e.g., AgentCore Runtime microVM, separate agent service) | **Primary focus** — governs call path, blast radius, productivity, and scaling unit |
| **2. Model Inference** | Remote LLM API / managed gateway | Remote LLM API / managed gateway | **No** — remote in nearly all designs |
| **3. Tools / Domain Logic** | In-process calls to strongly typed application services & Aggregates (via `AgentToolPort`) | Remote calls (MCP / HTTP / RPC) back into domain APIs | **Yes** — determines local ACID vs. partial failure |
| **4. State & Memory** | Local domain DB (shared transaction for business state) or local store | Separate managed memory / session store (separate consistency domain) | **Yes** — creates dual-write & consistency trade-offs |

> **Scope boundary — Governance out of scope:** Enterprise governance planes (centralized policy, identity hubs, fleet registries, compliance mandates) are **out of scope for placement decisions** in this rubric. They are orthogonal, second-order concerns relative to software architecture and engineering productivity, and can be layered onto *either* topology `[S1][S4]`.
>
> **Intermediate option:** A **domain-owned worker** (separate process/deployment inside the *same* bounded context, typically queue-driven) isolates CPU/thread contention and long waits without introducing a new business domain or platform ownership boundary `[S2][S4]`.

---

## 3. Agent-Loop Verdict Criteria & Migration Verdicts

### 3.1 Target Agent-Loop Verdicts

| Verdict | Definition | When to Recommend |
| --- | --- | --- |
| **Embedded** | Agent loop, domain tools, and authoritative business state live in the owning domain's process/deployment (or intra-context async worker). Model inference remains remote. | **Default** when Gates 2–7 below are **No** `[S1][S2][S3][S4][S5]`. Single bounded context, trusted domain tools, low-latency/high-frequency tool calls, transactional writes, team owns both domain and agent. *(If Gate 1 triggers for untrusted code/browser execution, keep the agent loop **Embedded** and note isolating only the untrusted sandbox remotely.)* |
| **Distributed** | Agent loop runs in a separately deployed, managed, or isolated runtime (e.g., dedicated microservice or microVM platform), reaching domains exclusively via versioned network/MCP contracts. | **Only when ≥1 testable gate (2–7) below is Yes** for the *agent loop itself* `[S1][S3][S4][S5]`: hardware tenant isolation, multi-hour/bursty sessions incompatible with host, cross-context orchestration (≥2 bounded contexts, no single owner), incompatible legacy host, extreme divergent scaling (≥10×), or separate accountable team with stable contract. |

### 3.2 Ordered Gating Sequence (Apply First-Match to Isolate *What* Moves)

Answer Gates 1–7 in order. The first **Yes** backed by concrete evidence justifies distributing **that specific concern only** `[S1][S3][S4]`:

1. **Untrusted / generated code or hostile active content?** → Keep the **agent loop Embedded**, and note an **architectural sandbox split** (isolate *only* the untrusted code/browser sandbox remotely) unless another gate (2–7) triggers `[S1][S4]`.
2. **Hard multi-tenant / per-session hardware isolation required** that the host cannot provide? → **Distributed** agent loop (e.g., microVMs with pinned user identity) `[S1][S3][S4][S5]`.
3. **Sessions exceed host request/worker model** (minutes–hours, long HITL pauses, thread-pool starvation)? → **Distributed** agent loop, or intra-context async worker with checkpointing if host allows `[S1][S2][S4]`.
4. **Acts across ≥2 bounded contexts with no natural single owner?** → **Distributed** agent loop as its own bounded context / process manager, integrating via published language & ACLs `[S1][S3][S4][S5]`.
5. **Agent load ≥10× or radically differently shaped from domain load** (and a local worker pool cannot absorb it)? → **Distributed** agent loop `[S2][S3][S4]`.
6. **Legacy / polyglot domain host** (mainframe, COBOL, packaged ERP) cannot run the agent stack? → **Distributed** agent loop behind an ACL façade over a stable domain API `[S1][S4]`.
7. **Separate team is genuinely accountable** for agent behavior/lifecycle with a stable contract (Conway-aligned)? → **Distributed** agent loop `[S2][S3][S4]`.

*(Note: Enterprise governance or platform mandates are intentionally excluded from this gating sequence—they do not override architectural or productivity placement verdicts.)*

### 3.3 Current-vs-Recommended Migration Verdicts (For Existing Agents)

| Migration Verdict | Trigger Condition | Action & Key Guardrail |
| --- | --- | --- |
| **Keep** | Current agent-loop placement matches the gating result, has no critical anti-patterns, and meets latency/availability/security budgets. | Maintain existing boundaries; address any local observability, testing, or tool-granularity gaps. |
| **Migrate to Embedded** | Existing distributed agent loop serves a single bounded context, makes chatty fine-grained domain calls, suffers lockstep releases ("distributed monolith"), or lacks any Yes on Gates 2–7. | Move agent loop inside the domain behind a hexagonal `AgentToolPort`; remove unnecessary network hops and redundant proxy shims `[S4][S5]`. |
| **Migrate to Distributed** | Existing embedded agent loop hits a hard Yes on Gates 2–7 (e.g., thread starvation from long sessions, cross-tenant exposure, incompatible host, or multi-context sprawl). | Extract behind versioned intent-based commands (never CRUD), add idempotency keys + transactional outbox + domain re-authorization, pin user-to-session binding, and establish SLO budgets `[S2][S4][S5]`. |

---

## 4. Eight-Attribute Evaluation Matrix

Evaluate every agent and candidate agent across **all 8 core quality attributes**. Note whether evidence is directly observed in the repo, inferred from configuration, or missing (flag as an open verification item).

### 4.1 Security & Isolation `[S1][S2][S3][S4][S5]`

- **Evidence to look for:** Auth/IAM/OIDC config, secret handling, static M2M tokens, tool parameter validation, `eval`/exec/subprocess/browser usage, tenant ID propagation, session-to-user binding, Cedar/OPA/Guardrails policies, raw SQL/DB connections exposed as tools.
- **Embedded:**
  - **`+`** Fewer network hops, endpoints, and credentials in transit; smaller attack surface; native access to domain authorization & invariants `[S2][S4]`.
  - **`-`** Blast radius equals host process; prompt injection can exploit inherited host privileges (*confused deputy*); unsafe for untrusted code execution `[S1][S2][S4][S5]`.
- **Distributed:**
  - **`+`** Hardware-isolated microVM per session (sanitized on teardown); deterministic external policy (Cedar/OPA) outside agent code; per-agent workload identity & 3LO OAuth delegation; protects against OWASP ASI05 (code execution) and aids ASI02/ASI03 `[S1][S4][S5]`.
  - **`-`** More trust boundaries, endpoints, and delegated credentials in transit; session cross-talk if V1/Instances lack backend user-to-session binding; single-auth rigidity on some runtimes (IAM SigV4 *or* JWT, not both); increases OWASP ASI07/ASI08 exposure `[S2][S4][S5]`.
- **Red flags:** System prompt used as the sole access control; generic CRUD/SQL tools; static M2M secrets bypassing 3LO user delegation; untrusted code running in the domain host; missing backend session-to-user binding `[S4][S5]`.

### 4.2 Performance & Latency `[S1][S2][S3][S4][S5]`

- **Evidence to look for:** Tool-call count per task (*k*), sequential vs. parallel tool calls, cold-start/container image size, synchronous vs. async APIs, Gateway/interceptor chains, LLM streaming setup, DB transactions spanning LLM calls.
- **Embedded:**
  - **`+`** In-process tool calls (~µs to low ms); zero serialization, proxy, or microVM cold-start tax; only model inference crosses the network `[S1][S3][S4][S5]`.
  - **`-`** Long-running LLM or tool calls can contend for host CPU/thread pools, indirectly slowing deterministic domain traffic if not async/isolated `[S2][S3][S4]`.
- **Distributed:**
  - **`+`** Isolated compute prevents noisy-neighbor contention; pre-warmed pools/snapshots mitigate cold starts (~250 ms avg warm vs. ~2.9 s cold, vendor-reported; ~1.9 s P75 on V2 vs. ~29.7 s V1) `[S4][S5]`.
  - **`-`** Adds invocation hop + *k* callback round trips (Gateway + Identity + Policy + domain API). *Illustrative FNOL (6 tools, 4 model calls):* ~6.0 s embedded vs. ~6.7–10.5 s distributed (**+10% to +75%**); community tests show ~0.08–0.36 s per MCP/Gateway hop (up to ~1 s with managed per-call auth) `[S1][S2][S4]`.
- **Red flags:** >10 fine-grained network tool calls per task; synchronous multi-agent A2A chains (10 hops ≈ ~30 s); holding a DB transaction open across an LLM call `[S2][S4][S5]`.

### 4.3 Reliability & Fault Tolerance `[S1][S2][S3][S4][S5]`

- **Evidence to look for:** DB transaction boundaries, idempotency keys, transactional outbox, saga/compensation logic, timeouts/retries with backoff & jitter, circuit breakers, dead-letter queues, manual/human fallback paths, session timeout handling, checkpointing.
- **Embedded:**
  - **`+`** Local ACID transactions across domain writes + outbox; no agent↔domain network partition or unknown-outcome timeouts; fewer serial dependencies (*illustrative:* 99.95% domain × 99.9% model ≈ **99.85%**, ~65 min/mo downtime) `[S1][S4]`.
  - **`-`** Shared fate with host: agent memory leak, infinite loop, or dependency spike can degrade core domain traffic unless isolated in an async worker/bulkhead `[S2][S3][S5]`.
- **Distributed:**
  - **`+`** Blast-radius isolation (cell/microVM failures don't crash core domain); Gateway model fallback on throttling; managed runtime availability `[S2][S3][S5]`.
  - **`-`** Adds Runtime, Gateway, Identity, and Policy to the critical path (*illustrative:* adding four 99.95% deps drops 99.85% → **99.65%**, ~151 min/mo, **~90 extra min/mo** downtime per Google's extra-9 rule). Timeouts create ambiguous outcomes; microVM idle/max caps (15 min / 8 h) wipe unpersisted state `[S1][S2][S4][S5]`.
- **Red flags:** Retrying mutating remote tool calls without idempotency keys; unpersisted session state facing 15-min idle timeouts; no manual fallback when Runtime/Gateway/model degrades; dual-writes between agent memory and domain DB `[S2][S4][S5]`.

### 4.4 Maintainability & Coupling (DDD / Bounded Contexts) `[S1][S2][S3][S4][S5]`

- **Evidence to look for:** Repo/module ownership boundaries, Ubiquitous Language consistency, shared DTOs/schemas between agent and domain, prompt templates encoding business rules, cross-repo PR frequency, contract/schema tests, tool count & granularity, unit/in-memory test coverage.
- **Embedded:**
  - **`+`** Single codebase, single deploy, compile-time contract checks, shared Ubiquitous Language; domain refactors update tools atomically; fast in-process unit/integration tests with fakes `[S2][S3][S4][S5]`.
  - **`-`** Risk of tight coupling to domain internals if agents bypass application services; agent changes compete for domain team attention and trigger domain redeploys `[S2][S3][S4]`.
- **Distributed:**
  - **`+`** Clear deployment/upgrade lifecycle when contracts are stable and teams differ; Gateway collapses **M × N → M + N** tool integrations across multiple agents and teams `[S2][S3][S5]`.
  - **`-`** Temporal, semantic, deployment, and operational coupling persist; prompts become fragile unversioned APIs; semantic friction across agent hops; requires consumer-driven contract tests, versioned schemas, and heavy OAuth/Gateway/snapshot test harnesses `[S1][S2][S4][S5]`.
- **Red flags:** *Distributed monolith* (agent + domain release in lockstep over synchronous HTTP/MCP); *anemic domain* (business invariants inside prompts, CRUD tools exposed); *prompt-as-unversioned-API*; cross-repo DTO sharing `[S2][S4][S5]`.

### 4.5 Portability & Vendor Lock-in `[S2][S4][S5]`

- **Evidence to look for:** Agent SDK abstractions (e.g., Strands, Spring AI, LangGraph vs. proprietary runtime APIs), hexagonal ports around tools/memory/inference, vendor-specific auth/policy/VPC constraints, regional availability (`eu-north-1`/EU profiles), `platformVersion` pinning, proprietary snapshot/memory formats.
- **Embedded:**
  - **`+`** Open-source, framework-agnostic SDKs + standard OpenTelemetry GenAI spans keep code portable across clouds, containers, Lambda, or on-prem; no proprietary runtime lifecycle lock-in `[S4][S5]`.
  - **`-`** Can still lock into a specific model API or provider SDK if inference/policy calls lack adapter interfaces `[S2][S4]`.
- **Distributed:**
  - **`+`** Open protocols (MCP, A2A) standardize tool and agent-to-agent interfaces, easing integration with heterogeneous external tools `[S3][S4]`.
  - **`-`** High platform lock-in to proprietary Runtime APIs, V1→V2 migration behavior changes, snapshot initialization quirks, single-auth constraints, IAM vs. Cognito DCR rewrites, regional feature gaps, and HTTPS/VPC Lambda-shimming requirements `[S4][S5]`.
- **Red flags:** Direct coupling of domain code to proprietary runtime SDKs without a port; hard-coded single-vendor memory as the source of truth; unpinned `platformVersion`; regional dependency missing in target residency Region `[S4][S5]`.

### 4.6 Scalability & Resource Profile `[S1][S2][S3][S4][S5]`

- **Evidence to look for:** Expected peak concurrency, burstiness/spikiness vs. core domain traffic, session duration (seconds vs. minutes vs. hours/days), memory/CPU footprint, streaming I/O wait time, thread-pool/connection-pool configuration, platform quotas (e.g., 2,500 active EU sessions, 25 new sessions/s).
- **Embedded:**
  - **`+`** Zero extra runtime infrastructure for low-to-moderate synchronous workloads; can scale independently via an intra-context worker pool without cross-domain distribution `[S2][S4][S5]`.
  - **`-`** Couples agent scaling to host service; long-lived streaming LLM waits tie up JVM/app threads and DB connections, forcing over-provisioning of stateful domain hosts `[S2][S3][S4][S5]`.
- **Distributed:**
  - **`+`** Scales independently and to zero during I/O wait (active-CPU billing); supports multi-hour/multi-day sessions (8 h microVMs, 14 d Instances) and thousands of isolated sessions `[S1][S4][S5]`.
  - **`-`** New quota ceilings and bottlenecks (new-session TPS, active session caps, Gateway TPS, warm-pool sizing to prevent burst tail spikes); shared domain APIs and model quotas still bottleneck `[S2][S4][S5]`.
- **Red flags:** Multi-hour sessions blocking synchronous web-server threads; unexamined platform quota caps under burst load; over-provisioning a stateful domain cluster solely to hold idle LLM streams `[S4][S5]`.

### 4.7 Operability & Observability `[S1][S2][S3][S4][S5]`

- **Evidence to look for:** OpenTelemetry GenAI semantic conventions (`invoke_agent`, `chat`, `execute_tool`, `gen_ai.client.token.usage`), trace-context propagation across async/MCP/3LO boundaries, PII redaction in `gen_ai.input.messages`, evaluation pipelines (online + dataset-based), shadow/log-only policy rollout, alerting/runbooks, team maturity.
- **Embedded:**
  - **`+`** Single unified trace links HTTP request → `invoke_agent` (`INTERNAL`) → `chat` → `execute_tool` → DB transaction; simpler causal debugging, single rollout/rollback, reuse of existing alarms & incident process `[S2][S4][S5]`.
  - **`-`** Requires self-instrumenting OTel GenAI spans and evaluation pipelines; lacks automatic per-session log isolation unless explicitly configured `[S3][S4]`.
- **Distributed:**
  - **`+`** Managed fleet-wide observability (unified log groups, OAM cross-account sinks, CloudTrail audit, per-principal cost attribution) and built-in online/dataset Evaluations `[S3][S4][S5]`.
  - **`-`** Traces fragment across Runtime, Gateway, interceptors, and remote targets (requiring strict baggage propagation); heavier incident coordination across teams; structural HTTP 200 spans miss semantic loops or jailbreaks without separate turn evaluation `[S2][S3][S4][S5]`.
- **Red flags:** No semantic turn evaluation (relying only on HTTP 200 spans); raw PII logged in prompt/span attributes; no shadow/log-only mode before enforcing new policies; no correlation IDs linking user → agent run → command ID → committed outcome `[S2][S4][S5]`.

### 4.8 Cost & Engineering Overhead `[S1][S2][S3][S4][S5]`

- **Evidence to look for:** Token volume & multi-agent hop count, platform compute/warm-pool floor, Gateway/Policy/Memory/CloudWatch ingestion meters, multi-account setup, CI/CD pipelines, Lambda/proxy shims, teardown scripts, cross-team coordination overhead.
- **Embedded:**
  - **`+`** Runs on already-provisioned host compute with zero per-call platform meters; minimal operational footprint; no multi-account platform fleet to maintain `[S2][S4][S5]`.
  - **`-`** Incremental host capacity, headroom, and internal effort to wire governance libraries, observability, and evaluation pipelines `[S2][S4]`.
- **Distributed:**
  - **`+`** Reduces runtime substrate maintenance; pay-per-active-CPU scaling benefits spiky/idle workloads; eliminates rebuilding central governance primitives across many teams `[S2][S3][S4][S5]`.
  - **`-`** Direct platform meters are usually small (*illustrative FNOL, 100k claims/mo:* ~$420/mo for V2 Runtime + Gateway + Policy vs. far higher token spend), **but** warm pools, CloudWatch ingestion, multi-account blueprints (4 account layers), ordered teardown, extra proxy shims, and cross-team coordination dominate TCO; multi-agent hops add up to **15× token inflation** `[S1][S4][S5]`.
- **Red flags:** Evaluating platform cost only by meter pricing while ignoring engineering/coordination/latency overhead; spinning up multi-agent swarms without token budgets; building Lambda wrappers solely to satisfy Gateway HTTPS/VPC restrictions `[S4][S5]`.

---

## 5. MCP Servers & Exposed Tool-Surface Analysis

MCP server inspection exists to understand **what business-logic surface is exposed to the agent loop**—not to decide where MCP servers themselves should be hosted. Classify each discovered MCP server or tool adapter along **four surface axes** to understand how the agent interacts with domain logic:

| Axis | Classification | What It Tells Us About Agent-Loop Placement |
| --- | --- | --- |
| **Transport** | **Local `stdio`** | Co-located subprocess; minimal network latency, inherits local host trust boundary. |
| | **Remote `HTTP/SSE` (or WebSocket/AG-UI)** | True network boundary. Exposes the agent loop to Fallacies of Distributed Computing: auth, TLS, timeouts, retries, idempotency, trace propagation, and availability budgeting `[S3][S4][S5]`. |
| **Domain Scope** | **Single bounded context (domain-internal)** | Strong signal that an agent loop calling this surface belongs **Embedded** in that owning domain (avoiding an artificial network seam) `[S4][S5]`. |
| | **Cross-domain (spans ≥2 bounded contexts)** | Signal to check Gate 4: if the agent loop genuinely orchestrates multiple bounded contexts with no single owner, **Distributed** loop placement may be justified `[S4][S5]`. |
| | **External SaaS / third-party** | External integration surface; the agent loop still defaults to **Embedded** in its owning domain unless another gate (2–7) triggers. |
| **Mutation Profile** | **Read-only** | Lower partial-failure risk; safe for bounded retries. Still validate tenant/user scope and staleness at commit time when findings inform later writes `[S2][S4]`. |
| | **Mutating business logic** | **High risk across a network boundary.** Strongly favors **Embedded** loop placement (local ACID transactions) unless Distributed safeguards (idempotency keys, optimistic locking, outbox, domain re-authorization) are enforced `[S2][S4]`. |
| **Granularity** | **Coarse-grained intent command** (e.g., `ProposeReserve`, `ApproveGlassClaim`) | **Good.** Encapsulates Aggregate invariants and keeps tool-call count low (`≤10` calls/task) `[S4][S5]`. |
| | **Generic CRUD / raw DB** (e.g., `UpdateClaimStatus`, `SetReserve`, SQL exec) | **Critical anti-pattern.** Leaks persistence internals, invites hallucinated/destructive actions, and forces business rules into prompts `[S1][S4][S5]`. |

### In-Process Embeddability Assumption & Disclaimer (Existing Distributed Agents)

When an existing distributed agent connects to the main system through one or more MCP servers, classify each MCP server's **In-Process Embeddability** into one of three states:

| Classification | Criteria | Effect on Evaluation & Report |
| --- | --- | --- |
| **Verified in-process** | Source code in the inspected repositories directly confirms the MCP server wraps internal domain services/aggregates that can be invoked in-process (same stack/runtime or hexagonal `AgentToolPort`). | Normal evaluation; no embeddability disclaimer required. |
| **Assumed embeddable (unverified)** | The MCP server is **obviously domain-related** (belongs to the same system or organization—whether its source repo is in `repos.yaml` or only referenced via config/URL/tool names), **but** the inspected repositories do not fully prove its backing domain logic can be called in-process as embedded tools. | Reviewer **may assume** the MCP surface could be exposed in-process as embedded tools when evaluating an **Embedded** (`Migrate to Embedded`) agent-loop verdict, **subject to three mandatory rules** below. |
| **External egress (not embeddable)** | Third-party SaaS or external-org MCP server (e.g., GitHub, Slack, Jira, external vendor APIs). | **Never** assume in-process embeddability; treat as an external API/MCP dependency. |

**Mandatory rules whenever `Assumed embeddable (unverified)` underpins an Embedded verdict:**
1. **Confidence cap:** Cap the affected agent's Confidence at **`Medium`** (never `High`) until in-process accessibility is verified in code or with the owning team.
2. **Mandatory pre-migration verification item:** Include `"Verify MCP backing logic can be called in-process via AgentToolPort"` in the agent's pre-migration verification checklist.
3. **Report disclaimer (3 locations):**
   - **Section 1 (Executive Summary):** Mark Confidence with a footnote (e.g., `Medium*`) explaining that the verdict assumes domain-related MCP servers can be exposed as in-process tools.
   - **Section 3 (MCP Exposed Surfaces):** Show `Assumed embeddable (unverified)` in the `In-Process Embeddability` column and include a short disclaimer callout stating that it was not possible to fully determine from the inspected repositories whether those MCP surfaces could be exposed in-process as embedded tools.
   - **Section 4 (Per-Agent Deep Dive):** Include a brief disclaimer callout under Verdict / Migration Guidance noting the unverified in-process MCP assumption alongside the mandatory `AgentToolPort` verification step.

---

## 6. ADR & Reversibility Checklist

Whenever **Distributed** is chosen for an agent loop (or when migrating an existing agent), record an ADR covering these items and keep the decision reversible `[S2][S4]`:

### Reversibility Seams (Mandatory for Mandated Distribution)
- [ ] **Hexagonal port (`AgentToolPort`):** Agent loop depends on a port interface with swappable adapters (`in-process` vs. `Gateway/MCP`) so moving between Embedded and Distributed requires no domain rewrite `[S1][S4]`.
- [ ] **Domain commands, never CRUD:** Tools invoke intent-based application services; aggregate invariants remain in deterministic domain code `[S1][S4][S5]`.
- [ ] **Authoritative state stays in domain DB:** External agent memory stores conversational context only, never authoritative business records `[S4]`.
- [ ] **Portable policy & telemetry:** Use policy-as-code (e.g., Cedar) evaluable in-process or at Gateway, and OpenTelemetry GenAI semantic conventions identical in both topologies `[S4][S5]`.
- [ ] **Exit criteria:** Define measurable rollback/extraction triggers (e.g., *"revert to embedded if p95 task latency exceeds X ms, or if >N quarterly incidents stem from agent↔domain partial failure"*) `[S4]`.

### Technical & Operational Safeguards (Automated Fitness Functions in CI/CD)
- [ ] **Idempotency & outbox:** Contract test enforces an idempotency key on every mutating remote tool; transactional outbox publishes domain events; sagas/reconciliation handle multi-step or unknown outcomes `[S1][S2][S4]`.
- [ ] **Latency & availability budgets:** Tool calls per task ≤ budget (target `≤10`); p95 added overhead per tool hop ≤ budget; synthetic probes monitor composite dependency availability `[S2][S4]`.
- [ ] **Session hygiene & snapshot safety:** Server-generated session IDs (≥33 chars), user-identity pinning verified by automated cross-user rejection test, per-user session caps, and per-session init of secrets/seeds/connections (avoid snapshot sharing) `[S4][S5]`.
- [ ] **Domain re-authorization:** Every mutating command re-authorizes caller/agent identity and expected entity version inside the domain (Gateway policy is defense in depth only) `[S2][S4]`.
- [ ] **Safe rollout & fallback:** Shadow/log-only mode before enforcing new policies; eval regression gate on prompt/model changes; pinned `platformVersion` & canary endpoints; circuit breaker + manual human fallback `[S2][S4][S5]`.

### 10-Point ADR Acceptance Checklist `[S2]`
1. Named owner & bounded context · 2. Quality-attribute scenarios with measurable thresholds · 3. Alternatives evaluated (including Embedded and Hybrid) · 4. Threat model & domain authorization design · 5. Failure & recovery semantics (idempotency, outbox, sagas, fallback) · 6. Contract & versioning plan · 7. End-to-end SLO & cost model (tokens + platform + ops) · 8. Test, evaluation & telemetry plan · 9. Rollback/extraction strategy & exit criteria · 10. Review trigger & decision owner.

---

## 7. Weighted Scoring Quick Reference

When multiple feasible topologies pass **hard requirements** (Step 1: never let a high score override a failed hard requirement such as tenant isolation or residency), score each feasible option `1–5` with team-defined weights summing to `100` `[S2]`:

```text
Total Score = Σ (attribute_weight × evidence_score_1_to_5) / 100
```

Prototype the **least complex feasible option** (usually Embedded or Hybrid) alongside the leading alternative; measure p50/p95/p99 latency, task success, error rates, change lead time, and cost per successful task under realistic concurrency and injected faults `[S2]`.

---

## 8. Anti-Patterns & Red Flags Summary

| Anti-Pattern | Signal in Codebase / Architecture | Primary Harm |
| --- | --- | --- |
| **Distributed monolith** | Agent + domain deploy in lockstep, share DTOs, synchronous calls `[S2][S4][S5]` | Microservice Premium with zero autonomy |
| **Anemic domain / CRUD tools** | Tools like `UpdateStatus`/`SetReserve`/`exec_sql`; rules in prompts `[S1][S4][S5]` | Invariants escape aggregate; destructive hallucinations |
| **Prompt-as-unversioned-API** | Downstream parsers/agents depend on free-form LLM output phrasing `[S1][S5]` | Silent contract breakage on prompt/model updates |
| **Semantic friction & token inflation** | Multi-hop agent chains summarizing state in natural language `[S1][S4][S5]` | Information loss; ~15× tokens; compounding latency |
| **Chatty network agent** | >10 fine-grained remote tool calls per task `[S4]` | Violates Fowler's First Law; seconds of tax per task |
| **Partial failure on writes** | Mutating remote tool calls without idempotency keys or outbox `[S1][S2][S4]` | Duplicate side effects & silent state divergence |
| **Dual source of truth** | Business state mirrored in agent memory and treated as authoritative `[S4]` | Stale reads & conflicting decisions |
| **Governance-by-relocation** | Moving the loop to a central runtime solely for audit/policy/telemetry `[S1][S4]` | Unnecessary latency & availability loss |
| **Multi-agent by default** | Multiple agents writing to the same aggregate `[S1][S4]` | MAST failures (14 modes), step repetition, misalignment |
| **Static M2M secret fallback** | Skipping 3LO/user delegation due to OAuth DCR friction `[S5]` | Reintroduces confused-deputy vulnerability |
| **Mandate / resume-driven split** | Justification is "cloud-native" or "strategic platform" with no QA scenario `[S2][S3][S4]` | Pure accidental complexity |

---

## 9. Source Traceability Table

| Rubric Section | Primary Source Citations |
| --- | --- |
| §1 Core Architectural Principles | `[S1]` pp. 2–5, 10, 15 · `[S2]` pp. 3–4, 11 · `[S3]` pp. 3–5 · `[S4]` pp. 1–3, 6–8 · `[S5]` pp. 1–2 |
| §2 Placement Dimensions + Separable Governance | `[S1]` pp. 4, 13 · `[S2]` p. 3 (domain-owned worker) · `[S4]` pp. 2–3, 6 (Table §1, component independence) |
| §3 3-Way Verdict Criteria, Gates & Migration Verdicts | `[S1]` pp. 11–12 · `[S2]` pp. 10–11 · `[S3]` pp. 4–5, 8–9 · `[S4]` pp. 14–16 (Gates 1–8 & Decision Table) · `[S5]` pp. 8–10 |
| §4.1 Security & Isolation | `[S1]` pp. 5–6, 11 · `[S2]` p. 5 · `[S3]` pp. 5, 7 · `[S4]` pp. 4, 8, 13–14 (OWASP ASI02–08, V2 pinning) · `[S5]` pp. 3–4, 6–8 (3LO, `-32042`, single-auth) |
| §4.2 Performance & Latency | `[S1]` p. 7 (FNOL +71%/75%) · `[S2]` p. 5 (1+*k* formula) · `[S3]` p. 5 · `[S4]` pp. 5, 8–9, 11–12 (V2 P75, community hops) · `[S5]` pp. 4–5, 7 (warm vs. cold) |
| §4.3 Reliability & Fault Tolerance | `[S1]` pp. 8–9 (99.85% → 99.65%) · `[S2]` pp. 5, 7 · `[S3]` pp. 5, 7 · `[S4]` pp. 9, 12–14 (extra-9 rule, failure table) · `[S5]` pp. 5, 7–8 (15-min/8-h caps) |
| §4.4 Maintainability & Coupling | `[S1]` pp. 3, 10 · `[S2]` p. 6 · `[S3]` pp. 5–6 · `[S4]` pp. 9–10, 16–17 · `[S5]` pp. 2, 5–7 (M×N → M+N, test harnesses) |
| §4.5 Portability & Vendor Lock-in | `[S2]` p. 8 · `[S4]` pp. 5–6, 14, 18 (Stockholm/EU residency, `platformVersion`) · `[S5]` pp. 2–4, 8 (Strands/Spring AI, IAM vs. Cognito, VPC shims) |
| §4.6 Scalability & Resource Profile | `[S1]` pp. 6, 11 · `[S2]` p. 5 · `[S3]` p. 6 · `[S4]` pp. 4–5, 9, 14 (quotas, 8 h / 14 d) · `[S5]` pp. 5, 7 (scale-to-zero active CPU) |
| §4.7 Operability & Observability | `[S1]` p. 14 · `[S2]` p. 6 · `[S3]` p. 6 · `[S4]` pp. 6, 10, 14, 17–18 (ADOT, Evaluations) · `[S5]` pp. 2, 6–7 (OTel GenAI spans, Weaver, shadow policy) |
| §4.8 Cost & Engineering Overhead | `[S1]` pp. 3, 10 · `[S2]` pp. 6, 8 · `[S3]` p. 6 · `[S4]` pp. 2, 5–6, 10, 12 (FNOL ~$420/mo, 15× tokens, Segment/Prime Video) · `[S5]` pp. 5, 7–8 (4-account blueprint, teardown) |
| §5 MCP Server & Tool-Surface Heuristics | `[S1]` pp. 5, 13–14 · `[S2]` pp. 7–9 · `[S3]` pp. 3, 6–7 · `[S4]` pp. 5, 9–12, 16–17 · `[S5]` pp. 2–3, 5, 8–9 |
| §6 ADR & Reversibility Checklist | `[S1]` p. 14 (`AgentToolPort`) · `[S2]` p. 11 (10-point ADR) · `[S4]` pp. 17–18 (reversibility seams, fitness functions, safeguards) · `[S5]` pp. 6–8 |
| §7 Weighted Scoring Quick Reference | `[S2]` p. 10 (Step 3 weighted analysis) |
| §8 Anti-Patterns & Red Flags Summary | `[S1]` pp. 3, 10 · `[S2]` pp. 7, 11 · `[S3]` pp. 6–8 · `[S4]` pp. 16–17 · `[S5]` pp. 2, 8 |
