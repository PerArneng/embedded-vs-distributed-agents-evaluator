---
source_file: "Architecting Enterprise AI Agents.pdf"
source_path: "temp/raw-research/embedded_vs_distributed_ai_agents_research/Architecting Enterprise AI Agents.pdf"
pages: 15
ocr_pages: 15
empty_pages: 0
chars: 9360
words: 1277
extracted_at: "2026-12-16T10:25:53Z"
extractor: "pymupdf4llm+apple-vision-ocr"
---

<!-- Page 1 (ocr) -->

TECHNICAL WHITE PAPER // ARCHITECTURAL FRAMEWORK
Architecting Enterprise Al Agents
Overcoming the Distributed Default: A framework for execution boundaries,
latency math, and platform mandates.
BOUNDED CONTEXT
AI AGENT
NODE
LOCAL EXECUTION
LOOP (≤ 10ms)
EXECUTION BOUNDARY /
PLATFORM BOUNDARY
LATENCY THRESHOLD
EXCEEDED
REJECTED
DISTRIBUTED PATH
PROHIBITED
DISTRIBUTED HOP
• Gamini Notebook

<!-- Page 2 (ocr) -->

The industry defaults to distributed deployment by mistaking
agent orchestration for model inference
The Assumption
The Reality
Foundation
Model Cloud
Model inference is always remote.
But agent orchestration does not have to be.
API
Distributed Microservice
Overhead
High-Latency WAN /
Network Overhead
Agent Platform
Foundation
Model Cloud
(Remote Inference)
Single outbound API call
Enterprise Domain
Enterprise
Domain
Complex
Cross-Boundary RPCs
Zero cross-network
overhead
Agent Loop
(Local Orchestration)
Prompts, Context,
Memory & Tool Routing
Secure, co-located
execution
Enterprise platforms are driving organizations toward managing Al agents as independent, distributed microservices.
But an agent loop executing prompts and routing tool calls is fundamentally application orchestration-not a foundation model.
A Gemini Notebook

<!-- Page 3 (ocr) -->

Separating an agent from its domain data triggers an immediate
Microservice Premium
FOWLER'S FIRST LAW
Network Boundary
Fowler's First Law:
Don't distribute your objects
Agent Loop
Domain Database
GG "Distribution does not reduce
essential complexity. It moves it
and adds accidental complexity."
- Waldo et al. (1994)
Distributed Across Network
The Network Tax
Serialization, gateway hops, and
microVM cold-starts.
The Failure Tax
Timeouts, idempotency
requirements, and compensating
sagas.
The Coupling Tax
Prompt-to-parser implicit contracts
lock deployments together.
A Gemini Notebook

<!-- Page 4 (ocr) -->

Deconstructing the agent architecture reveals
four separate placement decisions
Organizations often treat
"deploying an agent" as a
single decision. Structurally,
it is four.
The critical choice is not
where the foundation model
lives, but whether the
orchestration loop and the
domain tools share a
process and a transaction
boundary.
Model Inference
-ALÈ
Always Remote
Agent Loop
(Plan → Act → Observe)
The True
Architectural
Choice
Domain Tools / Logic
Domain Owned
State & Memory
Consistency
Boundary
A Gemini Notebook

<!-- Page 5 (ocr) -->

Strategic Domain-Driven Design dictates that natural language
orchestration belongs inside the bounded context
Embedded (Cohesive & Safe)
Shared Process & Transaction Space
Bounded Context
Domain Boundary
Distributed (Confused Deputy Risk)
Network-Partitioned Execution
Remote microVM
Confused Deputy Risk
Agent Node
Orchestration
Shared Transaction
Boundary
In-Memory / Safe
Aggregate Root
Business Entity
Agent Node
Orchestration
Network Boundary
(Untrusted Hop)
Domain API
HTTP endpoints
Strongly-typed
Aggregate operations
• Zero network hop
• Guaranteed consistency
Ambiguous natural
language over network
• Generic CRUD exposure
• Insecure delegation risk
Because natural language is inherently ambiguous, agents operating across network boundaries risk hallucinating
intent or exposing generic CRUD tools. Embedded agents consume strongly-typed Aggregate operations.
A Gemini Notebook

<!-- Page 6 (ocr) -->

Evaluating the topologies across standard architecture quality
attributes heavily favors embedded defaults
Quality Attribute
Performance / Latency
Reliability
Maintainability
Scalability
Security
Embedded (In-Process)
Winner (Microseconds)
Winner (Local ACID)
Winner (Single deploy)
Tied to host scale
Blast radius = host
Distributed (Managed Platform)
Adds network & startup tax
Partial failure risks
Requires versioned contracts
• Winner (Scales to zero)
• Winner (MicroVM isolation)
For an agent acting on a single bounded context, distribution acts as a tax on performance and reliability without
improving maintainability. Platforms shine primarily for multi-tenant isolation.
A Gemini Notebook

<!-- Page 7 (ocr) -->

The Latency Tax: Distribution adds seconds of overhead to
every reasoning task
Embedded Path: Total ~6.0s
Model Inference (6.0s)
In-process tools (0.03s)
+4.3s latency tax (+71%)
Distributed Path: Total ~6.7s to 10.5s
MicroVM Startup
(1.9s)
Model Inference (6.0s)
6x Gateway + Identity +
Policy Hops (2.4s)
Os
2s
4s
6s
8s
10s
12s
In a First-Notice-of-Loss triage requiring 6 domain tool calls,
physical separation introduces up to a 75% latency penalty. The
more tools an agent uses, the worse the architecture performs.
A Gemini Notebook

<!-- Page 8 (ocr) -->

The Availability Tax: A service cannot be more available than
the intersection of its critical dependencies
Embedded Path (In-Process)
Domain
99.95%
Model
99.9%
→ 99.85%
Uptime
Domain (99.95%) × Model (99.9%) = 99.85% Uptime
+90 extra minutes of
downtime per month
99.85% vs 99.65% availability drop
Distributed Path (Managed Platform / Remote Services)
Domain
99.95%
Runtime
99.95%
Gateway
99.95%
Identity
99.95%
Policy
99.95%
Model
99.9%
=
99.65%
Uptime
Domain (99.95%) × Runtime (99.95%) × Gateway (99.95%) × Identity (99.95%) × Policy (99.95%) × Model (99.9%) = 99.65% Uptime
Each remote architectural component added to the execution path multiplies the probability of partial failure.
Distributed agents require complex saga compensations for basic multi-step operations.
A Gemini Notebook

<!-- Page 9 (ocr) -->

Network boundaries introduce irreducible stateful and
coordination failure modes
The Local Guarantee (Embedded)
v Local ACID transactions
/ Shared fate with domain
• Compile-time contract drift detection
The Distributed Hazard (Platform)
• Unknown Outcomes: Agent-to-domain timeouts
require idempotency keys.
• State Divergence: Agent memory out of sync with
domain DB after 15-minute microVM timeouts.
• Session Crosstalk: Instances require manual
backend session-to-user binding.
Without stringent design interventions-transactional outboxes, server-generated session IDs, and dedicated
compensation logic-distributed agents suffer from silent state loss and non-deterministic hallucinations.
A Gemini Notebook

<!-- Page 10 (ocr) -->

Decomposing single domains into multi-agent systems
compounds semantic friction
14 distinct failure modes
(MAST study)
Single-threaded linear agent
15x more tokens consumed
(Anthropic)
Splitting a cohesive task across multiple communicating agents
triggers severe token inflation and inter-agent misalignment.
Multi-agent architectures work best when writes stay single-threaded
inside the bounded context.
" "The simplest way to follow the
principles is to just use a
single-threaded linear agent."
- Walden Yan, Cognition (2025)
A Gemini Notebook

<!-- Page 11 (ocr) -->

Distribute only to solve explicit isolation, scaling, or
boundary requirements
Untrusted Code Execution
Hardware-isolated microVMs for hostile
active content.
Multi-Tenant SaaS
Hard session separation requiring
3-Legged Auth delegation.
Long-Running & Bursty
Sessions
Sessions lasting up to 8 hours that would
starve a transactional domain's thread pool.
Cross-Domain Orchestration
Agents spanning multiple bounded
contexts requiring anti-corruption layers.
Distribution is not a maturity level; it is an extreme mitigation strategy. Moving to managed platforms is
architecturally justified only when specific, testable drivers demand hardware-level sandboxing.
- Gomini Notehook

<!-- Page 12 (ocr) -->

The Agent Topology Decision Engine:
A framework for execution boundaries
• EVALUATION GUIDANCE
Use this gating sequence to
evaluate agent placement.
The first affirmative answer
justifies distributing that
specific concern.
If all answers are no,
embedding is the
architecturally sound default.
Untrusted code/
Hostile content?
No
Hard multi-tenant hardware
isolation required?
No
Spiky load /
Sessions > 1 hour?
No
Acts across ≥2
bounded contexts?
No
Legacy host
(Mainframe/COBOL)?
- No
Yes
Yes
Yes
Yes
Yes
• Default: Embed the Loop inside the Bounded Context
L Distribute Sandbox
(j Distribute Loop
© Distribute Loop
6 Distribute as Process Manager
Distribute via ACL
A Gemini Notebook

<!-- Page 13 (ocr) -->

Logical governance mandates do not require
physical loop relocation
Avoid if possible
Runtime
Caution: Unnecessary relocation
Adopt centrally
AgentCore
Platform
Gateway
Identity
Observability
Governance Plane
Most enterprise mandates aim for consistent identity, audit, and cost control. Because modern agent platforms are
modular, you can embed the orchestration loop inside your domain while centralizing the governance plane.
A Gemini Notebook

<!-- Page 14 (ocr) -->

The Hexagonal Agent Blueprint: Preserving domain
cohesion under central platforms
DOMAIN SERVICE
BOUNDARY
Inbound:
OpenTelemetry routing
to Central Observability
Outbound:
AgentToolPort
Inbound Port
Embedded Agent Loop
inside Domain Service
Enterprise Gateway
(Protected by Central
Cedar Policy)
Local Domain DB
(Transactional Outbox)
If distribution is forced, build seams to keep the decision reversible. Express tools as domain commands, enforce
idempotency keys, keep business state in the domain database, and rely on standard GenAl telemetry.
A Gemini Notebook

<!-- Page 15 (ocr) -->

Standardize security, telemetry, and evaluation.
Do not standardize topology.
Al agents are software. They do not repeal the laws of distributed computing.
Treat generative orchestration as an application capability, earn your network
boundaries, and default to placing reasoning logic where the data lives.
Deploying an agent on a platform replaces the operational burden of the runtime,
not the architectural burden of defining boundaries.
A Gemini Notebook
