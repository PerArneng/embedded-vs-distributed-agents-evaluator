---
source_file: "Embedded vs. Distributed AI Agents.pdf"
source_path: "temp/raw-research/embedded_vs_distributed_ai_agents_research/Embedded vs. Distributed AI Agents.pdf"
pages: 11
ocr_pages: 0
empty_pages: 0
chars: 36694
words: 4080
extracted_at: "2026-12-16T10:25:13Z"
extractor: "pymupdf4llm"
---

<!-- Page 1 -->

# **Embedded versus Distributed AI Agents in Enterprise Domain Systems**

Deploying an AI agent as an independently managed distributed service when it could execute in-process inside an existing domain system trades single-process latency, local memory safety, and transactional simplicity for network serialization, cold-start overhead, identity choreography, and multi-account governance complexity. AI agents should remain embedded within a domain application—using in-process SDKs such as Strands Agents or Spring AI—whenever their reasoning loop operates within a single Domain-Driven Design (DDD) Bounded Context, shares the host service's trust boundary and scaling profile, and invokes domain aggregates as its tool surface. Conversely, agents justify extraction to a distributed managed platform such as AWS Bedrock AgentCore only when concrete architectural drivers demand it: cross-context or multi-tenant orchestration, centralized tool governance across many agents and teams, hardware-level sandboxing for untrusted code or browser execution, externalized deterministic policy enforcement, or independent scaling for long-running, I/O-bound sessions. When distribution is imposed by organizational mandate rather than architectural necessity—such as a blanket policy requiring every LLM workflow to run behind centralized agent infrastructure—enterprises risk recreating the "distributed monolith" anti-pattern from early microservices adoption. Separating an agent from its owning domain over network boundaries while leaving both logically coupled through implicit, unversioned prompt contracts produces higher end-to-end latency, token inflation, duplicated domain modeling, and coordinated deployment lockstep without achieving genuine autonomy or fault isolation.

This analysis draws on distributed systems theory, Domain-Driven Design, OpenTelemetry specifications, AWS official documentation and engineering blogs for Bedrock AgentCore, and practitioner architecture literature current through late 2026. No independent, peer-reviewed empirical benchmarks comparing total cost of ownership, defect escape rates, or end-to-end reliability between embedded and distributed AI agents appear in the available evidence; quantitative startup latency metrics for AgentCore Runtime trace to an AWS technical article, component pricing reflects October 2026 vendor and third-party engineering summaries, and multi-agent failure mode characterizations largely reflect practitioner experience.

## **Theoretical Foundations in Distributed Systems and Domain-Driven Design**

The core rule governing whether to embed or distribute an agentic component predates generative AI. In _Patterns of Enterprise Application Architecture_ and subsequent microservices commentary, Martin Fowler articulated the First Law of Distributed Object Design: "don't distribute your objects". Every process boundary introduced into an enterprise system imposes serialization cost, partial failure modes, independent deployment coordination, and security perimeter overhead. Placing an LLM reasoning loop inside a component does not repeal this law; an agent SDK executing a prompt-reason-tool loop is fundamentally an orchestration pattern over domain capabilities rather than an automatic justification for a network hop. Domain-Driven Design establishes the clearest structural boundary for placing an agent. A Bounded Context defines an explicit boundary within which a single domain model and

<!-- Page 2 -->

Ubiquitous Language hold consistent meaning. Because natural language is inherently ambiguous—terms such as "customer," "order," or "flight" carry incompatible semantics across scheduling, pricing, and customer service contexts—an AI agent operating across boundaries without translation risks hallucinating intent or invoking mismatched operations. Within a single Bounded Context, embedding the agent directly alongside encapsulated Aggregates and Value Objects gives the model deterministic consistency boundaries as its tool surface. Strong Value Objects prevent an LLM from passing malformed primitives in structurally valid shapes, while Aggregate Roots act as behavioral gatekeepers ensuring domain invariants are enforced in deterministic code regardless of model-generated inputs.

Forcing an agent that serves only one Bounded Context out into an external runtime introduces an artificial network seam inside a cohesive domain model. At best, engineers must construct an Anti-Corruption Layer (ACL) and serialize internal concepts across an API or Model Context Protocol (MCP) boundary; at worst, they expose generic data-manipulation tools that leak internal persistence structures, increasing the likelihood of destructive model actions. At the same time, strategic DDD is not free: for small CRUD applications or simple domains without complex invariants, heavy domain modeling and physical context splitting constitute pure overhead.

In distributed systems theory, physically separating components that remain logically coupled produces a distributed monolith. Practitioner analyses highlight three distinctly AI-native forms of this coupling. First, prompts and tool descriptions act as fragile, unversioned APIs, meaning an output phrasing change in one agent can silently break downstream parsers or sibling agents. Second, semantic friction emerges at every agent-to-agent boundary because summarizing state into natural language or intermediate schemas causes cumulative information loss akin to a telephone game. Third, distributed agent hops incur token inflation and a severe latency tax: unlike deterministic microservices communicating in milliseconds, each agent boundary adds seconds of inference plus administrative tokens re-explaining goals and state, with practitioner estimates warning that ten sequential agent hops can turn a trivial request into a 30-second wait.

## **Embedded Domain Agents versus AWS Bedrock AgentCore**

Contrasting an in-process agent implementation against AWS Bedrock AgentCore illustrates the practical architectural trade-offs between embedding and distributing agent capabilities. In the embedded model, developers integrate an open-source framework such as AWS Strands Agents SDK (in Python) or Spring AI (in Java and Spring Boot) directly into an existing microservice, modular monolith, or serverless function. In a Strands implementation, tools are ordinary annotated functions executing inside the domain process with direct, in-memory access to domain services, repositories, and transaction contexts. OpenTelemetry's GenAI semantic conventions explicitly model this pattern through an INTERNAL-kind invoke_agent span, nesting model chat spans and local execute_tool function spans within the same process trace as the surrounding business request. The agent shares the host application's container, CI/CD pipeline, VPC placement, and scaling lifecycle.

By contrast, AWS Bedrock AgentCore operates as a composable "agent infrastructure as a service" control and execution plane built to turn agents into independently managed enterprise microservices. It is structured around seven core components—Runtime, Gateway, Memory, Identity, Observability, Browser, and Code Interpreter—alongside externalized governance

<!-- Page 3 -->

controls including Policy, Guardrails, and AWS Agent Registry.

|Architectural Dimension|Embedded In-Process Agent<br>(Strands SDK or SpringAI)|Distributed Platform Agent<br>(AWS Bedrock AgentCore)|
|---|---|---|
|Compute and isolation|Shares host process, thread<br>pool, and container or Lambda<br>with domain logic.|Dedicated Firecracker microVM<br>per session with isolated CPU,<br>memory, and filesystem; wiped<br>upon termination.|
|Tool invocation path|In-memory function calls<br>directly against domain<br>Aggregates and Repositories.|Hub-and-spoke MCP calls<br>through AgentCore Gateway to<br>Lambda, OpenAPI, Smithy, or<br>remote MCP targets.|
|Identity and credentials|Inherits host application service<br>principal or incoming web<br>request security context.|<br>Central AgentCore Identity<br>integrates Entra ID, Okta, or<br>Cognito via OAuth 2.0, 3LO<br>consent,and token exchange.|
|State and persistence|Held in local memory, session<br>stores, or the domain's<br>relational and vector<br>databases.|Ephemeral microVM state<br>(default 15-minute idle timeout,<br>configurable 60 seconds to 8<br>hours; 8-hour max cap) paired<br>with managed short- and<br>long-term Memory.|
|Policy and safety perimeter|Implemented in application<br>code, local validators, and<br>prompt instructions.|Externalized Cedar<br>RBAC/ABAC Policy, OPA Rego<br>interceptors, and Bedrock<br>Guardrails evaluated outside<br>the agent.|
|Specialized sandboxing|Requires building custom<br>sandboxes; unsafe for arbitrary<br>code execution inside domain<br>hosts.|<br>Managed isolated Browser and<br>Code Interpreter microVM<br>environments billed per second.|
|Integration scaling pattern|Point-to-point integration inside<br>or between domain services.|<br>Gateway collapses M × N<br>agent-to-tool integrations into M<br>+ Ngoverned connections.|
|Governance topology|Managed within the owning<br>domain team's standard<br>application pipeline.|Multi-account blueprint<br>spanning Management,<br>Security/Observability,<br>Platform, and Workstream fleet<br>cells.|

Crucially, the boundary between embedded and distributed execution need not be static. AWS documentation notes that Strands Agents supports lightweight AWS Lambda execution for short-lived requests as well as AgentCore Runtime for longer-lived governed sessions. Similarly, AgentCore's reference architecture distinguishes between shared enterprise Gateways and co-deployed, agent-specific tools packaged within the same deployment stack and promoted to a shared Gateway later without modifying agent code.

## **Impact on Architectural Quality Attributes**

<!-- Page 4 -->

Moving an AI agent across a process and network boundary reshapes every core software quality attribute, creating distinct operational gains alongside new engineering penalties.

### **Security**

Embedding an agent inside a domain service inherits the host's existing authentication and authorization controls, simplifying compliance within a single trust boundary. However, it exposes the system to a heightened "confused deputy" vulnerability. Because autonomous agents interpret untrusted natural language input and orchestrate multiple downstream calls, an agent executing inside a privileged backend process can be coerced via prompt injection into exercising the host service's broad database or API credentials across user or tenant boundaries. Relying on system prompts to forbid unauthorized actions is insufficient; prompt instructions provide probabilistic guidance rather than enforceable access controls. Distributing onto AgentCore strengthens zero-trust perimeters by relocating enforcement outside both the model and the agent code. Each session executes inside a dedicated Firecracker microVM that is destroyed and sanitized upon termination, and Platform Version V2 pins sessions to the originating user identity by default to prevent cross-session data contamination. AgentCore Gateway decouples secrets so agents never hold raw backend credentials; instead, AgentCore Identity handles OAuth 2.0 on-behalf-of token exchange and three-legged OAuth (3LO) user consent (returning JSON-RPC -32042 elicitation errors when user authorization is missing), propagating both agent and caller claims downstream. Every MCP tool invocation passes deterministically through Cedar RBAC/ABAC rules—capable of inspecting input parameters such as restricting deployments to staging—alongside optional OPA Rego temporal policies and Bedrock Guardrails for PII anonymization or hard blocking. The security trade-off is configuration rigidity: a single AgentCore Runtime version supports either IAM SigV4 or JWT authentication, not both simultaneously, forcing teams that serve both internal IAM callers and external JWT users to deploy separate runtime versions.

### **Performance and Latency**

In-process agents incur zero inter-service network serialization, zero gateway proxy hops, and zero per-session VM provisioning overhead; execution latency is governed primarily by foundation model inference and local data access. Distributing an agent across AgentCore introduces measurable platform latency. According to an AWS re:Post technical article analyzing AgentCore Runtime, cold starts occur when no pre-initialized microVM exists for a session, combining platform-managed overhead (provisioning the microVM and pulling container layers up to 2 GB on V1 or restoring snapshots up to 10 GB on V2) with application initialization (importing modules, instantiating clients, and registering tools). In AWS's latency comparison, serving requests from pre-warmed sessions reduced average latency by approximately 90% relative to cold starts—lowering average latency from ~2.9 seconds to ~250 ms, median (p50) latency from ~2.9 seconds to ~200 ms, and tail (p99) latency from >4.9 seconds to <500 ms. Platform Version V2 mitigates concurrency- and image-size-dependent cold starts by restoring microVMs from prepared environment snapshots rather than pulling container layers on demand, though preparing those snapshots extends runtime create and update operations from seconds to minutes. Beyond startup delay, every remote tool invocation traverses a multi-stage Gateway pipeline spanning authentication, Cedar policy evaluation, request interceptor Lambdas, Guardrails, target invocation, response interceptors, and output Guardrails. Chaining multiple distributed agents synchronously compounds these network and inference delays

<!-- Page 5 -->

##### across every hop.

### **Reliability and Failure Modes**

Embedded agents share fate with their host domain service: a memory leak in an agent framework, a blocking loop, or an unhandled dependency spike can degrade deterministic business APIs co-located in the same process. Conversely, embedded agents avoid network partitions between reasoning logic and domain state and can participate directly in local database or Aggregate consistency transactions.

Distributed agents achieve superior blast-radius containment. Under AgentCore's Workstream cell blueprint, Runtime, Memory, and Gateway failures or rollbacks remain isolated to a single team or domain boundary, while Gateway model endpoints support automatic fallback when an underlying foundation model is throttled. However, distribution introduces new stateful and coordination failure modes. AgentCore sessions terminate after a default 15 minutes of inactivity (configurable between 60 seconds and 8 hours) or upon reaching the hard 8-hour lifetime cap, destroying all ephemeral microVM state; workflows that fail to persist intermediate context into managed Memory or external storage suffer silent state loss. In synchronous multi-agent pipelines, non-deterministic hallucinations upstream propagate unchecked unless architects introduce balancing feedback loops—such as validation agents acting as cognitive circuit breakers—or decouple stages via Event-Driven Architecture (EDA) so failed agents allow events to queue rather than crashing callers.

### **Scalability**

Embedding an agent couples its scaling unit to the domain application. Because agentic workflows spend substantial wall-clock time waiting on streaming LLM inference and multi-turn tool calls, scaling a stateful domain cluster—such as a transactional JVM service—merely to hold open agent sessions wastes compute provisioned for high-throughput deterministic logic. AgentCore decouples execution economics and scaling granularity from domain backends. Runtime microVMs scale CPU to zero during I/O wait, billing only for active vCPU-seconds ( 0. 1276𝑝𝑒𝑟𝑣𝐶𝑃𝑈−ℎ𝑜𝑢𝑟)𝑎𝑛𝑑𝑝𝑒𝑎𝑘𝑚𝑒𝑚𝑜𝑟𝑦( 0.0169 per GB-hour, 128 MB minimum, per October 2026 US East rates cited in a third-party engineering breakdown), while supporting sessions up to 8 hours without pinning domain application threads. At the integration tier, EDA-coupled or Gateway-fronted tool backends—such as stateless AWS Lambda functions or ECS-hosted MCP servers—scale independently according to tool load rather than agent conversation concurrency.

### **Maintainability**

When an agent operates within a single Bounded Context, maintaining its prompts, domain models, Value Objects, and tools in one repository preserves a unified Ubiquitous Language and reduces semantic drift. Software practitioners report that simply unifying terminology and cleaning up domain naming inside a single codebase measurably improves agent reliability without changing the underlying foundation model.

Distributing agents improves maintainability primarily when many agents share many tools across organizational boundaries. Without a central mediation layer, M agents connecting directly to N tools create an M × N matrix of duplicated authentication, retry logic, and schema glue. AgentCore Gateway collapses this surface to M + N, allowing tool providers and agent

<!-- Page 6 -->

teams to evolve independently, resolving tool-naming collisions, and enabling co-deployed tools to be promoted to shared enterprise Gateways via infrastructure configuration alone. Yet splitting a cohesive domain prematurely degrades maintainability: teams must coordinate cross-repository versioning, schema registries, and coupled prompt-to-parser updates across network seams.

### **Testability**

No independent quantitative benchmarks comparing test suite execution speed or defect escape rates between embedded and distributed agents are available in the source evidence. Structurally, embedded agents enable rapid in-process verification: engineers can mock model calls or run integration tests directly against in-memory domain Aggregates and local test databases without provisioning cloud control planes.

Testing distributed AgentCore workloads introduces substantial harness complexity. While the AgentCore Starter Toolkit and OpenTelemetry tools—such as local Developer UIs and Weaver live-checks validating emitted spans against GenAI semantic convention registries—support local verification, full integration testing must exercise container builds or minutes-long V2 environment snapshots, Cognito Dynamic Client Registration (DCR) shims, 3LO consent flows, and Cedar/OPA authorization rules. To prevent production outages from overly strict authorization rules, AWS recommends multi-phase policy rollout using shadow logging (log_only_decision[span_137](start_span)[span_137](end_span)_flipping_policies) before promoting Cedar policies and Guardrails from audit mode to active enforcement.

### **Observability**

In-process agents instrumented with OpenTelemetry GenAI semantic conventions emit invoke_agent (INTERNAL), chat, and

execute_[span_138](start_span)[span_138](end_span)tool spans directly inside the host domain trace, preserving unified correlation between LLM reasoning steps, token consumption (gen_ai.client.token.usage), operation duration, and downstream database or domain events. Content capture (gen_ai.input.messages) must be gated carefully to avoid PII leakage and oversized span payloads.

Distributed AgentCore deployments provide fleet-wide governance telemetry out of the box, streaming OpenTelemetry spans to CloudWatch (aws/spans), aggregating cross-account signals into CloudWatch Observability Access Manager (OAM) sinks, and recording caller principals, matched Cedar policy IDs, guardrail flags, and CloudTrail audit records. However, distribution fragments execution across microVMs, Gateway interceptors, and remote Lambda or MCP targets, requiring strict trace-context propagation across asynchronous and 3LO boundaries. Moreover, as a June 2026 technical review of agent tracing emphasizes, structural span trees cannot verify semantic correctness: an execute_tool span reports HTTP 200 whether the agent fetched the right file or the wrong one, and a looping or jailbroken agent generates clean, structurally valid traces that look identical to healthy runs without separate semantic turn evaluation.

|Quality Attribute|Embedded In-Process<br>Advantage|Distributed AgentCore<br>Advantage|Critical Distributed Risk|
|---|---|---|---|
|Security|Simple single-boundary|<br>Firecracker microVM|Single-auth constraint|
||trust;native domain|isolation;zero-trust|per Runtime version|

<!-- Page 7 -->

|Quality Attribute|Embedded In-Process<br>Advantage|Distributed AgentCore<br>Advantage|Critical Distributed Risk|
|---|---|---|---|
||invariant enforcement.|3LO/IdP delegation;<br>external<br>Cedar/Guardrails.|(IAM or JWT, not both).|
|Performance and<br>Latency|Zero network hops; no<br>microVM cold starts (~0<br>ms platform tax).|<br>Pre-warmed pools and<br>V2 snapshots cut cold<br>starts (~250 ms avg vs<br>~2.9 s cold).|Multi-hop A2A<br>inference latency tax;<br>Gateway/Interceptor<br>hops.|
|Reliability|Local consistency<br>boundaries; no<br>inter-service network<br>partitions.|Cell/microVM<br>blast-radius isolation;<br>Gateway model<br>fallback.|Default 15-min idle /<br>8-hr max termination<br>wipes unpersisted<br>microVM state.|
|Scalability|Zero extra<br>infrastructure for<br>low-volume<br>synchronous<br>workloads.|CPU scales to zero on<br>I/O wait; independent<br>scaling of tools and<br>long sessions.|Warm-pool<br>management required<br>to prevent tail latency<br>spikes under burst<br>load.|
|Maintainability|Single codebase and<br>Ubiquitous Language;<br>low semantic drift.|M + N Gateway<br>decoupling;<br>independent release<br>and rollbackper cell.|Distributed monolith<br>lockstep across implicit<br>prompt contracts.|
|Testability|Fast local unit and<br>integration tests agains<br>real domain models.|t<br>Shadow policy<br>promotion<br>(log_only_decision_flip<br>ping_policies); OTel<br>Weaver checks.|Minutes-long V2<br>snapshot builds; heavy<br>OAuth/Gateway/Cedar<br>harnesses.|
|Observability|Native unified trace<br>linking invoke_agent<br>directly to domain code|.<br>Fleet-wide CloudWatch<br>OAM sinks, CloudTrail<br>audit, and per-principal<br>cost tracking.|<br> <br>CloudWatch trace/log<br>ingestion cost;<br>structural spans miss<br>semantic loops.|

## **Complexity, Coupling, Operational Overhead, and Mandated Distribution Failure Modes**

Mandating distributed agent infrastructure for workloads that do not require it forces domain teams to absorb substantial organizational, architectural, and financial overhead. At the enterprise governance layer, operating a production distributed platform demands extensive surrounding infrastructure contracts. AWS's Enterprise Agentic AI Platform Blueprint for AgentCore spans four AWS account layers—Management and Governance, Security/Audit/Observability, Platform Control Plane, and isolated Workstream Fleet Cells—requiring AWS Organizations guardrails, IAM Identity Center, shared Inference Gateways, AWS Agent Registry entries, customer-managed KMS keys, CloudWatch OAM sinks, and budget alerts. Even retiring a single agent requires scripted teardown in strict dependency order—revoking Platform alias grants first, then Workstream Gateway and tool roles, then Runtime, Memory, and application resources—to avoid orphaned permissions or zombie tools. Centralized AI/ML operating models quickly become delivery bottlenecks as use

<!-- Page 8 -->

cases proliferate, while unstandardized decentralization leads to policy drift and cost opacity; consequently, enterprises gravitate toward a federated platform model whose fixed governance overhead pays off primarily at multi-team scale.

Distribution also introduces hard-to-reverse design-time coupling traps. On AgentCore Gateway, selecting between IAM SigV4 authentication (optimal when agent and tools share a team and trust boundary) and Cognito-based OAuth client isolation (optimal when tools are operated by independent teams) touches agent code, Gateway configuration, and downstream service authentication simultaneously, making post-launch migration costly. Furthermore, Gateway networking constraints—specifically requiring HTTPS endpoints for MCP servers and restricting VPC Endpoint access to Lambda targets—can compel teams to wrap existing internal domain APIs in extra proxy or Lambda shims solely to satisfy platform topology requirements. Financially, unnecessary distribution layers platform fees on top of foundation model token spend. Based on October 2026 US East rates compiled by a third-party cloud engineering summary and AWS gateway examples, distributed execution adds Gateway invocation fees ( 5𝑝𝑒𝑟𝑚𝑖𝑙𝑙𝑖𝑜𝑛𝐼𝑛𝑣𝑜𝑘𝑒𝑇𝑜𝑜𝑙𝑐𝑎𝑙𝑙𝑠), 𝑠𝑒𝑚𝑎𝑛𝑡𝑖𝑐𝑡𝑜𝑜𝑙𝑠𝑒𝑎𝑟𝑐ℎ𝑎𝑛𝑑𝐶𝑒𝑑𝑎𝑟𝑝𝑜𝑙𝑖𝑐𝑦𝑎𝑢𝑡ℎ𝑜𝑟𝑖𝑧𝑎𝑡𝑖𝑜𝑛( 25 per million evaluations each), short-term and long-term Memory ingestion, storage, and retrieval charges, and CloudWatch trace ( 0. 35/𝐺𝐵)𝑎𝑛𝑑𝑙𝑜𝑔( 0.50/GB) ingestion. While pure Gateway and Policy fees remain modest at moderate volume—an AWS example estimates roughly 17𝑝𝑒𝑟𝑚𝑜𝑛𝑡ℎ𝑓𝑜𝑟50𝑑𝑒𝑣𝑒𝑙𝑜𝑝𝑒𝑟𝑠𝑒𝑥𝑒𝑐𝑢𝑡𝑖𝑛𝑔572, 000𝑜𝑝𝑒𝑟𝑎𝑡𝑖𝑜𝑛𝑠—𝑚𝑎𝑖𝑛𝑡𝑎𝑖𝑛𝑖𝑛𝑔𝑝𝑟𝑒−𝑤𝑎𝑟𝑚𝑒𝑑𝑚𝑖𝑐𝑟𝑜𝑉𝑀𝑝𝑜𝑜𝑙𝑠𝑡𝑜𝑠𝑢𝑝𝑝 350/month for a 2-OCU floor), and absorbing token inflation across A2A serialization boundaries erode economics for simple single-domain assistants.

When distribution is mandated prematurely rather than earned through architectural need, four failure modes routinely appear. First, premature context splitting before domain seams stabilize pushes teams to expose raw database tables or generic CRUD wrappers over MCP instead of encapsulated Aggregate operations, leading directly to practitioner-reported incidents such as agents dropping tables or firing wrong webhooks. Second, cold-start and timeout impedance mismatches surface when low-latency domain APIs absorb multi-second cold starts or lose conversational state unexpectedly at the default 15-minute idle timeout. Third, the friction of implementing OAuth 2.0 DCR shims and SSO consent portals for internal single-domain workflows encourages teams to fall back to static machine-to-machine (M2M) secrets, reintroducing confused-deputy risks. Fourth, regional availability constraints for managed Gateway and Guardrail features alongside minutes-long V2 snapshot rebuilds slow everyday domain iteration.

## **Practical Decision Framework and Evolutionary Architecture**

Choosing between an embedded domain agent and a distributed platform service requires evaluating concrete architectural forces rather than following rigid infrastructure mandates. An **embedded, in-process architecture** —built with SDKs such as Strands Agents or Spring AI inside the owning domain service—is the sound default when an agent operates inside a single Bounded Context, serves short-lived synchronous requests aligned with the host service's scaling profile, invokes deterministic domain Aggregates rather than external SaaS APIs, and runs within a single trusted caller scope. In this regime, distribution introduces unnecessary architectural complexity.

A **distributed, independently managed architecture** —exemplified by AWS Bedrock AgentCore—is architecturally justified when one or more structural drivers apply. Cross-context

<!-- Page 9 -->

or enterprise-wide orchestration justifies distribution when workflows span multiple Bounded Contexts with distinct Ubiquitous Languages (such as an airline disruption agent coordinating Operations, Reservations, and Customer contexts) or connect M agents across N shared tools. Multi-tenant and user-delegated zero-trust requirements justify distribution when external tenants demand silo, pool, or bridge isolation, five-level memory partitioning, and OAuth 3LO user-delegated token exchange across corporate identity providers. Untrusted execution and externalized compliance perimeters justify distribution when agents execute generated code, browse untrusted web pages, or require deterministic Cedar/OPA authorization and Bedrock Guardrails enforced outside application code. Finally, asymmetric scaling justifies distribution when long-running sessions (up to 8 hours) must scale compute to zero during LLM I/O wait or isolate crash blast radii from latency-sensitive transactional APIs.

|Primary Architectural Driver<br>|Recommended Placement|Rationale and Concrete Pattern|
|---|---|---|
|Single Bounded Context;<br>synchronous domain<br>augmentation; sub-second SLA<br>|<br>Embedded in-process|Run Strands or Spring AI inside<br>the domain service; expose<br>Aggregate methods as local<br>tools; emit OTel INTERNAL<br>spans.|
|Small domain team; shared<br>stack for agent and custom<br>tools; unclear seams<br> <br>|Embedded or single-stack<br>co-deployed|Avoid premature context<br>splitting; if hosted on<br>AgentCore, co-deploy agent<br>and tools in one stack using<br>IAM auth.|
|Cross-context workflow;<br>asynchronous human or agent<br>timelines<br> <br>|Distributed (EDA plus Managed<br>Runtime)|<br>Decouple contexts via Domain<br>Events and EDA to avoid<br>synchronous distributed<br>monolith chains and latency<br>compounding.|
|Many agents calling shared<br>enterprise APIs, SaaS, and<br>on-prem systems<br>|Distributed (Gateway Hub)|Use AgentCore Gateway and<br>Cognito per-agent clients to<br>collapse M × N integrations into<br>M + N with centralized audit.|
|Regulated data, PII, or high-risk<br>mutations needing provable<br>governance<br> <br>|<br>Distributed (Externalized Policy<br>Perimeter)|<br>Enforce deterministic Cedar<br>parameter rules, OPA temporal<br>controls, and Bedrock<br>Guardrails outside agent code.|
|Arbitrary code execution or web<br>navigation<br> <br>|<br>Distributed (Sandboxed<br>Runtime)|Offload to AgentCore Code<br>Interpreter or Browser<br>Firecracker microVMs; avoid<br>running inside domain hosts.|

To avoid both under-protecting domain systems and over-engineering early agent deployments, architects should apply a disciplined evolutionary progression:

1. Model the domain first by establishing Bounded Contexts, standardizing the Ubiquitous Language, and encapsulating business invariants behind Aggregate operations and Value Objects before authoring prompts.

2. Start embedded with standard telemetry by implementing the initial agent in-process using framework-agnostic SDKs (such as Strands Agents or Spring AI) and instrumenting it immediately with OpenTelemetry GenAI semantic conventions (invoke_agent, chat,

<!-- Page 10 -->

execute_tool).

3. Constrain the tool surface by exposing narrow, domain-validated capabilities (such as apply_discount or get_customer) rather than generic database or HTTP execution tools, limiting confused-deputy exposure even while in-process.

4. Extract to distributed infrastructure only on explicit boundary triggers—migrating to AgentCore Runtime and Gateway when cross-team tool sharing, multi-tenant memory isolation, 3LO credential delegation, or long-running microVM scaling demands it, and promoting co-deployed tools onto a shared Gateway without rewriting domain logic.

5. Pair distribution with asynchronous decoupling and semantic evaluation by replacing brittle synchronous agent chains with Event-Driven Architecture, adding balancing validation loops for non-deterministic error recovery, and pairing OpenTelemetry span trees with semantic turn evaluation to catch reasoning loops and policy drift.

#### **Works cited**

1. Building an Agentic AI Platform on Amazon Bedrock AgentCore - AWS, https://aws.amazon.com/blogs/machine-learning/building-an-agentic-ai-platform-on-amazon-bed rock-agentcore/ 2. Why Your AI Architecture Is at Risk of Becoming a Distributed Monolith, https://medium.com/@juaneto/from-micro-services-to-micro-agents-why-your-ai-architecture-isat-risk-of-becoming-a-distributed-40939d86c779 3. The Infrastructure Layer Every Agent Platform Needs First,

https://builder.aws.com/content/3CwQbrhAB1maerkpU06lL04ovbP/aws-bedrock-agentcore-the-i nfrastructure-layer-every-agent-platform-needs-first 4. AI agent frameworks & building blocks - AWS,

https://aws.amazon.com/marketplace/build-learn/ai-agent-learning-series/agent-frameworks-buil ding-blocks 5. How to Deploy AI Agents in Java Enterprise Applications,

https://dev.to/myexamcloud/how-to-deploy-ai-agents-in-java-enterprise-applications-a-must-kno w-guide-for-software-and-ai-4gki 6. Your agent keeps using that word ... - DEV Community, https://dev.to/aws/your-agent-keeps-using-that-word--4g36 7. Domain-Driven Design in the AI Era: Why Bounded Contexts Matter, https://www.buzzsoftware.ro/en/articles/ddd-in-the-ai-era 8. Domain-Driven Design Explained: From Ubiquitous Language to AI,

https://www.devoteam.com/expert-view/domain-driven-design-explained-for-software-architects/ 9. Building multi-tenant agents with Amazon Bedrock AgentCore - AWS,

https://aws.amazon.com/blogs/machine-learning/building-multi-tenant-agents-with-amazon-bedr ock-agentcore/ 10. How Domain-Driven Design Unlocks the Power of Agentic AI Systems, https://builder.aws.com/content/2zekpyfAR8iOjHq8OElYPB61kuq/transforming-travel-how-doma in-driven-design-unlocks-the-power-of-agentic-ai-systems 11. AgentCore Pricing 2026: Runtime, Gateway & Memory Rates,

https://devopsity.com/blog/amazon-bedrock-agentcore-architecture-components-and-pricing/ 12. Securing Autonomous AI Agents with Strands Box and Amazon, https://builder.aws.com/content/3NH6vJBfo8AYY2hBSpt1gHgCLzV/securing-autonomous-ai-ag ents-with-strands-box-and-amazon-bedrock-agentcore 13. What AI Agent Governance Is Doing to Pre-Sales Conversations,

https://builder.aws.com/content/3JLKa8Ly29Cy7mM0vRp7ZdGHDGB/from-autonomy-to-authorit y-what-ai-agent-governance-is-doing-to-pre-sales-conversations 14. Amazon Bedrock AgentCore Policy - Secure your "MCP Server,

https://builder.aws.com/content/36PsEgUicNZiNIQTia3Zx7gSDqD/amazon-bedrock-agentcore-p olicy-secure-your-mcp-servertools-of-your-agents-using-nlp 15. Govern AI agent tool access

<!-- Page 11 -->

with Amazon Bedrock AgentCore,

https://aws.amazon.com/blogs/machine-learning/govern-ai-agent-tool-access-with-amazon-bedr ock-agentcore-gateway/ 16. Beware the distributed monolith: Why Agentic AI needs Event-Driven,

https://technode.global/2025/09/22/beware-the-distributed-monolith-why-agentic-ai-needs-event -driven-architecture-to-avoid-a-repeat-of-the-microservices-disaster/ 17. Microservices and the First Law of Distributed Objects - Thoughtworks,

https://www.thoughtworks.com/insights/blog/microservices-and-first-law-distributed-objects 18. Building Production-Ready Agentic AI Applications on AWS with,

https://builder.aws.com/content/3JY9oQ9IvQgO1NJST91ahhUX7FQ/building-production-readyagentic-ai-applications-on-aws-with-amazon-bedrock-agentcore 19. Adding a Cost-Optimized Semantic Layer to a Transactional Data,

https://builder.aws.com/content/32BtHBmIWQ1sIfMI9jfMZbX0yYq/adding-a-cost-optimized-sem antic-layer-to-a-transactional-data-store-with-amazon-s3-vectors-and-strands-agents 20. How Creating a Ubiquitous Language Ensures AI Builds What You,

https://www.danielschleicher.com/software/engineering,/ai,/spec-driven/development/2026/01/0 4/removing-ambiguity-with-spec-driven-development.html 21. DDD and AI Agents: A Practical Guide - YouTube, https://www.youtube.com/watch?v=HcubR_pWDpk 22. Semantic Conventions for GenAI agent and framework spans - GitHub,

https://github.com/open-telemetry/semantic-conventions-genai/blob/main/docs/gen-ai/gen-ai-ag ent-spans.md 23. OpenTelemetry GenAI semantic conventions - Genkit, https://genkit.dev/docs/python/observability/otel-genai-semantic-conventions/ 24. Inside the LLM Call: GenAI Observability with OpenTelemetry, https://opentelemetry.io/blog/2026/genai-observability/ 25. Architecting Enterprise grade Multi‑Agent AI with AWS Strands,

https://dev.to/sreeni5018/architecting-enterprise-grade-multi-agent-ai-with-aws-strands-amazonbedrock-agentcore-4o93 26. Before You Ship AI Agents at Enterprise Scale, Get the Foundations,

https://builder.aws.com/content/3CwHozu5zp3UUsCWW4qL0eQMfMN/before-you-ship-ai-agent s-at-enterprise-scale-get-the-foundations-right 27. Amazon Bedrock AgentCore Explained: Architecture, Components, https://www.youtube.com/watch?v=6cfTtKCFMlA 28. Secure autonomous AI agents with Zero Trust and OAuth 2.0,

https://developer.ibm.com/articles/securing-ai-agents/ 29. #amazon-bedrock-agentcore | Topic | Learn - AWS Builder Center,

https://builder.aws.com/learn/topics/amazon-bedrock-agentcore?tab=article 30. Move your AI agents from proof of concept to production with ... - AWS,

https://aws.amazon.com/blogs/machine-learning/move-your-ai-agents-from-proof-of-concept-toproduction-with-amazon-bedrock-agentcore/ 31. Building an Agent Harness for OTel Instrumentation with GenAI,

https://opentelemetry.io/blog/2026/agent-harness-genai-instrumentation/ 32. Agent Tracing (2026): OpenTelemetry Spans + Tools - Morph, https://www.morphllm.com/agent-tracing
