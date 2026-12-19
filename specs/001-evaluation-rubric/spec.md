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

### What was built
- **`research/README.md`** — Indexes all five primary source documents in `research/sources/` (`[S1]`–`[S5]`) with original source metadata, word/size summaries, core themes, evidence caveats, and a pointer to the distilled rubric.
- **`research/evaluation-rubric.md`** — Concise, citation-backed evaluation rubric distilled from the ~138 KB research corpus into a structured reference covering:
  - Core architectural principles (logical vs. deployment boundary, orchestration vs. inference, single remote agent vs. multi-agent decomposition, Fowler's First Law, Fallacies of Distributed Computing, architecture quantum, end-to-end responsibility).
  - Four placement dimensions (agent loop, model inference, tools/domain logic, state/memory) plus the separable governance plane and intermediate domain-owned worker option.
  - 3-way verdict criteria (**Embedded**, **Distributed**, **Hybrid**), the 8-step ordered gating sequence, and 4 current-vs-recommended migration verdicts (`Keep`, `Migrate to Embedded`, `Migrate to Distributed`, `Adopt Hybrid Governance`).
  - Full 8-attribute evaluation matrix (**Security & Isolation**, **Performance & Latency**, **Reliability & Fault Tolerance**, **Maintainability & Coupling (DDD / Bounded Contexts)**, **Portability & Vendor Lock-in**, **Scalability & Resource Profile**, **Operability & Observability**, and **Cost & Engineering Overhead**) with codebase evidence, explicit `+`/`-` impacts across all 3 verdicts, and red flags.
  - MCP server & tool-surface heuristics classifying transport (local `stdio` vs. remote `HTTP/SSE`), scope (domain-internal vs. cross-domain gateway vs. external SaaS egress), mutation profile (read-only vs. mutating), and granularity (intent command vs. CRUD), plus placement rules.
  - ADR & reversibility checklist (`AgentToolPort`, exit criteria, idempotency/outbox, latency/availability budgets, session hygiene, CI/CD fitness functions, 10-point ADR acceptance checklist), weighted scoring quick reference, anti-patterns summary, and source traceability table.

### Key decisions & caveats
- Kept **Testability** integrated into **Maintainability & Coupling** and **Operability & Observability** to preserve the exact 8 core quality attributes defined in `AGENTS.md` and this spec.
- Clearly labeled empirical/numeric limitations from the corpus (no peer-reviewed single-agent benchmark; latency/availability arithmetic is illustrative; AgentCore cold-start figures are vendor-reported; Gateway hop timings are small-sample community tests; platform quotas/pricing change monthly).
- Explicitly separated single-agent distribution from multi-agent decomposition (MAST 14 failure modes; Anthropic ~15× token overhead) and surfaced **Hybrid** (embedded loop + centralized governance) as the primary response to blanket platform mandates.

### Verification
- All 5 source files in `research/sources/` are indexed in `research/README.md` and cited/traced in `research/evaluation-rubric.md`.
- All 8 quality attributes include explicit `+` and `-` impact criteria for Embedded, Distributed, and Hybrid.
- MCP server classification axes, placement rules, and all 4 migration verdicts are included.
- `uv run .agents/skills/gh-spec-driven/scripts/gh-spec-manager.py check --offline` passed.
