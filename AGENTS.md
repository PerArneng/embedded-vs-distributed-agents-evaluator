# Working on embedded-vs-distributed-agents-evaluator

This repository is an **Embedded vs. Distributed AI Agents Evaluator**. You clone this repo, point it at a list of repositories representing a target software system, and run the `embedded-vs-distributed` skill to discover existing agents, candidate/planned agents, and MCP servers—analyzing how they interact with business logic and producing a professional Markdown, HTML, and clickable PDF architectural report.

## Evaluation model

- **Scope:** Existing AI agents and planned/candidate agents across multi-repo systems, focusing strictly on **agent-loop placement** from an architectural and engineering productivity perspective. Enterprise governance platforms and mandates are out of scope for placement decisions.
- **MCP analysis:** MCP servers are analyzed to understand the **exposed tool surface** available to each agent loop (transport, domain scope, read/write mutation profile, granularity, and in-process embeddability), not to decide where MCP servers themselves should be hosted.
- **Binary agent-loop verdict:** **Embedded** (in-process — default; if Gate 1 triggers for untrusted code/browser execution, keep the loop Embedded and note isolating only the sandbox remotely) or **Distributed** (dedicated runtime, justified only when Gates 2–7 trigger), plus a current-vs-recommended migration verdict (`Keep`, `Migrate to Embedded`, `Migrate to Distributed`) for existing agents.
- **8 core quality attributes:** Security & Isolation, Performance & Latency, Reliability & Fault Tolerance, Maintainability & Coupling (DDD / Bounded Contexts), Portability & Vendor Lock-in, Scalability & Resource Profile, Operability & Observability, and Cost & Engineering Overhead — each evaluated with explicit positive (`+`) and negative (`-`) impacts.
- **Research basis:** Grounded in the architectural research corpus in `./research/sources/` and distilled in `./research/evaluation-rubric.md`.

## Repository layout

- `.agents/skills/gh-spec-driven/` — Spec-driven development workflow backed by GitHub issues and waves.
- `.agents/skills/embedded-vs-distributed/` — Primary evaluation skill (`SKILL.md`), templates, and `uv` helper scripts (`sync_repos.py`, `scan_repos.py`, `render_report.py`).
- `research/` — Architectural research sources (`research/sources/`) and distilled evaluation rubric.
- `specs/` — Flat spec folders (`specs/NNN-kebab-name/spec.md`) linked to GitHub issues.
- `evaluations/` — Gitignored working directory for target system manifests (`repos.yaml`), cloned target repos (`repos/`), and generated reports (`report/`).

## Start here

Read the [GitHub spec workflow](.agents/skills/gh-spec-driven/SKILL.md). From the repository root, use `uv` and an authenticated GitHub CLI to check what is ready.

```sh
uv run .agents/skills/gh-spec-driven/scripts/wave-manager.py next
uv run .agents/skills/gh-spec-driven/scripts/gh-spec-manager.py list
```

The workflow uses GitHub labels `spec`, `status:working`, `status:hold`, `idea` and `wave`. Read the relevant `spec.md` and its Result before resuming an open issue. An implementation can be complete locally while the issue awaits a push.

## Spec-driven development

Start a spec for features, evaluation rubric changes, report/PDF tooling, skill workflows, experiments, and architecture or technology decisions. Small documentation edits, typos and routine fixes can proceed directly.

1. Use `gh-spec-manager.py init` to create the issue and `specs/NNN-kebab-name/spec.md`. GitHub holds status. The file holds the plan and result. Use only the bundled scripts to create specs, update status and manage waves.
2. Fill in dependencies, goal, background, approach, verification and scope exclusions. Use `wave-manager.py` to group compatible work and respect wave dependencies.
3. Mark the issue `working` before implementation. Verify the change and record the result, including limitations and follow-ups.
4. Run `uv run .agents/skills/gh-spec-driven/scripts/gh-spec-manager.py check` before committing spec changes. Use `check --offline` for local validation. After the result lands on `origin/main`, mark the spec `done` and run `wave-manager.py sync`.
