---
source_file: "Embedded vs. Distributed AI Agents in Enterprise Domain Systems_.pdf"
source_path: "temp/raw-research/embedded_vs_distributed_ai_agents_research/Embedded vs. Distributed AI Agents in Enterprise Domain Systems_.pdf"
pages: 19
ocr_pages: 0
empty_pages: 0
chars: 42928
words: 5428
extracted_at: "2026-12-16T10:25:12Z"
extractor: "pymupdf4llm"
---

<!-- Page 1 -->

# Embedded vs. Distributed AI Agents in Enterprise Domain Systems: An Architectural Analysis Using AWS Bedrock AgentCore as the Example

An AI agent whose job is to act on a single bounded context should, by default, run its agent loop inside that domain system, next to the aggregates and transactions it works on. Hosting it as a separately managed service (for example on AgentCore Runtime) is justified only by named, testable requirements: untrusted code execution, multi-tenant session isolation, sessions lasting hours, genuinely cross-domain scope, or scaling and deployment needs that differ from the host. Hosted foundation models are remote in both designs, so distributing the loop does not make the system "more cloud-native". It adds a second network boundary on the most chatty path, between the agent and the domain logic. A good default is to keep the loop embedded and centralise only the cross-cutting governance planes (identity, egress tool gateway, policy, telemetry and evaluation). AgentCore supports this split, because its components can be adopted separately. aws.amazon.com <u>aws.amazon.com</u>

## TL;DR

- Default to embedding. The agent loop and the domain tools belong in the same architecture quantum as the aggregates they change. Moving the loop out turns cheap, transactional in-process calls into remote calls that can fail partially, without improving inference latency or model availability. In a worked claims example under stated assumptions, distribution adds roughly 0.7–4.5 s per task and removes roughly 0.2 percentage points of availability (about 90 extra minutes of downtime a month).

- Distribute for named reasons only. Valid drivers are isolating untrusted or generated code, hard multi-tenant session isolation, long-running sessions (AgentCore microVMs run up to 8 hours, Instances up to 14 days), agents that span several bounded contexts, divergent scaling or polyglot runtimes, and a platform team that actually owns the agent. If none applies, distribution is a premium paid for nothing, which is Fowler's "Microservice Premium" applied to agents.

- If distribution is mandated, keep it reversible and safe. Separate centralised governance (Gateway, Identity, Policy, Observability, Evaluations, which AWS documents as usable "together or independently") from relocating the loop. Record the decision in an ADR with explicit exit criteria. Put a hexagonal port between the agent and the domain. Enforce idempotency, outbox, session-to-user binding and latency/availability budgets with fitness functions.

<!-- Page 2 -->

## Key Findings

1. Four separate placement decisions get conflated. "Embedded versus distributed" is really four questions: where the agent loop (orchestration) runs, where model inference runs, where tools and domain logic execute, and where state and memory live. With a hosted model, inference is remote either way. The architecturally significant choice is whether the loop and the tools share a process and a transaction boundary with the domain model.

2. Deploying one agent remotely is a different decision from decomposing into multiple agents. The first adds a network hop. The second adds coordination failure modes that are now documented: the MAST study (Cemri et al., UC Berkeley, NeurIPS 2025 Datasets & Benchmarks) annotated 1,642 execution traces "collected from 7 popular MAS frameworks, covering domains of coding, math, and generic tasks" and found 14 failure modes in three categories (system design/specification, inter-agent misalignment, task verification). Walden Yan of Cognition, in "Don't Build Multi-Agents" (June 2025), advised that "the simplest way to follow the principles is to just use a single-threaded linear agent."

3. Distribution does not reduce the essential complexity. It moves it and adds accidental complexity. Waldo et al. (1994) identified latency, memory access, partial failure and concurrency as the irreducible differences between local and remote computation, and found that systems hiding them "fail to support basic requirements of robustness and reliability." dl.acm.org <u>paperswelove</u> Fowler's First Law of Distributed Object Design ("don't distribute your objects") applies directly when an agent needs fine-grained access to domain objects. martinfowler

4. AgentCore is modular, and this matters most for mandated platforms. AWS states that AgentCore services can be used "together or independently." aws.amazon.com <u>aws.amazon.com</u> It documents Observability for agents hosted outside Runtime ("consistent observability regardless of where your agents run") aws.amazon.com and Identity for self-hosted agents ("Agents hosted on other systems can retrieve their agent token using the AgentCore SDK"). aws.amazon.com Policy enforcement attaches to Gateway, not to Runtime. aws.amazon.com <u>aws.amazon.com</u> A central governance mandate can therefore be met without relocating the agent loop.

5. The strongest technical argument for distribution is enforcement outside the agent's execution boundary. AgentCore Policy evaluates every Gateway tool call deterministically, deny-by-default, "outside the agent's code, so the agent cannot see the policy logic or reason around it." aws.amazon.com This is valuable, but it only requires the tool calls to pass through a policy enforcement point. It does not require the loop to run remotely.

6. Direct platform costs are small. The real costs are engineering, operations and latency. At published list prices, the AgentCore Runtime, Gateway and Policy charges for a moderate workload come to a few hundred dollars a month, usually far below model token spend. The premium is paid in extra failure modes, harder testing, more coordinated releases and organisational coupling.

<!-- Page 3 -->

## 1. Clarifying What Is Actually Being Distributed

|Concern|Embedded design|AgentCore-hosted design|Architecturally<br>significant?|
|---|---|---|---|
|Model inference|Remote (Bedrock,<br>e.g. EU geographic<br>profile)|Remote (same)|No. Identical in both<br>designs|
|Agent loop (plan<br>→act→<br>observe)|In the domain<br>service process|In an AgentCore Runtime<br>microVM session|Yes.Determines the<br>call path to tools|
|Tools / domain<br>logic|In-process calls to<br>application services<br>and aggregates|Remote calls (Gateway→<br>domain<br>API/Lambda/MCP) back<br>into the domain|Yes.Converts local,<br>transactional calls<br>into remote, partially<br>failing calls|
|Conversation<br>state / memory|Domain database<br>(same transaction)<br>or a local store|AgentCore Memory<br>(separate service,<br>separate consistency<br>domain)|Yes.Creates dual-<br>write and data-<br>residency questions|
|Governance<br>(identity, policy,<br>telemetry,<br>evaluation)|Library/sidecar or<br>central services|Central AgentCore<br>services|Separable. Can be<br>centralised in either<br>design|

The last row is the key point for mandates. Governance is a cross-cutting concern that can be centralised without relocating the loop.

Single remote agent vs. multi-agent decomposition. Putting one agent on AgentCore Runtime is a deployment decision. Splitting the work into several agents that talk over A2A is a design decision, with its own evidence base. Anthropic's engineering post "How we built our multi-agent research system" (June 2025) reported that "multi-agent systems use about 15× more tokens than chats" (single agents about 4×), even though its multi-agent setup outperformed a single-agent Claude Opus 4 by 90.2% on its internal research evaluation. The same post noted that domains needing shared context or with many inter-agent dependencies "are not a good fit for multi-agent systems today." In "Multi-Agents: What's Actually Working" (April 2026), Cognition revised its position: multi-agent systems "work best today when writes stay single-threaded and the additional agents contribute intelligence rather than actions." Enterprise domain actions such as approving a claim or committing an order are writes. That favours one writer, inside the bounded context.

<!-- Page 4 -->

## 2. Current State of AWS Bedrock AgentCore (verified 16 December 2026)

All facts below are dated and subject to change. Where a value came from a third-party summary rather than AWS documentation, this is stated.

Components. The AgentCore FAQ currently lists Runtime, Memory, Gateway, Browser, Code Interpreter, Identity, Observability, Evaluations, Optimization, Policy, Agent Registry, Payments, Web Search and Web Answer, plus a managed "harness" and "connections" (preview). <u>aws.amazon.com</u> Policy reached GA in March 2026 in thirteen Regions, including Europe (Stockholm). aws.amazon.com Evaluations launched in preview at re:Invent 2025 and is now GA. aws.amazon.com The December 2026 release notes add preview features: agent/workload identity (IAM for agents), third-party guardrail providers in Policy, Strands Box sandboxing, and Registry quarantine. aws.amazon.com <u>aws.amazon.com</u>

#### Runtime isolation and sessions.

- Each session runs in its own Firecracker microVM with isolated CPU, memory and filesystem. The microVM is terminated and its memory sanitised when the session ends. <u>aws.amazon.com aws.amazon.com aws.amazon.com ecorpit</u>

- Two compute types: microVMs (sessions up to 8 hours) and Instances (AWS-managed EC2 in your account, sessions up to 14 days). aws.amazon.com <u>neuraltrust</u>

- <u>aws.amazon.com</u>

- Lifecycle defaults: `idleRuntimeSessionTimeout` is 900 s (15 min) and `maxLifetime` is 28,800 s (8 h) on microVMs. aws.amazon.com <u>ecorpit</u>

- Session-to-user binding. On platform V1 and on Instances, "AgentCore does not enforce session-to-user mappings"; your backend must do it. On V2 microVMs, sessions created with a user identity are pinned to that user. Sessions created without one are not. <u>aws.amazon.com neuraltrust aws.amazon.com aws.amazon.com</u>

#### Hard limits (AWS quotas page).

- Synchronous request timeout: 15 minutes (not adjustable). aws.amazon.com

- Request/response payload: 100 MB. aws.amazon.com

- Streaming/WebSocket duration: 60 minutes. aws.amazon.com

- Asynchronous jobs: 8 hours (microVMs) / 14 days (Instances). aws.amazon.com

- Per-session hardware: 2 vCPU/8 GB by default, up to 8 vCPU/32 GB with V2 resource configurations. aws.amazon.com <u>aws.amazon.com</u>

- Docker image: 2 GB (V1) / 10 GB (V2). aws.amazon.com <u>aws.amazon.com</u>

- Session storage: 1 GB. aws.amazon.com

#### Quotas.

<!-- Page 5 -->

- Active sessions: 5,000 in N. Virginia and Oregon, 2,500 in other Regions including Stockholm (adjustable). aws.amazon.com

- New-session creation: 25 TPS per account, shared across endpoints (adjustable). <u>aws.amazon.com aws.amazon.com</u>

- Data-plane API rate: 1,000 TPS (adjustable). aws.amazon.com <u>aws.amazon.com</u>

- Gateway: 6 MB tool payload; 2,000 TPS tool-call rate per gateway and per account (raised from 200 in November 2026); 100 targets per gateway; 1,000 tools per target; 15-minute invocation timeout. aws.amazon.com <u>aws.amazon.com aws.amazon.com</u>

AWS sources disagree here: a July 2026 What's New post quotes 200 interactions per second, while the quotas page now shows 1,000 TPS. aws.amazon.com <u>aws.amazon.com</u> Treat the quotas page as authoritative.

Cold start. Since December 2026, new runtimes default to platform V2, which restores sessions from a snapshot. aws.amazon.com <u>aws.amazon.com</u> AWS states sessions "start in under 2 seconds at P75 regardless of container image size or concurrency," and specifically 1.9 s at P75 on a 2 GB image versus 29.7 s on V1 (vendor-reported). <u>aws.amazon.com</u> One snapshot caveat: values created at startup (random seeds, credentials, timestamps, open connections) "are shared by every session restored from that snapshot," so they must be created per session. aws.amazon.com

Protocols. MCP and A2A. aws.amazon.com AWS notes that "A2A support is currently available in AgentCore Runtime, with broader A2A support across other AgentCore services coming soon." aws.amazon.com Runtime also supports HTTP, WebSocket bidirectional streaming and AG-UI. aws.amazon.com

Regions and EU residency. AgentCore is in 22 Regions. aws.amazon.com <u>nhimg</u> Per the AWS Regions page as of 16 December 2026, Europe (Stockholm) supports Runtime V1, Runtime V2 on ARM64 (not x86_64), Instances, Memory, Gateway, Identity, Observability, Policy and Evaluations, but not Agent Registry, Web Search or Web Answer.

<u>aws.amazon.com</u> For inference, Bedrock's EU geographic cross-Region profiles keep routing within EU Regions. hidekazu-konishi <u>cloudsail</u> Several third-party guides report that some recent Claude models are available in-Region in Stockholm while others are EU-profile only. <u>kevinwelter chatforest</u> Verify per model. Note that an `eu.` profile means EU-geography processing, not Stockholm-only processing. windowsforum Temporal policies do not propagate across Regions or accounts. aws.amazon.com

Pricing (US list prices as summarised by several third-party trackers from the AWS pricing page, November–December 2026; verify for eu-north-1).

|Meter|Rate|
|---|---|
|Runtime V1|$0.0895/vCPU-hour, $0.00945/GB-hour (active CPU; no CPU charge<br>during I/O wait)<br>betterclaw<br>logeshwaran|

<!-- Page 6 -->

|Meter|Rate|
|---|---|
|Runtime V2|$0.1276/vCPU-hour,<br>resources.rework.com $0.0169/GB-hour|
|(consumption, ARM)|dnotifier|
|Gateway|$0.005 per 1,000 invocations<br>spiritt|
|Policy|$0.000025 per authorization request<br>distributedaiagents|
|Identity|No charge when used through Runtime or Gateway<br>spiritt|
|Evaluations (built-in)|$0.0024/1k input and $0.012/1k output tokens<br>logeshwaran|
|Observability|CloudWatch rates<br>dnotifier|

#### Component independence (AWS documentation). AWS describes AgentCore as "modular services and capabilities that you can use together or independently." aws.amazon.com <u>aws.amazon.com</u>

- Observability explicitly supports agents on ECS, EKS, Lambda or on-premises via ADOT. <u>aws.amazon.com aws.amazon.com wpnews</u>

- Identity explicitly supports self-hosted agents ("you can manually create workload identities"). aws.amazon.com

- A/B testing and optimisation work "regardless of where agents run." aws.amazon.com

- Gateway and Memory have no explicit "non-Runtime agent" statement beyond the general independence claim. That they work with any HTTP/MCP client is an inference.

- Policy enforces at Gateway, so it applies to any agent whose tool calls go through a Gateway. aws.amazon.com <u>aws.amazon.com</u>

## 3. Theoretical Grounding

#### Distributed systems.

- Waldo et al.'s "A Note on Distributed Computing" argues that remote interaction differs intrinsically in latency, memory access, partial failure and concurrency. dl.acm.org A remote tool call that times out has an unknown outcome. A local call does not. <u>paperswelove</u>

- The fallacies of distributed computing (Deutsch/Gosling) list the assumptions that remote agent designs quietly make: reliable network, zero latency, secure network, a single administrator. Each one breaks.

- PACELC (Abadi) extends CAP: even without partitions, replicated state trades latency against consistency. Putting agent memory in a separate service puts you squarely in that trade.

- Saltzer, Reed and Clark's end-to-end argument implies that correctness checks, such as "is this claim payout within authority and policy?", must ultimately live at the endpoint that

<!-- Page 7 -->

owns the invariant, i.e. the domain. A central gateway can add defence in depth but cannot replace domain validation.

- Google's "Calculus of Service Availability" (Treynor et al.): "A service cannot be more available than the intersection of all its critical dependencies," and critical dependencies should offer "one additional 9." cacm.acm.org

#### Software architecture.

- Fowler's First Law ("don't distribute your objects") and his Microservice Premium argue that distribution is a cost, to be paid only when a system is too complex to manage as a monolith. martinfowler <u>landedstar</u> MonolithFirst recommends earning boundaries before freezing them into network contracts.

- Parnas's information hiding: an embedded agent can consume the domain's application services without the domain exposing internals. A remote agent forces the domain to publish a tool API, i.e. to commit to a contract.

- Richards and Ford's architecture quantum, "an independently deployable artifact with high functional cohesion and synchronous connascence", gives the cleanest test. bagerbach <u>prickles</u> If the agent calls domain tools synchronously and must change whenever domain semantics change, it is in the domain's quantum, whatever the deployment diagram says. Splitting it out without breaking that connascence produces a distributed monolith. prickles

- The SEI's ATAM frames the decision as explicit trade-offs among quality-attribute scenarios. ISO/IEC 25010 supplies the vocabulary: security, performance efficiency, reliability, maintainability (including modularity and testability), and the 2023 addition of safety.

#### Domain-driven design.

- Evans: an agent that acts in one bounded context speaks its ubiquitous language and should be modelled as an application-layer actor inside that context. An agent spanning contexts is a different thing. It needs context mapping, and where it consumes foreign models, an anti-corruption layer.

- Vernon's aggregate rules (modify one aggregate per transaction, reference other aggregates by identity, use eventual consistency across boundaries) imply that a remote agent cannot take part in the domain's transaction. Each of its tool calls becomes a separate unit of work. Multi-step operations become sagas (Garcia-Molina and Salem), needing idempotency keys and a transactional outbox to keep event publication consistent.

#### Organisation.

- Conway's Law: a centrally hosted agent tends to be owned, or at least gated, by the platform team. That couples the domain team's release cadence to platform change windows.

<!-- Page 8 -->

- Team Topologies (Skelton and Pais): the healthy pattern is a platform team providing a "thinnest viable platform" consumed X-as-a-Service by stream-aligned teams. Here that means governance services consumed by domain teams, not the domain's agent moved into the platform.

#### Agentic security.

- OWASP's Top 10 for Agentic Applications (2026) includes ASI02 Tool Misuse and Exploitation, ASI03 Identity and Privilege Abuse, ASI05 Unexpected Code Execution, ASI06 Memory and Context Poisoning, ASI07 Insecure Inter-Agent Communication and ASI08 Cascading Failures. Its opening principle is least agency. cycode <u>sycamore</u>

- Distribution helps with ASI05 (sandboxing) and can help with ASI02 and ASI03 (external policy, per-agent identity). It adds exposure to ASI07 and ASI08.

## 4. Quality Attribute Comparison

|Attribute|Embedded agent<br>loop (in domain<br>system)|Distributed (AgentCore Runtime-<br>hosted)|Net assessment|
|---|---|---|---|
||Agent runs with<br>the host's<br>privileges, so blast<br>radius equals the<br>domain process.|Hardware-isolated microVM per<br>session. Deterministic Policy at<br>Gateway, outside agent code. Per-|Distribution wins<br>for untrusted<br>code and multi-<br>tenant isolation.<br>For trusted<br>domain tools,<br>embedded plus|
||Prompt injection|agent workload identity (preview).|in-process policy|
|Security|can reach any in-<br>process tool<br>unless tools are<br>scoped. Untrusted<br>code execution in-<br>process is<br>unacceptable.|But more trust boundaries,<br>credentials in transit and an<br>exposed domain tool API, and on<br>V1/Instances you must bind<br>sessions to users yourself.|(e.g. the open-<br>source Cedar<br>library) and least-<br>privilege tool<br>scoping is<br>equivalent or<br>better, because<br>there is less<br>attack surface.|
|Performance /|Tool calls are in-|Adds the invoke hop, possible|Embedded wins,|
|latency|process (µs–ms).<br>Only model calls<br>cross the network.|session start (~1.9 s P75 on V2,<br>vendorfigure), and a Gateway +<br>Identity + Policy round trip per tool<br>call back into the domain.<br>Community measurements: about<br>0.36 s per Gateway/MCP tool hop|by a margin that<br>grows with tool<br>calls per task.|

<!-- Page 9 -->

|Attribute|Embedded agent<br>loop (in domain<br>system)|Distributed (AgentCore Runtime-<br>hosted)<br>vs. about 1 ms in-process in one<br>paired run, and about 1.0 s<br>median with managed per-call<br>auth vs. about 57 ms for a self-<br>hosted proxy in another (single-<br>author, small-sample tests).<br>builder.aws.com<br>builder.aws.com|Net assessment|
|---|---|---|---|
|Reliability /<br>availability|Critical<br>dependencies:<br>domain service<br>plus model<br>endpoint. Local<br>ACID transaction<br>around domain<br>changes.|Adds Runtime, Gateway, Identity<br>and Policy as critical<br>dependencies, plus the domain's<br>own tool API. Timeouts produce<br>unknown outcomes and need<br>idempotency/sagas.|Embedded wins<br>unless the<br>domain host itself<br>is the reliability<br>bottleneck.|
|Maintainability|One codebase,<br>one deploy.<br>Domain refactors<br>update tools<br>atomically. Agent<br>code competes<br>for the domain<br>team's attention.|Separate pipeline, versioning<br>(Runtime versions/endpoints),<br>schema contracts for tools, and<br>coordinated releases when<br>domain semantics change.|Embedded wins<br>for single-context<br>agents.<br>Distributed wins<br>only when a<br>different team<br>truly owns the<br>agent.|
|Scalability|Scales with the<br>domain service.<br>Long LLM waits<br>tie up host threads<br>or connections,<br>which can starve<br>request pools<br>unless the loop<br>runs async or on a<br>separate worker<br>pool.|Scales to zero and to thousands<br>of sessions (2,500 default active<br>sessions in EU Regions; 25 new<br>sessions/s).<br>aws.amazon.com<br>Independent of the domain's<br>scaling.|Distributed wins<br>when agent load<br>is bursty or orders<br>of magnitude<br>different from<br>domain load.<br>Otherwise a<br>separate worker<br>pool in the same<br>deployable (a<br>modular<br>monolith) gets<br>most of the<br>benefit.|

<!-- Page 10 -->

|Attribute|Embedded agent<br>loop (in domain<br>system)|Distributed (AgentCore Runtime-<br>hosted)|Net assessment|
|---|---|---|---|
||Domain and agent<br>are tested<br>together with in-<br>memory fakes.|Needs contract tests for the tool<br>API, an environment for<br>Runtime/Gateway/Policy, and|Embedded is<br>cheaper to test.<br>Distributed gives<br>bettermanaged|
|Testability|Deterministic tool<br>contracts.<br>Evaluations can<br>run in CI on local<br>traces.|emulation of quotas and<br>timeouts. Managed Evaluations<br>(online and dataset-based) are<br>strong.|evaluation<br>tooling, which an<br>embedded agent<br>can also use via<br>ADOT traces.|
||One trace spans<br>request, agent and|Automatic OTEL instrumentation<br>on Runtime. Unified per-agent<br>CloudWatch log group (since July|Roughly a draw.<br>The same<br>AgentCore|
|Observability|domain<br>transaction.<br>Requires your own<br>OTEL setup.|2026).<br>ecorpit<br>aws.amazon.com<br>aws.amazon.com Traces must be<br>stitched across the<br>domain↔agent boundary through<br>baggage propagation.|Observability<br>works for<br>embedded agents<br>via ADOT.<br>wpnews|
|Cost|Host compute<br>(often already<br>provisioned). No<br>per-call platform<br>meters.|Runtime, Gateway, Policy, Memory<br>and CloudWatch meters, plus<br>engineering and operations of a<br>second deployable.|Direct meters are<br>small compared<br>with tokens.<br>Engineering and<br>operations<br>overhead<br>dominates and<br>favours<br>embedded.|

## 5. Worked Comparison: Motor Claims First-Notice-of-Loss (FNOL) Triage Agent

Use case. A claims bounded context owns the `Claim` aggregate (invariants: coverage must be active, reserve within adjuster authority, fraud flags block auto-approval). An agent reads the FNOL narrative and photos, calls `GetPolicyCoverage` , `GetClaimHistory` , `ScoreFraud` ,

`ProposeReserve` and `RouteToAdjuster` , and either auto-approves low-value glass claims or routes to a human. Assume an average of 6 tool calls and 4 model calls per task.

### Embedded design

Call path:

<!-- Page 11 -->

Claims API → `TriageApplicationService` (in-process agent loop) → [model call ×4 → Bedrock EU profile] → in-process tools → `ClaimRepository` → single DB transaction (+ outbox row for `ClaimTriaged` )

- Trust boundaries: user ↔ Claims API (OIDC), Claims service ↔ Bedrock (IAM), Claims service ↔ DB. The agent's tool set is a curated port. It never receives raw repository access.

- Consistency: `ApproveGlassClaim` executes as one aggregate command with invariants checked in the domain model and committed atomically together with the outbox event. A crash mid-task leaves either nothing or a committed, consistent state.

- Governance: Cedar policies are evaluated in-process before each tool. Traces go via ADOT to AgentCore Observability. Evaluations run online on sampled traces. For outbound third-party tools only (e.g. a body-shop booking API), calls go through AgentCore Gateway with Identity-managed OAuth.

### AgentCore design

Call path:

- Claims API → `InvokeAgentRuntime` (SigV4/JWT; new session or resume) → microVM agent loop → [model call ×4 → Bedrock] → for each tool: Gateway (inbound auth → Policy evaluation → Identity token/credential) → Claims tool API (new endpoint) → application service → DB transaction per call → response → … → final result back to Claims API

- Trust boundaries: adds Claims ↔ Runtime, Runtime ↔ Gateway, Gateway ↔ Claims tool API, and Identity's credential vault. The domain must expose an inbound API for agent actions and must re-authorise every call (end-to-end argument), regardless of Gateway Policy.

- Consistency: each tool call is its own transaction. If `ProposeReserve` succeeds but the response times out, the agent may retry and create a duplicate reserve unless the tool API requires an idempotency key. Multi-step outcomes (reserve + route + notify) become a saga with compensations. If conversation memory lives in AgentCore Memory while claim state lives in the Claims DB, they can diverge, with no atomic commit across them.

- Session hygiene: on V2 the backend must pass a user identity so sessions are pinned. On V1/Instances it must keep the session-to-user map itself. aws.amazon.com

### Illustrative latency arithmetic (assumptions labelled)

|Component|Embedded|AgentCore|Assumption|
|---|---|---|---|
|Model calls (4<br>× 1.5 s)|6.0 s|6.0 s|Same model, same Region|
|Tool calls (6)|6 × ~5 ms =|6 × 0.1–0.4 s =|Gateway + Policy + Identity + domain|
||0.03 s|0.6–2.4 s|API hop. Range brackets community|

<!-- Page 12 -->

|Component|Embedded|AgentCore|Assumption|
|---|---|---|---|
||||measurements of 0.08–0.36 s per MCP<br>hop up to ~1 s with managed per-call<br>auth|
|||0.05–0.1 s warm;||
|Invoke hop /<br>session start|0|up to ~1.9 s for a<br>new V2 session|Vendor P75. V1 can be much slower|
|||(P75)||
|Total|~6.0 s|~6.7–10.5 s|+10% to +75%|

The more tools per task, and the smaller the model share of the work, the worse distribution looks. An agent making 30 fine-grained domain calls is a textbook violation of the First Law.

### Illustrative availability arithmetic (assumptions labelled)

Assume Bedrock inference at 99.9% and each AgentCore critical dependency at 99.95%. These are assumptions for illustration, not AWS SLA figures; check the current SLAs. Assume failures are independent.

- Embedded: domain service (99.95%) × model (99.9%) ≈ 99.85%, about 65 min/month of unavailability.

- AgentCore: domain service (99.95%) × domain tool API path (shared with domain, ignored) × Runtime (99.95%) × Gateway (99.95%) × Identity (99.95%) × Policy (99.95%) × model (99.9%) ≈ 99.65%, about 151 min/month.

The difference of roughly 0.2 percentage points is about 90 extra minutes a month. Per Google's rule of the extra 9, a claims service targeting 99.9% would need each new critical dependency at about 99.99%, or would have to degrade gracefully (e.g. fall back to manual routing). spawn-queue.acm.org <u>dl.acm.org</u> Correlated Regional failures could make the real gap smaller or larger.

### Cost arithmetic (illustrative)

100,000 claims/month, 90 s active CPU per task, 1 vCPU, 2 GB, Runtime V2 consumption pricing:

- CPU: 2,500 vCPU-h × $0.1276 ≈ $319. resources.rework.com

- Memory: 5,000 GB-h × $0.0169 ≈ $85.

- Gateway: 600,000 tool calls ≈ $3. Policy: 600,000 requests ≈ $15.

That is roughly $420/month plus CloudWatch. Token spend for the same workload is very likely an order of magnitude higher. Platform meters will not decide this question. Engineering, operations and latency will.

<!-- Page 13 -->

## 6. Failure Mode Table

|Failure mode|Embedded|Distributed<br>(AgentCore)|Mitigation|
|---|---|---|---|
|Model endpoint<br>throttling/outage|Present|Present|Retry with jitter, EU profile<br>for capacity, graceful<br>degradation to human<br>routing|
|Agent↔domain|||Idempotency keys on|
|network partition or<br>timeout (unknown<br>outcome)|Absent|Present|every mutating tool; saga<br>compensations;<br>reconciliation job|
|Duplicate side effects<br>from retries|Rare (local tx)|Likely without design|Idempotent commands;<br>outbox; dedupe on<br>consumer|
|Session cross-talk /<br>wrong user resumes<br>session|Depends on<br>app|Present on<br>V1/Instances unless<br>backend binds<br>sessions; mitigated on<br>V2 when user identity is<br>passed<br>github<br>openlegion|Server-generated session<br>IDs (≥33 chars),<br>neuraltrust V2 pinning,<br>per-user session caps|
|Snapshot-shared<br>secrets/seeds (V2)|N/A|Presentif agent<br>initialises per-process<br>state at startup|Create credentials, seeds<br>and connections per<br>session<br>aws.amazon.com|
|Quota exhaustion (25|||Quota increases,|
|new sessions/s,<br>2,500 active)|N/A|Presentin bursts|admission control,<br>queueing|
|Hard timeouts (15-<br>min sync, 60-min<br>stream)|Host-defined|Present|Async invocation pattern;<br>checkpointing|
|Memory/state<br>divergence (agent<br>memory vs. domain<br>DB)|Avoidable<br>(same DB)|Present|Domain DB as source of<br>truth; memory only for<br>conversational context;<br>TTLs|
|Policy|Present (local|Present (central policy,|Log-only mode before|
|misconfiguration|policy)|broader blast radius)|enforce (supported by|

<!-- Page 14 -->

|Failure mode|Embedded|Distributed<br>(AgentCore)|Mitigation|
|---|---|---|---|
|blocks legitimate<br>tools|||AgentCore Policy);<br>medium policy tests in CI|
|Contract drift<br>between agent tools<br>and domain|Caught at<br>compile/test<br>time|Runtime failure|Consumer-driven contract<br>tests; versioned tool<br>schemas|
|Prompt injection→<br>tool misuse|Present|Present (Gateway<br>policy adds an external<br>check)|Least agency;<br>deterministic policy;<br>domain-side invariant<br>checks|
|Cascading failures<br>across agents (multi-<br>agent)|N/A for single<br>agent|Present if decomposed<br>(OWASP ASI08; MAST<br>inter-agent<br>misalignment)|Single writer; bounded<br>delegation; circuit<br>breakers|
|Platform release||||
|changes behaviour<br>(e.g. V1→V2<br>migration on update)|N/A|Present|Pin<br>`platformVersion`;<br>canary endpoints|

## 7. The Strongest Case for Distribution and Central Platforms

A fair analysis must state when distribution is the better architecture:

1. Untrusted or generated code. If the agent writes and runs code, browses the web or processes hostile documents with executable content, hardware-isolated sandboxes (Code Interpreter, Browser, Runtime microVMs, Strands Box) are the right boundary. Even then, often only the sandbox needs to be remote, not the loop.

2. Multi-tenant SaaS. Per-session microVM isolation and memory sanitisation are much stronger than in-process tenant separation. aws.amazon.com <u>ecorpit</u>

3. Long-running, bursty sessions. Sessions lasting hours, or very spiky agent load, would starve a request-serving domain host. Runtime's scale-to-zero and 8-hour/14-day sessions directly address this. neuraltrust <u>aws.amazon.com</u>

4. Genuinely cross-domain agents. An agent that orchestrates claims, payments and customer communications belongs to no single bounded context. It is its own context (often a process manager) and should integrate with each domain through published language and anti-corruption layers.

5. Polyglot or legacy hosts. If the domain system is a mainframe, COBOL, or a packaged ERP that cannot host a modern agent framework, the agent must live elsewhere. The right model is then an ACL facing a stable domain API.

<!-- Page 15 -->

6. Central governance and audit. Uniform per-agent identity, deterministic external policy, temporal policies (e.g. "a recorded human approval must exist before a payout and can only be used once"), fleet-wide cost limits and organisation-wide quarantine are hard to rebuild in every domain. aws.amazon.com <u>aws.amazon.com</u> This is the strongest argument for a mandated platform, though not necessarily for a mandated runtime.

7. Independent agent lifecycle. If prompts and models change weekly while the domain releases quarterly under change control, separate deployment can be worth the cost. A modular monolith with feature-flagged agent configuration often achieves the same result more cheaply.

## 8. Decision Framework

Gating questions (answer in order; the first "yes" with evidence justifies distribution of that concern only)

1. Does the agent execute untrusted/generated code or process hostile active content? → Distribute the sandbox (Code Interpreter/Browser/Runtime), keep the loop embedded unless other gates apply.

2. Must sessions from different tenants be hardware-isolated? → Distribute the loop.

3. Do sessions exceed the host's request/worker model (minutes to hours, or long human-inthe-loop pauses)? → Distribute, or use an embedded async worker with checkpointing. Choose by host capability.

4. Does the agent act across ≥2 bounded contexts with no natural owner? → Distribute as its own bounded context, with ACLs.

5. Is agent load ≥10× or very differently shaped from domain load, and can a separate worker pool in the same deployable not absorb it? → Distribute.

6. Can the domain host not run the agent stack (language, runtime, compliance)? → Distribute behind a stable domain API.

7. Is a different team accountable for the agent's behaviour and lifecycle? → Distribute (Conway-aligned).

8. None of the above, and the mandate is "all agents run on the platform"? → Centralise governance, embed the loop, and file an exception (see §9).

### Decision table

|Scenario|Loop|Tools|Governance|State|
|---|---|---|---|---|
|Single-context,|Embedded|In-process|AgentCore|Domain DB|
|trusted tools,||via port|Identity/Observability/Evaluations||
|transactional|||via SDK and ADOT; in-process||
|writes (claims|||Cedar; Gateway only for external<br>tools||

<!-- Page 16 -->

|Scenario|Loop|Tools|Governance|State|
|---|---|---|---|---|
|triage, order<br>amendment)|||||
|Same, but agent<br>generates code<br>or analyses<br>untrustedfiles|Embedded|In-process +<br>remote Code<br>Interpreter|As above + Policy on Gateway for<br>sandbox egress|Domain DB|
|Multi-tenant<br>customer-facing<br>assistant across<br>many domains|AgentCore<br>Runtime<br>(V2,<br>pinned<br>sessions)|Gateway→<br>domain APIs<br>with<br>idempotency|Full AgentCore|AgentCore<br>Memory for<br>conversation;<br>domains<br>own<br>business<br>state|
|Long-running<br>research/ops<br>agent, read-|AgentCore<br>Runtime<br>or|Gateway|Full AgentCore|AgentCore<br>Memory|
|heavy|Instances||||
|Legacy domain<br>host<br>(mainframe/ERP)|AgentCore<br>Runtime|Gateway→<br>ACL façade<br>over domain|Full AgentCore|Domain<br>remains<br>source of<br>truth|
||Prefer<br>single||||
|Multi-agent<br>decomposition<br>proposed|agent; if<br>justified,<br>single<br>writer +<br>read-only<br>helpers|Writer owns<br>mutating<br>tools|Temporal policies, A2A tracing|Writer's<br>context|

### Anti-pattern signals

- Distributed monolith: the agent and the domain must be released together, share tool DTOs, and call each other synchronously. That is one quantum with two deployables. Anemic domain with remote agent: the domain exposes CRUD-like tools

- ( `UpdateClaimStatus` , `SetReserve` ) and the agent holds the business rules in its prompt. Invariants have escaped the aggregate, which violates both DDD and the end-to-end argument.

<!-- Page 17 -->

- Chatty agent: more than about 10 fine-grained tool calls per task across the network. This is the First Law violated.

- Dual source of truth: claim or order state duplicated in agent memory and treated as authoritative.

- Resume/mandate-driven distribution: the justification is "strategic platform", "cloudnative" or "consistency" with no quality-attribute scenario it improves.

- Multi-agent by default: several agents writing to the same aggregate. MAST failure modes (step repetition, reasoning–action mismatch, information withholding) become production incidents. proceedings.neurips.cc <u>agentswarms</u>

- Governance-by-relocation: moving the loop to get policy and telemetry that could have been obtained by routing tool calls and traces centrally.

## 9. When Distribution Is Mandated: How to Respond

1. Separate the mandate's intent from its mechanism. Most mandates aim at governance: consistent identity, policy, audit, cost control, evaluation. Propose meeting the intent with AgentCore Identity (self-hosted workload identities), Observability (ADOT), Evaluations (on traces), Gateway + Policy for all external and cross-domain tools, and Registry for cataloguing. Since December 2026 Registry auto-detection includes EKS deployments labelled as agents, though Registry is not yet available in Stockholm. aws.amazon.com <u>aws.amazon.com aws.amazon.com</u> This satisfies "every agent is governed by the platform" without relocating the loop.

2. Write an ADR that makes trade-offs explicit and the decision reversible. Record:

- the quality-attribute scenarios (ATAM-style);

- the latency and availability budgets from §5;

- the failure modes accepted;

- the costs, and the owner of each new dependency;

- exit criteria, e.g. "revert to embedded if p95 task latency exceeds X, or if more than N incidents in a quarter are caused by agent↔domain partial failure."

3. Request a scoped exception through a defined process. Use the gating questions as the exception criteria: single bounded context, trusted tools, transactional writes. A good platform policy says "agents must use central identity, policy and telemetry; agents may run embedded when gates 1–7 are all no."

4. Build seams that keep the decision reversible.

   - Define the agent loop against a hexagonal port ( `AgentToolPort` ) with two adapters: inprocess and Gateway/MCP.

   - Express tools as domain application services (commands with intent, e.g.

   - `ProposeReserve` ), never as repository CRUD.

<!-- Page 18 -->

- Keep business state in the domain DB. Agent memory holds conversational context only.

- Use policy-as-code in Cedar so the same policies can be evaluated in-process or at Gateway.

Use OpenTelemetry GenAI conventions so traces look the same in either topology.

#### 5. Fitness functions (automate in CI/CD and production).

- Every mutating tool endpoint requires an idempotency key; a contract test fails the build otherwise.

- Aggregate invariants are enforced in the domain model; architecture tests forbid rules in prompt templates and tool adapters from bypassing the domain.

- Tool calls per task ≤ budget; p95 added overhead per tool call ≤ budget (e.g. 200 ms); endto-end p95 ≤ SLO.

- Availability budget checks: synthetic probes for each critical dependency; alerts when the composite falls below target.

- Session binding: test that a token for user A plus a session ID for user B is rejected (V2 pinning or backend check). github

- Policy changes run in log-only mode and pass a regression suite before enforcement. Evaluations regression gate on model or prompt changes.

#### 6. Minimum safeguards if the loop is distributed anyway.

- V2 microVMs with user identity on every invoke (session pinning); server-generated session IDs; per-user session caps. aws.amazon.com <u>github</u>

- Per-session initialisation of secrets and seeds (snapshot hazard).

- Idempotency + transactional outbox in the domain. Sagas with compensations for multistep outcomes. A reconciliation job for unknown outcomes.

- Domain-side re-authorisation of every agent command; Gateway Policy as defence in depth, not as the sole control.

- Async invocation for anything near the 15-minute sync limit; circuit breakers and a manual fallback path (route to a human) when Runtime, Gateway or model is unavailable.

- Pin `platformVersion` and use Runtime endpoints/versions for canaries. <u>aws.amazon.com</u>

- EU residency: deploy Runtime, Gateway, Memory and Observability in eu-north-1 (or another EU Region), use `eu.` inference profiles or in-Region models, block global profiles via SCP/IAM, and document that EU-profile processing may occur in any EU destination Region. windowsforum

- Quota planning: request increases above 2,500 active sessions / 25 new sessions per second before launch. aws.amazon.com

## Caveats

<!-- Page 19 -->

- The empirical evidence is thin and uneven. There is no peer-reviewed study comparing embedded and remotely hosted single-agent architectures in enterprise domains. Latency figures for Gateway come from single-author community tests on AWS Builder Center, with small samples and different configurations. AgentCore cold-start and scaling figures are vendor-reported. MAST concerns multi-agent systems on benchmark tasks, not single remote agents. Microservice reversals are case studies of specific systems, not general laws. Marcin Kolny's Prime Video Tech post (March 2023) reported that "moving our service to a monolith reduced our infrastructure cost by over 90%" after Step Functions orchestration hit account limits. Alexandra Noonan's Segment post "Goodbye Microservices" (2018) described consolidating "over 140 services into a single service" because the overhead "was a huge tax on our team".

- The availability and latency arithmetic is illustrative. SLA values were assumed, not taken from AWS SLAs. Real failures are correlated, and managed services may outperform a self-operated host.

- AgentCore changes monthly. Several capabilities cited here are in preview (agent/workload identity, Strands Box, dataset evaluation, connections). <u>aws.amazon.com</u> Quotas and prices changed several times in 2026, and AWS's own pages disagreed on at least one quota. aws.amazon.com <u>aws.amazon.com</u> Re-verify before committing.

- The report's own inference (not directly stated by AWS): that Gateway and Memory work fully for agents not hosted on Runtime, and that the hybrid "embedded loop + central governance" pattern gives most of the governance value of full distribution. The first rests on AWS's "together or independently" statement. aws.amazon.com The second is architectural reasoning that each organisation should validate with a spike.
