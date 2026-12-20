---
id: 009
name: agent-loop-placement-focus
description: Focus evaluation strictly on agent-loop placement (Embedded vs. Distributed), remove governance from placement, and scope MCP analysis to exposed surfaces
---

# 009 agent-loop-placement-focus

**Depends on:** 001, 003, 004, 008.

## Goal
Refocus the entire evaluator — rubric, skill, report templates, validator, tests, and docs — on three sharper architectural boundaries:
1. **Agent-loop placement focus (binary verdict):** Evaluate strictly where the **agent loop** (`plan → act → observe`) should run: **Embedded** (in-process) vs. **Distributed** (dedicated runtime), with an explicit architectural note when Gate 1 triggers (keep the agent loop **Embedded** and isolate *only* the untrusted code/browser sandbox remotely). Migration verdicts for existing agents become `Keep`, `Migrate to Embedded`, or `Migrate to Distributed`.
2. **Governance out of scope for placement:** Treat enterprise governance / platform mandates as second-order concerns compared to software architecture and engineering productivity. Remove Gate 8 and governance-based `Hybrid` verdicts from the rubric, skill, templates, and `render_report.py`.
3. **MCP analysis = exposed tool surface (not MCP hosting):** Reframe MCP server analysis to inspect the **exposed business-logic surface** available to the agent loop (capabilities/tools, bounded-context alignment, read vs. mutating operations, granularity — coarse intent commands vs. generic CRUD, and `In-Process Embeddability` with the `Medium*` Confidence cap & 3-place disclaimer from `#008`), rather than prescribing where MCP servers themselves should be hosted.

## Background
During real-world framing, three refinements became clear:
- Evaluating where MCP servers should be hosted muddies the core architectural question; MCP inspection exists to understand how agents reach business logic and what capabilities are exposed to them.
- Governance platforms and organizational mandates are second-order relative to architecture and developer productivity and should not drive placement verdicts in this evaluator.
- Keeping the verdict strictly binary (**Embedded** vs. **Distributed**) on the **agent loop** makes every recommendation sharper and avoids conflating governance planes with loop topology.

## Approach
1. Update `research/evaluation-rubric.md`:
   - Narrow placement focus to the **agent loop** (**Embedded** vs. **Distributed**), explicitly stating governance is out of scope for placement decisions.
   - Remove Gate 8 and `Hybrid` from §2, §3 (Target Topology Verdicts, Gating Sequence Gates 1–7, Migration Verdicts), §4 (8 core quality attributes compare Embedded vs. Distributed with `+`/`-` impacts), §6 (ADR), and §7–§8.
   - Reframe §5 (`MCP Servers & Exposed Tool Surfaces`) around analyzing the exposed surface to the agent loop (removing MCP hosting verdicts while preserving the 4-axis surface analysis and `In-Process Embeddability` assumption/disclaimer from `#008`).
2. Update `.agents/skills/embedded-vs-distributed/SKILL.md` and `.agents/skills/embedded-vs-distributed/templates/report.md.template` (and check `report.html.template`) to match the binary **Embedded** vs. **Distributed** agent-loop verdict, Gates 1–7, exposed-surface MCP inventory, and governance out-of-scope note.
3. Update `.agents/skills/embedded-vs-distributed/scripts/render_report.py` (`REQUIRED_VERDICTS = ("Embedded", "Distributed")`) and `.agents/skills/embedded-vs-distributed/scripts/tests/test_render_report.py`.
4. Update `AGENTS.md` and `README.md` to reflect the binary agent-loop placement model, governance out-of-scope stance, and MCP exposed-surface focus.
5. Run full `pytest` suite and `gh-spec-manager.py check`.

## Verification
- `pytest .agents/skills/embedded-vs-distributed/scripts/tests/ -q` passes 100%.
- `render_report.py` validates a binary Embedded/Distributed report with zero errors and generates valid `report.html` + clickable `report.pdf`.
- `gh-spec-manager.py check` passes.

## Out of scope
- Modifying the 5 source research PDFs in `research/sources/`.
- Changing static scanner rules in `scan_repos.py`.

## Result
Refocused the evaluator strictly on **agent-loop placement** (**Embedded** vs. **Distributed**), explicitly excluded enterprise governance from placement decisions, and reframed MCP analysis around the exposed tool surface:

- **`research/evaluation-rubric.md`:** Narrowed §2–§6 to agent-loop placement (**Embedded** vs. **Distributed**), removed Gate 8 and governance-based `Hybrid` from §2, §3, §4 (all 8 quality attributes compare Embedded vs. Distributed with `+`/`-` impacts), and §6; kept Gate 1 as an architectural sandbox split note while keeping the agent loop Embedded; reframed §5 (`MCP Servers & Exposed Tool-Surface Analysis`) to characterize exposed business-logic surfaces rather than MCP hosting, preserving the `In-Process Embeddability` assumption and 3-place disclaimer from `#008`.
- **`.agents/skills/embedded-vs-distributed/SKILL.md` & `templates/report.md.template`:** Updated scope boundaries, Phases 4–5, Gates 1–7, binary verdict definitions (`Embedded` / `Distributed`), migration verdicts (`Keep` / `Migrate to Embedded` / `Migrate to Distributed`), and Section 3 (`MCP Exposed Surface Inventory`).
- **`.agents/skills/embedded-vs-distributed/scripts/render_report.py` & `tests/test_render_report.py`:** Updated `REQUIRED_VERDICTS` to `("Embedded", "Distributed")` and updated sample report/assertions.
- **`AGENTS.md` & `README.md`:** Aligned repository overview with binary agent-loop placement, governance out-of-scope stance, and MCP exposed-surface focus.

**Verification:**
- `pytest .agents/skills/embedded-vs-distributed/scripts/tests/ -q`: **20 passed in 1.67s**.
- `gh-spec-manager.py check`: `issues match the tree issues=6 no_folder=0`.
