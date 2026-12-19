---
id: 001
name: evaluation-rubric
description: Distill research corpus into 8-attribute, 3-way evaluation rubric and MCP heuristics
---

# 001 evaluation-rubric

**Depends on:** none.

## Goal
Produce a concise, structured, citation-backed evaluation rubric at `research/evaluation-rubric.md` (and a companion index `research/README.md`) synthesized from all five documents in `research/sources/`. Every subsequent evaluation run can load this rubric without ingesting ~138 KB of raw extracted PDFs while preserving traceability back to the primary research.

## Background
`research/sources/` contains five architectural research documents on embedded vs. distributed AI agents in enterprise domain systems (covering DDD Bounded Contexts, Fowler's First Law / Microservice Premium, Fallacies of Distributed Computing, multi-agent failure modes such as MAST, AWS Bedrock AgentCore vs. in-process SDKs like Strands Agents / Spring AI, and separable governance planes).

During initial requirements design, we established:
- **3-way verdict model:** **Embedded** (in-process), **Distributed** (dedicated runtime), or **Hybrid** (embedded agent loop + centralized governance / MCP gateway), plus a **current-vs-recommended migration verdict** for existing agents.
- **8 mandatory quality attributes:** Security & Isolation, Performance & Latency, Reliability & Fault Tolerance, Maintainability & Coupling (DDD / Bounded Contexts), Portability & Vendor Lock-in, Scalability & Resource Profile, Operability & Observability, and Cost & Engineering Overhead — each requiring explicit positive (`+`) and negative (`-`) impact analysis across options.
- **MCP server & business-logic interaction analysis:** Agents may interact with business logic in-process, over domain APIs, or through MCP servers; the rubric must classify these interaction patterns and explain when an MCP boundary is justified vs. an artificial distributed seam.

## Approach
1. Read all five documents in `research/sources/` thoroughly and extract key architectural principles, empirical/worked numbers, decision drivers, anti-patterns, and citations.
2. Create `research/README.md` indexing the five source documents (with short summaries and key themes) and pointing to `research/evaluation-rubric.md`.
3. Create `research/evaluation-rubric.md` with:
   - **Four placement dimensions** (agent loop, model inference, tools/domain logic, state/memory + separable governance plane).
   - **3-way verdict criteria** (Embedded default, explicit testable drivers for Distributed, criteria for Hybrid embedded-loop + centralized governance/MCP gateway, plus migration verdict rules for existing agents: Keep, Migrate to Embedded, Migrate to Distributed, Adopt Hybrid Governance).
   - **8-attribute evaluation matrix**: for each of the 8 quality attributes, define what codebase/system evidence to look for, concrete positive (`+`) and negative (`-`) impacts of Embedded vs. Distributed vs. Hybrid, and red flags / anti-patterns (e.g., distributed monolith, prompt-as-unversioned-API, semantic friction, token inflation, partial failure on writes).
   - **MCP server & tool-surface heuristics**: how to classify detected MCP servers (local stdio vs. remote HTTP/SSE, domain-internal vs. cross-domain gateway, read-only vs. mutating business logic) and how they affect placement and governance verdicts.
   - **ADR & reversibility checklist** (exit criteria, hexagonal port, idempotency/outbox, latency/availability budgets).
   - **Source traceability table** linking every rubric section back to specific files in `research/sources/`.

## Verification
- Confirm all five files in `research/sources/` are cited in `research/README.md` and `research/evaluation-rubric.md`.
- Confirm all 8 quality attributes have explicit `+` and `-` impact criteria for Embedded, Distributed, and Hybrid.
- Confirm the rubric includes explicit MCP server / business-logic interaction classification rules and current-vs-recommended migration verdicts.
- Run `uv run .agents/skills/gh-spec-driven/scripts/gh-spec-manager.py check`.

## Out of scope
- Implementing Python scanning scripts (covered by `002-repo-sync-and-scanner`).
- Report templates and PDF rendering (covered by `003-report-and-pdf-renderer`).
- Authoring the `embedded-vs-distributed` skill workflow (covered by `004-embedded-vs-distributed-skill`).

## Result
(Filled in when the spec moves to done or dropped: what was built, decisions, numbers, follow-ups.)
