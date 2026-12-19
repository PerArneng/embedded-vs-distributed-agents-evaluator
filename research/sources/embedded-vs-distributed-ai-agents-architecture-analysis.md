---
source_file: "Embedded_vs_Distributed_AI_Agents_Architecture_Analysis.pdf"
source_path: "temp/raw-research/embedded_vs_distributed_ai_agents_research/Embedded_vs_Distributed_AI_Agents_Architecture_Analysis.pdf"
pages: 10
ocr_pages: 0
empty_pages: 0
chars: 23326
words: 2893
extracted_at: "2026-12-16T10:25:14Z"
extractor: "pymupdf4llm"
---

<!-- Page 1 -->

Enterprise Domain Systems

Architectural Analysis: Embedded vs Distributed AI Agents

# **Architectural Analysis Embedded AI Agents versus Distributed AI Agents in Enterprise Domain Systems**

Consequences of Distributing AI Agents That Could Otherwise Execute Directly Within Existing Domain Systems

Grounded in Software Architecture Principles, Distributed Systems Theory, and Domain-Driven Design

Practical Example: AWS Bedrock AgentCore versus Agents Executing Directly Within Domain Systems

December 2026

Confidential – Architectural Guidance

Page 1

<!-- Page 2 -->

Enterprise Domain Systems

Architectural Analysis: Embedded vs Distributed AI Agents

## **Table of Contents**

1. Introduction

2. Definitions and Conceptual Framework

3. Architectural Principles and Theory

- 3.1 Fallacies of Distributed Computing

- 3.2 Domain-Driven Design Considerations

- 3.3 Quality Attributes Framework

4. When to Embed versus Distribute AI Agents

5. Impact of Distribution on Architectural Quality Attributes

6. Additional Complexity, Coupling, Operational Overhead and Failure Modes

7. Practical Example: AWS Bedrock AgentCore versus In-Process Domain Agents

8. What Architectural Requirements Justify Distribution

9. Practical Decision Framework

10. Conclusion

11. References and Sources

Confidential – Architectural Guidance

Page 2

<!-- Page 3 -->

Enterprise Domain Systems

Architectural Analysis: Embedded vs Distributed AI Agents

## **1. Introduction**

The rapid adoption of AI agents in enterprise systems has created a critical architectural decision: should agents be embedded within existing domain systems, executing in-process against domain models and data, or should they be deployed as independently managed distributed services?

This analysis examines the consequences of distributing AI agents that could otherwise execute directly within an existing domain system, particularly when distribution is mandated by organizational preference, vendor pressure, or platform strategy rather than driven by genuine architectural requirements. The analysis is grounded in established software architecture principles, the Fallacies of Distributed Computing (Deutsch et al.), Domain-Driven Design (Evans), and quality attribute trade-off analysis.

As a concrete example, we contrast AWS Bedrock AgentCore—a managed, serverless platform that hosts agents in isolated microVMs with supporting services for memory, identity, gateway, and observability—against agents that execute directly within domain system processes.

The goal is a balanced comparison and a practical decision framework that helps architects determine when distribution adds essential capability and when it constitutes unnecessary architectural complexity.

## **2. Definitions and Conceptual Framework**

### **Embedded AI Agents**

Embedded agents execute within the process space (or closely coupled process boundary) of an existing domain system. They have direct, in-memory access to domain objects, aggregates, repositories, and application services. Model invocations may still be remote (e.g., to a foundation model endpoint), but the agent’s reasoning loop, tool use against domain capabilities, state management, and decision logic reside inside the domain boundary. Communication with the rest of the domain system is via ordinary method calls, not network protocols.

### **Distributed AI Agents**

Distributed agents run as independently deployed and managed services. Interaction with domain systems occurs exclusively over the network (synchronous APIs, asynchronous messaging, or agent protocols such as MCP). The agent owns its own lifecycle, scaling, identity, memory, and observability stack. AWS Bedrock AgentCore exemplifies this pattern: agents run in isolated Firecracker microVMs with dedicated session isolation, while domain systems are reached through the AgentCore Gateway or custom tool integrations.

The distinction is not whether the foundation model call is remote (both approaches typically call remote models) but whether the agent’s control loop, domain interaction, and state are co-located with the domain system or separated by a network boundary.

## **3. Architectural Principles and Theory**

### **3.1 Fallacies of Distributed Computing**

L. Peter Deutsch and colleagues at Sun Microsystems articulated the classic Fallacies of Distributed Computing. These remain foundational when evaluating the distribution of AI agents:

Confidential – Architectural Guidance

Page 3

<!-- Page 4 -->

Enterprise Domain Systems

Architectural Analysis: Embedded vs Distributed AI Agents

- The network is reliable

- Latency is zero

- Bandwidth is infinite

- The network is secure

- Topology doesn’t change

- There is one administrator

- Transport cost is zero

- The network is homogeneous

Distributing an agent that previously executed in-process immediately subjects every interaction with domain data and capabilities to these fallacies. What was a local method call becomes a partial-failure scenario requiring timeouts, retries, circuit breakers, idempotency, and compensating actions. AI agents, which often perform multi-step, stateful reasoning over extended periods, amplify these effects.

### **3.2 Domain-Driven Design Considerations**

Domain-Driven Design emphasizes bounded contexts, aggregates as consistency boundaries, and the strategic alignment of software boundaries with business domains. An embedded agent can operate directly on aggregates within a single transaction or consistency boundary. A distributed agent must cross bounded context boundaries via explicit published language (APIs, events, or tool contracts).

When an agent’s primary responsibility is to reason about and act upon a single domain’s state, embedding preserves the integrity of the bounded context. Distribution is justified when the agent must orchestrate across multiple bounded contexts, when independent evolution is required, or when the agent’s non-functional requirements (isolation, specialized scaling, multi-tenant security) diverge from those of the domain system.

### **3.3 Quality Attributes Framework**

Architectural decisions are evaluated against quality attributes. The analysis below systematically examines security, performance, latency, reliability, maintainability, scalability, testability, and observability—the attributes most affected by the embedded-versus-distributed choice.

## **4. When to Embed versus Distribute AI Agents**

Distribution should be an intentional architectural decision driven by specific requirements, not a default. The following conditions favor embedding; the subsequent conditions favor distribution.

### **Conditions Favoring Embedded Agents**

- The agent’s primary work is deep reasoning and action within a single bounded context or domain system.

- Low latency and high throughput of domain interactions are critical (many tool calls or state inspections per reasoning step).

- Strong consistency or transactional integrity with domain state is required.

- The domain system already provides adequate isolation, identity, and operational controls.

- The team owns both the domain system and the agent logic and prefers a single deployment unit.

- Operational maturity for distributed systems is limited, or the cost of additional infrastructure is unjustified.

- The agent is tightly coupled to evolving domain logic that changes frequently.

Confidential – Architectural Guidance

Page 4

<!-- Page 5 -->

Enterprise Domain Systems

Architectural Analysis: Embedded vs Distributed AI Agents

### **Conditions Favoring Distributed Agents**

- The agent must orchestrate across multiple independent bounded contexts or external systems with different ownership.

- Strong isolation is required between agent sessions or tenants that the domain system cannot provide (e.g., untrusted code execution, multi-tenant data separation).

- Independent scaling, deployment cadence, or technology stack is needed for the agent relative to the domain system.

- Specialized managed capabilities (long-running sessions with microVM isolation, managed memory, identity federation, code interpreter, browser tools) reduce total cost of ownership more than the distribution overhead adds.

- Organizational structure requires separate teams to own agent platforms versus domain systems (Conway’s Law).

- Regulatory or compliance requirements mandate physical or logical separation of agent execution from core domain processing.

- The agent is reused across many domain systems and benefits from a shared platform.

A modular monolith (or modular domain system) with well-defined internal boundaries often provides a pragmatic middle path: agents can be embedded as modules that can later be extracted if distribution becomes necessary.

## **5. Impact of Distribution on Architectural Quality Attributes**

The table below summarizes the typical directional impact of moving from an embedded to a distributed agent architecture. Impacts are not absolute; they depend on implementation quality and specific requirements.

|**Quality Attribute**|**Embedded Agent**|**Distribute**|**d Agent (e.g., AgentCore)**|
|---|---|---|---|
|Security|Trust boundary is the domain system<br>process.<br>Simpler<br>identity<br>propagation. Risk of shared fate with<br>domain vulnerabilities.|Strong<br> <br>microVM).<br>credential<br>(network,<br>Requires c|session<br>isolation<br>(dedicated<br>Managed identity, policy, and<br>vending. Larger attack surface<br>gateway,<br>identity<br>services).<br>areful session-to-user binding.|
|Performance<br>/<br>Latency|In-process calls (microseconds to<br>low milliseconds). No serialization<br>overhead for domain objects. Best<br>for high-frequency tool use.|Network<br>interaction<br>Serializati<br>Acceptabl<br>relative to|round-trips for every domain<br>(milliseconds to tens of ms).<br>on, gateway, and cold-start costs.<br>e when tool use is infrequent<br>model latency.|
|Reliability|Failure modes limited to process and<br>model endpoint. Easier to reason<br>about. Shared fate with domain<br>system.|Additional<br>gateway u<br>partial<br>f<br>patterns.<br>availability|failure modes: network partitions,<br>navailability, session termination,<br>ailures.<br>Requires<br>resilience<br>Managed platform can improve<br>of the runtime itself.|
|Maintainability|Single codebase and deployment.<br>Changes to domain and agent<br>co-evolve<br>easily.<br>Risk<br>of<br>tight<br>coupling.|Separate<br>boundarie<br>(APIs/tool<br>cross-cutti|lifecycles. Clearer ownership<br>s. Requires versioned contracts<br>s). Higher coordination cost for<br>ng changes.|

Confidential – Architectural Guidance

Page 5

<!-- Page 6 -->

Enterprise Domain Systems

Architectural Analysis: Embedded vs Distributed AI Agents

|**Quality Attribute**|**Embedded Agent**|**Distributed Agent (e.g., AgentCore)**|
|---|---|---|
|Scalability|Scales with the domain system. May<br>force over-provisioning if agent load<br>differs from domain load.|Independent scaling. Serverless/microVM<br>model scales to zero or bursts. Better for<br>spiky or multi-tenant agent workloads.|
|Testability|Straightforward unit and integration<br>tests with in-memory domain objects.<br>Easier to mock model responses.|Requires<br>contract<br>testing,<br>integration<br>environments,<br>and<br>handling<br>of<br>non-determinism<br>across<br>network<br>boundaries.<br>Harder<br>end-to-end<br>reproducibility.|
|Observability|Standard application tracing and<br>logging. Agent reasoning may be<br>less visible unless instrumented.|Platform-provided<br>traces,<br>session-level<br>isolation of logs, managed evaluations.<br>Distributed<br>tracing<br>across<br>agent<br>and<br>domain systems is more complex but often<br>better supported.|

Note: Model inference latency typically dominates both approaches. The relative impact of distribution is highest when the agent performs many short domain interactions per reasoning step.

## **6. Additional Complexity, Coupling, Operational Overhead and Failure Modes**

### **Complexity Introduced by Distribution**

- Network communication protocols, serialization formats, and versioning of tool/API contracts.

- Resilience patterns: timeouts, retries with backoff, circuit breakers, bulkheads, and idempotency keys.

- Distributed state management and consistency models (eventual consistency, sagas, compensating transactions).

- Identity propagation and authorization across trust boundaries.

- Session lifecycle management, including recovery after microVM termination or idle timeout.

- Configuration, secrets, and environment management for a separate runtime.

### **Coupling Effects**

While distribution can reduce deployment coupling, it increases temporal and contract coupling. The agent and domain system must agree on the published language of tools or APIs. Changes to domain aggregates that were previously local refactors become cross-team contract changes. AgentCore’s Gateway and MCP model externalize this contract, which can improve discoverability but does not eliminate the coupling.

### **Operational Overhead**

Distributed agents require monitoring of additional components (runtime health, gateway latency, memory service, identity service), additional cost attribution, and often a platform team. Even with a managed service such as AgentCore, organizations still own agent logic, tool definitions, policy, evaluation, and integration with domain systems. The “no infrastructure management” claim applies to the runtime substrate, not to the full operational responsibility.

Confidential – Architectural Guidance

Page 6

<!-- Page 7 -->

Enterprise Domain Systems

Architectural Analysis: Embedded vs Distributed AI Agents

### **Failure Modes Unique to Distribution**

- Partial failure: agent continues after domain system has failed mid-workflow, or vice versa.

- Session termination during long-running reasoning (microVM timeout, memory sanitization).

- Network partition or elevated latency causing agent to make decisions on stale or incomplete information.

- Credential or token expiration during multi-step tool use.

- Cascading failures when many agents call the same domain endpoint under load.

- Data leakage risks if session isolation is misconfigured or session-to-user mapping is not enforced by the client.

## **7. Practical Example: AWS Bedrock AgentCore versus In-Process Domain Agents**

Amazon Bedrock AgentCore is a modular, framework-agnostic platform for building, deploying, and operating agents at scale. Its core services include:

- Runtime / Harness: Serverless execution in isolated Firecracker microVMs (one microVM per session for microVM compute type). Sessions last up to 8 hours (microVMs) or longer on Instances. Memory is sanitized on termination.

- Memory: Short-term conversational memory and long-term extracted knowledge.

- Gateway: Converts APIs, Lambda functions, and existing services into MCP-compatible tools.

- Identity: Inbound authorizers, workload identity, and outbound credential vending (token vault).

- Observability, Evaluations, Policy, Code Interpreter, Browser, and related services.

In the distributed model, an agent hosted on AgentCore reaches domain systems exclusively through network calls (via Gateway or custom tools). Each session receives a dedicated microVM with isolated CPU, memory, and filesystem. This provides strong isolation suitable for multi-tenant or untrusted workloads and removes the need to operate the agent runtime infrastructure.

In the embedded model, the same agent logic (for example, a LangGraph or custom reasoning loop) runs inside the domain system process. It calls domain application services or repositories directly, and still invokes a foundation model endpoint (which may be Bedrock or another provider). Isolation is that of the domain system’s process or container. There is no per-session microVM unless the domain system itself provides one.

### **Comparative Observations**

AgentCore shines when the value of managed isolation, identity, memory, observability, and tool gateway exceeds the cost of network boundaries and platform integration. It is particularly attractive for agents that are reused across systems, require strong session isolation, or benefit from specialized tools (code interpreter, browser). It is less attractive when the agent is a specialized extension of a single domain system that performs frequent, low-latency interactions with that system’s state and when the organization already operates the domain system to a high standard.

Importantly, AgentCore does not remove the need to design the agent’s reasoning logic, tool contracts, or domain integration. It replaces the operational burden of hosting the agent runtime, not the architectural burden of defining boundaries.

Confidential – Architectural Guidance

Page 7

<!-- Page 8 -->

Enterprise Domain Systems

Architectural Analysis: Embedded vs Distributed AI Agents

## **8. What Architectural Requirements Justify Distribution**

Distribution is justified when at least one of the following architectural requirements cannot be adequately met by embedding:

- Independent failure and recovery domains (blast-radius isolation).

- Divergent scaling or resource profiles that would force inefficient over-provisioning of the domain system.

- Multi-tenant or multi-customer isolation stronger than the domain system can provide.

- Independent deployment cadence required by organizational structure or risk profile.

- Need for specialized runtime capabilities (long-lived isolated sessions, sandboxed code execution, managed credential vending) that are expensive to build and operate in-house.

- Reuse of the same agent across multiple domain systems with different technology stacks.

- Compliance or regulatory mandates for separation of duties or processing environments.

Distribution constitutes unnecessary architectural complexity when none of the above requirements exist and the primary drivers are platform preference, “cloud-native” ideology, vendor marketing, or the assumption that agents must be distributed because models are remote. In such cases, embedding (or a modular monolith) typically yields better latency, simpler reliability, lower operational cost, and faster evolution of domain-specific agent behavior.

## **9. Practical Decision Framework**

Use the following questions in sequence. Stop at the first clear “yes” that points to a recommendation.

#### **_1. Does the agent primarily reason and act within a single bounded context that the team owns?_**

Yes → Prefer embedding (or modular embedding). Continue only if other factors override.

#### **_2. Are low-latency, high-frequency interactions with domain state required?_**

Yes → Strongly prefer embedding. Distribution adds measurable latency on every tool call.

#### **_3. Is strong per-session or per-tenant isolation required that the domain system cannot provide?_**

Yes → Distribution (or a dedicated isolated runtime) is justified.

#### **_4. Must the agent orchestrate across multiple independently owned systems or bounded contexts?_**

Yes → Distribution is natural; the agent becomes an application-level orchestrator.

#### **_5. Do scaling, deployment cadence, or technology needs of the agent diverge significantly from the domain system?_**

Yes → Distribution enables independent evolution.

#### **_6. Does a managed platform (e.g., AgentCore) provide specialized capabilities whose build-and-operate cost exceeds the distribution overhead?_**

Yes → Distribution on the managed platform is economically rational.

Confidential – Architectural Guidance

Page 8

<!-- Page 9 -->

Enterprise Domain Systems

Architectural Analysis: Embedded vs Distributed AI Agents

#### **_7. Is the organization operationally mature enough to run distributed systems (observability, resilience, contract management)?_**

No → Prefer embedding until maturity improves. Premature distribution increases risk.

#### **_8. Are the drivers primarily non-architectural (mandate, platform strategy, preference)?_**

Yes → Challenge the decision. Document the quality-attribute trade-offs explicitly.

Recommended default: Start with an embedded or modularly embedded agent when the agent is an extension of a domain system. Extract to a distributed agent (managed or self-hosted) only when a concrete requirement from the list above cannot be satisfied otherwise. Re-evaluate periodically as requirements, team structure, and operational maturity evolve.

## **10. Conclusion**

Distributing AI agents that could execute within existing domain systems is not a neutral choice. It introduces the classic challenges of distributed systems—partial failure, latency, consistency, and operational complexity—while potentially providing valuable isolation, independent scaling, and access to managed platform capabilities.

AWS Bedrock AgentCore illustrates a high-quality managed realization of the distributed model, particularly through its per-session microVM isolation, identity services, and tool gateway. It is a powerful option when those capabilities are required. It is not a universal improvement over an embedded agent that operates directly on domain aggregates with in-process calls.

Architects should treat distribution as a deliberate trade-off against quality attributes, justified by specific requirements rather than by default or mandate. When in doubt, prefer the simpler embedded design and evolve toward distribution only when measurable pain or clear requirements demand it. This approach aligns with both distributed systems theory and the pragmatic lessons of Domain-Driven Design and modular monolith practice.

## **11. References and Sources**

The following sources informed the analysis. Hyperlinks are provided where available.

- Amazon Bedrock AgentCore – What is AgentCore

https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/what-is-bedrock-agentcore.html

- Amazon Bedrock AgentCore – Runtime and microVM session isolation

https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/runtime-sessions.html

- Amazon Bedrock AgentCore – Runtime how it works

https://docs.aws.amazon.com/bedrock-agentcore/latest/devguide/runtime-how-it-works.html

- AWS Blog – Run agents securely and efficiently with the next generation AgentCore runtime

https://aws.amazon.com/blogs/machine-learning/run-agents-securely-and-efficiently-with-the-next-generation-agentcore-ru ntime/

- Fallacies of Distributed Computing (Wikipedia summary of Deutsch et al.)

https://en.wikipedia.org/wiki/Fallacies_of_distributed_computing

- Evans, Eric. Domain-Driven Design: Tackling Complexity in the Heart of Software. Addison-Wesley, 2003.

Confidential – Architectural Guidance

Page 9

<!-- Page 10 -->

Enterprise Domain Systems

Architectural Analysis: Embedded vs Distributed AI Agents

• Newman, Sam. Building Microservices (2nd ed.). O’Reilly, 2021. (Organizational and operational drivers for distribution.)

- Bass, Clements, Kazman. Software Architecture in Practice (quality attribute scenarios).

This document provides architectural guidance based on established principles and publicly available information about AWS Bedrock AgentCore as of December 2026. Specific implementations should be validated against current service documentation and organizational constraints.

Confidential – Architectural Guidance

Page 10
