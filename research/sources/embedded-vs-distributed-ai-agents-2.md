---
source_file: "embedded_vs_distributed_ai_agents.pdf"
source_path: "temp/raw-research/embedded_vs_distributed_ai_agents_research/embedded_vs_distributed_ai_agents.pdf"
pages: 12
ocr_pages: 0
empty_pages: 0
chars: 21341
words: 2683
extracted_at: "2026-12-16T10:25:14Z"
extractor: "pymupdf4llm"
---

<!-- Page 1 -->

ENTERPRISE ARCHITECTURE / DECISION PAPER

# **Embedded versus distributed AI agents**

## **Choosing execution boundaries in enterprise domain systems**

Architecture trade-offs, distributed systems consequences, and AWS Bedrock AgentCore as a practical deployment option.

### **Executive conclusion**

Default to a domain-owned, embedded agent when its purpose, data, invariants, lifecycle and resource profile align with an existing domain system. Introduce a remote execution boundary when a specific requirement warrants it and the resulting benefits outweigh the additional system obligations. A managed runtime can reduce infrastructure work, but cannot abolish network failures, semantic coupling or domain accountability.

Standardize security outcomes, telemetry, evaluation and interfaces across the enterprise. Do not equate standardization with mandatory relocation of every agent.

> 16 December 2026 | Reference-based analysis | Technology-neutral recommendation

ENTERPRISE ARCHITECTURE  /  AI AGENT EXECUTION

1

<!-- Page 2 -->

## **Contents**

- 01   Scope and execution models   /   3

- 02   Architectural foundations   /   4

- 03   Quality attributes: runtime behavior   /   5

- 04   Quality attributes: engineering and operations   /   6

- 05   Failure modes and coupling   /   7

- 06   AWS Bedrock AgentCore comparison   /   8

- 07   Worked domain example   /   9

- 08   Decision framework   /   10

- 09   Governance and adoption   /   11

- 10   Sources and limitations   /   12

### **Reading guide**

Sections 1–2 establish the architectural baseline. Sections 3–6 compare trade-offs and the managed-runtime example. Sections 7–9 convert those findings into an actionable decision process. Section 10 provides clickable references.

Scope: logical and physical placement of agent orchestration, not the location of foundation-model inference. The analysis assumes an existing domain application with a coherent ownership boundary and a production delivery capability.

ENTERPRISE ARCHITECTURE  /  AI AGENT EXECUTION

2

<!-- Page 3 -->

## **01 / Scope and execution models**

An AI agent is application software that uses a model to select actions, invoke tools and iterate toward a goal. Its orchestration, prompt configuration, tool bindings and state are architectural components, not inherently separate services.

|**Topology**|**Execution and ownership**|
|---|---|
|Embedded|Agent loop runs in the existing domain process or deployment. Calls application services<br>via in-process interfaces; model inference may still be remote.|
|Domain-owned worker|Separate process/deployment within the same bounded context; often queue-driven.<br>Independent resource controls without creating a new business domain.|
|Distributed agent service|Agent executes behind a network contract, with independently managed deployment,<br>identity, capacity and lifecycle. May be domain-owned or platform-owned.|
|Hybrid|Keep orchestration/domain commands local; selectively consume remote model,<br>memory, sandbox, identity or gateway services.|

### **Logical boundary** ≠ **deployment boundary**

A bounded context is a semantic boundary. It can contain several deployment units, and a single deployment can host well-separated modules. Hosting a claims agent on AgentCore does not make claims a new bounded context. Conversely, an embedded agent does not justify bypassing domain APIs.

### **Comparison baseline**

Compare identical business functionality, model, tools, safety controls and workload. Embedded means no extra remote agent-runtime hop, not zero distributed dependencies. Distributed means a new process/network boundary, not necessarily a central team or a multi-agent system.

The relevant question is which component must be independent, and why. A local module, worker, managed primitive and complete remote runtime are different answers.

ENTERPRISE ARCHITECTURE  /  AI AGENT EXECUTION

3

<!-- Page 4 -->

## **02 / Architectural foundations**

### **Domain-driven design and cohesion**

Place domain-specific orchestration with the team that owns the business vocabulary, policy and invariants. Domain commands, authorization and aggregate consistency should remain authoritative within that domain. A remote agent should use explicit domain capabilities through a published contract, rather than duplicate business logic or access domain tables directly. [3][4]

### **Distribution is a trade-off, not a maturity level**

Fowler’s distributed-object guidance cautions against turning fine-grained local interactions into remote ones. Independent deployment, stronger boundaries and differentiated scaling can justify services, but they must repay the coordination and operational costs. [1][2][5]

### **Partial failure and consistency**

A network call may time out even when the recipient committed a change. Process-local exceptions do not have the same ambiguity as a lost remote acknowledgement. The CAP result concerns consistency and availability during network partitions in a replicated data system; it does not imply that every remote call must use eventual consistency. Nevertheless, multi-service workflows must explicitly define behavior when dependencies become unreachable.

### **End-to-end responsibility**

Transport authentication, retries and platform policy help but cannot prove a claim is eligible, an order remains cancellable or a payment is authorized. The domain must enforce the business-level end condition. A model-generated action is an untrusted proposal, not authority.

### **Conway’s law and organizational fit**

A central runtime platform can be a valuable enabling team. If each business change requires simultaneous approvals and releases from agent and domain teams, however, nominal independence has become organizational coupling. Choose boundaries that enable autonomous ownership rather than merely relocate code.

ENTERPRISE ARCHITECTURE  /  AI AGENT EXECUTION

4

<!-- Page 5 -->

## **03 / Quality attributes: runtime behavior**

|**Attribute**|**Embedded**|**Distributed**|
|---|---|---|
|Security|Fewer network endpoints and identity handoffs;<br>risk of inherited process privileges and shared<br>memory.|Separate identity and sandbox can reduce blast<br>radius; more trust boundaries, delegated<br>credentials, endpoints and data movement.|
|Performance|Less serialization and transport work;<br>competes with domain CPU, memory and<br>thread pools.|Independent resource sizing; additional<br>marshalling, connections, runtime startup and<br>possible gateway overhead.|
|Latency|Direct domain tool calls; model and existing<br>remote tools still dominate some workloads.|Adds runtime and callback hops; queueing and<br>cold paths affect tails. May improve latency<br>under contention.|
|Reliability|Fewer synchronous dependencies; agent crash<br>or exhaustion may affect host.|Fault isolation possible; remote timeout,<br>throttling, partition and dependency outage<br>become explicit concerns.|
|Scalability|Host scales as a unit unless worker pools or<br>quotas separate demand.|Agent concurrency and compute can scale<br>separately; shared domain APIs and model<br>quotas may remain bottlenecks.|

### **Quantifying the incremental cost**

For a sequential agent loop with k domain tool calls, remote placement adds approximately one invocation round trip plus k callback round trips, serialization and extra queue/startup time, relative to local tools. With 5 callbacks, 20 ms illustrative round-trip overhead each, the incremental transport component is 120 ms including initial invocation. This is not an AWS benchmark. Parallel calls change the critical path. Tail latency must be measured end-to-end. [6]

Illustration: two independent mandatory components each at 99.9% availability yield 99.8001% joint availability. Common dependencies, fallback, redundancy and correlated outages invalidate a simple product model; the example shows the cost of serial dependency, not an actual SLA.

ENTERPRISE ARCHITECTURE  /  AI AGENT EXECUTION

5

<!-- Page 6 -->

## **04 / Quality attributes: engineering and operations**

|**Attribute**|**Embedded**|**Distributed**|
|---|---|---|
|Maintainability|One cohesive change set; simpler refactoring;<br>possible runtime/library conflicts.|Independent upgrades if contracts are stable;<br>schema compatibility, version skew and<br>coordinated migration otherwise.|
|Testability|Fast in-process tests with fake models and<br>tools; easier domain invariant tests.|Isolated component testing plus contract,<br>integration, network fault, identity and<br>deployment compatibility tests.|
|Observability|Single application trace/log context; simpler<br>causal diagnosis.|Independent resource metrics and agent<br>traces; propagation, sampling and correlation<br>across runtime, gateway and domain required.|
|Deployability|One rollout and rollback; agent changes can<br>require domain redeployment.|Separate canaries and rollbacks;<br>prompt/model/tool compatibility matrix grows.|
|Cost / operability|Reuse existing deployment, alarms and<br>incident process; provision headroom and<br>protect host.|Managed runtime may reduce host<br>maintenance; additional metering, integration,<br>IAM, quotas, alerts, incident coordination.|

### **AI-specific assurance is required in both**

Separate deterministic tests of domain invariants from probabilistic agent evaluation. Version model, prompts, tool schemas, evaluation datasets and policy. Measure task success, unsafe-action attempts, token consumption and tool-loop length. Test prompt injection, invalid arguments, stale context, refusal and escalation. [17][18]

Trace user request → agent run → model/tool call → domain command → committed outcome. Correlate request, session, tenant and command IDs, with appropriate access controls, redaction and retention. Avoid logging sensitive raw prompts by default.

ENTERPRISE ARCHITECTURE  /  AI AGENT EXECUTION

6

<!-- Page 7 -->

## **05 / Failure modes and coupling**

|**New or amplified failure mode**|**Consequence and mitigation**|
|---|---|
|Lost response after domain commit|Ambiguous outcome; use command IDs, durable deduplication and outcome<br>lookup. Never blindly re-run a model loop.|
|Runtime, gateway or IAM outage|Agent unavailable despite healthy domain; apply deadline budgets, circuit<br>breakers, manual fallback and least-privilege credential renewal.|
|Retry storm / throttling|Load amplification and cascading degradation; bounded retries at one layer,<br>jitter, admission control and per-tenant limits.|
|Stale reads or duplicated memory|Agent acts on outdated facts; domain validates current version and<br>invariants at commit; authoritative records stay in domain.|
|Version skew / incompatible tools|Malformed or semantically invalid actions; compatible schemas, contract<br>tests, deployment sequencing and rollback.|
|Long-running workflow interrupted|Partial work or orphaned sessions; durable checkpoints, explicit workflow<br>state, compensation or human reconciliation.|
|Queue replay or out-of-order delivery|Duplicate or invalid transitions; idempotent consumers, ordering where<br>required and dead-letter handling.|

Retries are not a substitute for correctness. Use transactional outbox for reliable publication of domain events and sagas when multi-domain work needs explicit recovery; compensation is a business action and may not reverse every effect. [7][8][9][10]

### **Coupling does not disappear**

Physical separation can introduce temporal coupling (both services must be available), semantic coupling (shared business assumptions), deployment coupling (contract changes) and operational coupling (incident ownership). A remote service with chatty callbacks and synchronized releases is effectively a distributed monolith.

ENTERPRISE ARCHITECTURE  /  AI AGENT EXECUTION

7

<!-- Page 8 -->

## **06 / AWS Bedrock AgentCore comparison**

Amazon Bedrock AgentCore offers modular capabilities, including Runtime, Gateway, Memory, Identity, observability and sandboxed tools. Runtime is an execution placement decision; the other capabilities can be selected independently where supported. [11][19]

|**Capability**|**Direct domain execution**|**AgentCore Runtime option**|
|---|---|---|
|Compute /<br>isolation|Existing app or domain worker; implement<br>appropriate process and resource controls.|Managed execution with session isolation and<br>scaling; microVM mode and Instances mode<br>have different details.[12][20]|
|Tools / identity|Direct application interfaces; use existing<br>workload identity and authorization.|Runtime identity and optional Gateway; explicit<br>remote tool contracts, permission scoping and<br>user-context propagation.|
|State / telemetry|Existing domain workflow storage and tracing;<br>optionally managed memory.|Session context and optional Memory;<br>integrate runtime telemetry with domain traces<br>and retain business state separately.|
|Network / capacity|Existing infrastructure and model<br>dependencies.|Additional invocation path, VPC/endpoint<br>configuration as applicable, service quotas and<br>throttling.[13][14][15]|
|Economics|Incremental host capacity and engineering<br>effort.|Runtime consumption and optional component<br>charges; compare full cost per completed task.<br>[16]|

### **What the platform cannot decide**

AgentCore can make a justified remote execution boundary easier to operate. It cannot infer correct domain boundaries, guarantee business authorization, eliminate callback latency or ensure atomic multi-service operations. Verify regional availability, current quotas, runtime mode and security configuration for the chosen workload.

Using Bedrock model inference from embedded code does not require hosting that code in AgentCore Runtime. A common model gateway or selective AgentCore primitives can satisfy platform goals without relocating the agent loop.

ENTERPRISE ARCHITECTURE  /  AI AGENT EXECUTION

8

<!-- Page 9 -->

## **07 / Worked domain example**

Illustrative case: an insurance claims agent gathers claim details, evaluates documents, proposes a disposition and requests an approved state transition. The Claims domain owns eligibility, authorization and the claim record.

### **A / Embedded agent**

**Request path**

Claims UI → Claims application → Agent module → Model API

Agent module → local Claims command handler → Claims database

The agent uses a narrow application interface. The handler validates permissions, claim version and permitted state transition, then commits within a local transaction. Do not hold a database transaction open while awaiting model inference.

### **B / AgentCore-hosted agent**

**Request path**

Claims UI → Claims application → AgentCore Runtime → Model API

Runtime → optional Gateway → Claims API → command handler → Claims database

The same rules remain in Claims. The remote interface adds caller delegation, serialization, an idempotency key and explicit error mapping. The agent may propose an action using a stale claim snapshot; the handler rechecks the expected version before committing. A timeout after commit must be resolved through command-status lookup.

### **When would B win?**

A bursty, compute-heavy document agent with untrusted code execution, long-lived sessions or a distinct release cadence may justify remote isolation and scaling. A short-lived claims-specific assistant that performs a few local reads and proposes a single command probably does not need the extra runtime boundary. An asynchronous domain-owned worker is an intermediate option.

Neither topology should permit the model to bypass deterministic approval or business-policy controls. For irreversible actions, require appropriate human or policy authorization and audit the actual domain outcome.

ENTERPRISE ARCHITECTURE  /  AI AGENT EXECUTION

9

<!-- Page 10 -->

## **08 / Decision framework**

### **Step 1 / Identify hard requirements**

Document measurable requirements: isolation class, data residency, independent deployment, peak concurrency, resource profile, session duration, availability and recovery objectives, latency budgets and ownership. Eliminate options that cannot satisfy mandatory constraints. A security or regulatory requirement must describe the required control, not merely name a platform.

### **Step 2 / Compare feasible alternatives**

|**Driver**|**Evidence favoring distribution**|
|---|---|
|Security isolation|Required separate process, workload identity or sandbox cannot be achieved<br>adequately inside host.|
|Scaling / workload|Agent demand differs materially from domain demand; contention or wasted<br>capacity measured.|
|Lifecycle / ownership|Independent releases and accountable team with stable domain contract;<br>multiple legitimate consumers.|
|Long-running / specialized<br>execution|Durable session, specialized runtime or resource requirements are incompatible<br>with existing host.|
|Resilience / availability|Agent failures must be isolated from core traffic; fallback works and added<br>dependencies fit error budget.|

### **Step 3 / Score and validate**

Use weighted decision analysis: assign each quality attribute a weight (sum 100), score each feasible option 1–5 using evidence, and compute Σ(weight × score)/100. Record uncertainty, sensitivity to weights, operating cost and architecture risks. Do not let a high score override a failed hard requirement.

Prototype the least complex feasible option and the leading alternative. Measure p50/p95/p99 latency, task success, throughput, error rates, security boundaries, change lead time and cost per successful task under realistic concurrency and injected faults. Revisit the decision when requirements change.

ENTERPRISE ARCHITECTURE  /  AI AGENT EXECUTION

10

<!-- Page 11 -->

## **09 / Governance and adoption**

### **When mandatory distribution is unjustified**

A blanket remote-hosting rule is weak when it rests only on technology adoption, speculative reuse, centralized visibility or uniformity. These goals may be satisfied with shared SDKs, templates, policy checks, telemetry schemas, evaluation pipelines and managed primitives. Mandated distribution is especially suspect when all changes remain coordinated, the agent serves one domain, callbacks are fine-grained and no isolation or scaling requirement is demonstrated.

### **A practical enterprise policy**

**Default:** domain-owned orchestration using approved security, model-access and observability standards. **Preferred escalation:** isolate expensive or risky execution in a domain-owned worker or sandbox. **Remote runtime:** require an architecture decision record (ADR) explaining the requirement, alternatives, measurable benefit, residual risks and accountable owners.

### **If remote hosting is non-negotiable**

Treat the mandate as an explicit constraint, not proof of optimality. Keep agent business ownership in the domain, expose coarse-grained intent-based tools, propagate identity safely, use idempotent commands, enforce deadlines and fallback, and avoid shared database access. Give domain teams independent delivery rights within platform guardrails. Track the incremental cost and review the constraint against measured outcomes.

### **ADR acceptance checklist**

1. Named owner and bounded context. 2. Quality-attribute scenarios with thresholds. 3. Alternatives including embedded and hybrid. 4. Threat model and domain authorization design. 5. Failure and recovery semantics. 6. Contract and versioning plan. 7. End-to-end SLO and cost model. 8. Test and telemetry plan. 9. Rollback or extraction strategy. 10. Review trigger and decision owner.

**Final recommendation:** optimize for domain cohesion and the minimum necessary physical separation. Use AgentCore where its capabilities deliver demonstrable value; standardize outcomes rather than topology.

ENTERPRISE ARCHITECTURE  /  AI AGENT EXECUTION

11

<!-- Page 12 -->

## **10 / Sources and limitations**

Clickable references. AWS documentation is living documentation; verify deployment-specific features and constraints before implementation. Sources consulted on 16 December 2026.

- [1] Martin Fowler, Microservices and the First Law of Distributed Objects (2014)

- [2] Martin Fowler, Microservice Trade-Offs (2015)

- [3] Martin Fowler, Bounded Context (2014)

- [4] Microsoft, Domain analysis for microservices

- [5] Microsoft, Microservices architecture style

- [6] Dean and Barroso, The Tail at Scale (2013)

- [7] AWS Builders Library, Timeouts, retries and backoff with jitter

- [8] AWS Builders Library, Making retries safe with idempotent APIs

- [9] AWS, Transactional outbox pattern

- [10] AWS, Saga patterns

- [11] AWS, AgentCore overview and composable services

- [12] AWS, AgentCore Runtime: microVMs

- [13] AWS, AgentCore Runtime security best practices

- [14] AWS, AgentCore VPC configuration

- [15] AWS, AgentCore quotas

- [16] AWS, AgentCore pricing

- [17] OWASP, Excessive Agency

- [18] OWASP, Prompt Injection

- [19] AWS, AgentCore harness vs. Runtime

- [20] AWS, AgentCore Runtime Instances security

### **Scope limitations**

This is a qualitative architectural synthesis, not a benchmark, security audit or cost quotation. No enterprise-specific requirements, traffic measurements, target region or operating model were supplied. The examples, default policy and decision criteria are proposed for validation, not findings about a particular organization.

ENTERPRISE ARCHITECTURE  /  AI AGENT EXECUTION

12
