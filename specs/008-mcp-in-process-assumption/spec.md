---
id: 008
name: mcp-in-process-assumption
description: Add heuristic and disclaimer for assuming domain-related MCP servers are embeddable in-process
---

# 008 mcp-in-process-assumption

**Depends on:** 001, 003, 004.

## Goal
Codify the evaluation heuristic and report disclaimer for distributed agents that connect to the main system via MCP servers: allow the reviewer to assume **domain-related** MCP servers could be exposed as in-process embedded tools when evaluating Embedded/Hybrid placement, while capping Confidence at **Medium** and emitting a clear disclaimer whenever in-process accessibility could not be directly verified in the inspected repositories.

## Background
When evaluating an existing distributed agent that reaches the main domain system through MCP servers, the evaluator may not have full visibility into whether every domain-related MCP server's backing logic can be invoked directly in-process (for example, when an MCP server is referenced only by URL/config or wraps an internal service whose internal call graph is partially outside the inspected repo set). Without an explicit assumption rule, reviewers either prematurely reject Embedded/Hybrid verdicts or overstate Confidence.

Design decisions agreed with the user:
1. **Qualification scope:** Apply the in-process embeddability assumption **only to domain-related MCP servers** (same system/organization, whether their source repo is in `repos.yaml` or only referenced by config/URL/tool names). Never assume third-party SaaS MCPs (e.g., GitHub, Slack, Jira) can be embedded in-process. Attach the disclaimer whenever the MCP server's backing domain implementation was not directly verified as in-process callable.
2. **Verdict, Confidence & Migration impact:** Allow recommending `Embedded` / `Migrate to Embedded` (or `Hybrid`) based on this assumption, **cap that agent's Confidence at `Medium`** (never `High`) until verified, and include `"Verify MCP backing logic can be called in-process via AgentToolPort"` as a mandatory pre-migration verification step.
3. **Report placement (3 locations when triggered):**
   - **Section 1 (Executive Summary):** Footnote marker on Confidence (e.g., `Medium*`) explaining the unverified MCP embeddability assumption when it underpins a headline verdict.
   - **Section 3 (Discovered MCP Servers & Tool Surfaces):** Add an `In-Process Embeddability` column (`Verified in-process` / `Assumed embeddable (unverified)` / `External egress (not embeddable)`) plus a short disclaimer callout when any MCP server is `Assumed embeddable (unverified)`.
   - **Section 4 (Per-Agent Deep Dives):** Brief disclaimer callout under Verdict / Migration Guidance plus the mandatory pre-migration verification item in `Open verification items`.

## Approach
1. Update `research/evaluation-rubric.md` (§5 MCP Server & Tool-Surface Heuristics): add the `In-Process Embeddability` classification rules, the domain-related vs. third-party SaaS boundary, the Confidence cap at `Medium`, and the required disclaimer wording.
2. Update `.agents/skills/embedded-vs-distributed/SKILL.md` (Phase 3, Phase 4, and Phase 5): instruct the evaluator to classify MCP servers by `In-Process Embeddability`, apply the assumption only to domain-related MCPs, cap Confidence at `Medium` when relied upon, and emit the disclaimer in Sections 1, 3, and 4.
3. Update `.agents/skills/embedded-vs-distributed/templates/report.md.template` (Sections 1, 3, and 4): add the `In-Process Embeddability` column, footnote guidance in Section 1, and optional disclaimer callout blocks in Sections 3 and 4.
4. Run the full `pytest` suite (including `test_render_report.py`) and `gh-spec-manager.py check` to confirm zero regressions.

## Verification
- `research/evaluation-rubric.md`, `.agents/skills/embedded-vs-distributed/SKILL.md`, and `.agents/skills/embedded-vs-distributed/templates/report.md.template` all consistently document the rule, Confidence cap (`Medium`), mandatory `AgentToolPort` verification item, and 3-place report disclaimer.
- `uv run --with pytest --with pydantic --with pyyaml --with markdown2 --with pypdf pytest .agents/skills/embedded-vs-distributed/scripts/tests/ -q` passes 100%.
- `uv run .agents/skills/gh-spec-driven/scripts/gh-spec-manager.py check` passes.

## Out of scope
- Changing static scanner rules in `scan_repos.py` or PDF rendering mechanics in `render_report.py`.

## Result
Implemented the unverified domain-related MCP in-process embeddability heuristic and 3-place report disclaimer across the rubric, skill, and report template:

- **`research/evaluation-rubric.md` (§5):** Added the `In-Process Embeddability` classification (`Verified in-process`, `Assumed embeddable (unverified)` for domain-related MCP servers only, and `External egress (not embeddable)` for third-party SaaS MCPs), plus mandatory rules capping Confidence at `Medium`, requiring `"Verify MCP backing logic can be called in-process via AgentToolPort"`, and emitting disclaimers in Sections 1, 3, and 4.
- **`.agents/skills/embedded-vs-distributed/SKILL.md` (Phases 4 & 5):** Added `In-Process Embeddability` classification to MCP analysis, documented the `Medium` Confidence cap and mandatory `AgentToolPort` pre-migration item, and required the 3-place disclaimer when triggered.
- **`.agents/skills/embedded-vs-distributed/templates/report.md.template` (Sections 1, 3 & 4):** Added `Medium*` footnote guidance in Section 1, the `In-Process Embeddability` column and disclaimer callout in Section 3, and disclaimer + verification guidance in Section 4.

**Verification:**
- `pytest .agents/skills/embedded-vs-distributed/scripts/tests/ -q`: **20 passed in 1.68s**.
- `gh-spec-manager.py check`: `issues match the tree issues=5 no_folder=0`.
