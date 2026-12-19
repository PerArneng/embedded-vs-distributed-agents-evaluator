---
id: 004
name: embedded-vs-distributed-skill
description: Author embedded-vs-distributed skill and verify end-to-end on a multi-repo fixture
---

# 004 embedded-vs-distributed-skill

**Depends on:** 001, 002, 003.

## Goal
Author the primary `.agents/skills/embedded-vs-distributed/SKILL.md` skill that kicks off and orchestrates the full Embedded vs. Distributed AI Agents evaluation workflow from start to finish, and verify the complete pipeline end-to-end against a realistic multi-repo fixture system (containing an embedded agent, a distributed agent, an MCP server bridging business logic, and a planned agent).

## Background
The purpose of this repository is to clone it and immediately run the `embedded-vs-distributed` skill against any list of repositories representing a target system. Specs `001`–`003` provide the distilled rubric, repo sync/static scanner scripts, and Markdown/HTML/clickable-PDF renderer. This spec brings them together into a clear, repeatable, agent-executable skill and proves the entire workflow end-to-end.

## Approach
1. Author `.agents/skills/embedded-vs-distributed/SKILL.md` with clear frontmatter (`name: embedded-vs-distributed`, strong trigger description) and a structured 6-phase workflow:
   - **Phase 1 — Onboarding & Manifest Setup:** Accept either an existing `evaluations/<name>/repos.yaml` or interactively gather the system name, target git URLs/local paths, any planned/candidate agents, and organizational/platform constraints, writing `evaluations/<name>/repos.yaml`.
   - **Phase 2 — Repo Sync & Static Discovery:** Run `sync_repos.py` and `scan_repos.py` to populate `evaluations/<name>/repos/` and produce `evaluations/<name>/inventory.json`.
   - **Phase 3 — Deep System, Agent & MCP Investigation:** Using `inventory.json` as a map (and parallel subagents for larger multi-repo systems), inspect each discovered agent, MCP server, and target domain repo to understand:
     - What each agent does, its prompt/tool loop, state/memory, and session lifetime.
     - Exact business-logic interaction paths (in-process aggregate calls vs. REST/gRPC vs. MCP servers), read vs. write/transactional invariants, and DDD Bounded Context ownership.
     - Security/trust boundaries, auth/identity propagation, multi-tenancy, and untrusted code/browser execution needs.
     - Planned/candidate agents mapped onto the real codebase boundaries.
   - **Phase 4 — Rubric Evaluation (8 Quality Attributes & 3-Way Verdict):** Apply `research/evaluation-rubric.md` to produce explicit `+`/`-` impacts across all 8 quality attributes for Embedded, Distributed, and Hybrid, assign the 3-way verdict + migration verdict, and draft an ADR with exit criteria.
   - **Phase 5 — Report Authoring & Validation:** Write `evaluations/<name>/report/report.md` following `templates/report.md.template`, with Mermaid topology diagrams and exact `repo/path:line` evidence citations.
   - **Phase 6 — HTML & Clickable PDF Generation:** Run `render_report.py` to validate `report.md` and generate `evaluations/<name>/report/report.html` and `evaluations/<name>/report/report.pdf` (clickable TOC + bookmarks + rendered SVGs), then present a concise executive summary and file links to the user.
2. Update `README.md` and `AGENTS.md` with quickstart instructions for running the `embedded-vs-distributed` skill.
3. End-to-end verification:
   - Create a realistic temporary multi-repo fixture under `evaluations/_e2e-fixture/` (gitignored) representing a 3-repo enterprise system (e.g., an Order/Claims domain service with an embedded agent, a standalone MCP server wrapping domain APIs, and a cross-domain assistant agent + a planned agent).
   - Execute the full pipeline (`sync_repos.py` → `scan_repos.py` → rubric evaluation → `report.md` → `render_report.py` → `report.html` + `report.pdf`).
   - Verify all outputs pass validation, diagrams render cleanly, and `report.pdf` has clickable TOC links and bookmarks.

## Verification
- `.agents/skills/embedded-vs-distributed/SKILL.md` passes structural review and references valid paths for the rubric, scripts, and templates.
- Full end-to-end run on the multi-repo fixture produces `inventory.json`, `report.md`, `report.html`, and `report.pdf` with zero validation errors and verified clickable PDF TOC/bookmarks.
- `uv run .agents/skills/gh-spec-driven/scripts/gh-spec-manager.py check` passes.

## Out of scope
- Committing real/private evaluation outputs into git (`evaluations/` remains gitignored).
- Building a web UI or SaaS wrapper around the evaluator.

## Result
(Filled in when the spec moves to done or dropped: what was built, decisions, numbers, follow-ups.)
