# Embedded vs. Distributed AI Agents Evaluator

Evaluate whether AI **agent loops** (`plan → act → observe`) in a multi-repository software system should run **Embedded** (in-process) or **Distributed** (dedicated runtime) from an architectural and engineering productivity perspective.

> **Scope:** Enterprise governance platforms and mandates are out of scope for placement decisions (second-order vs. architecture and productivity). MCP servers are inspected to understand the **exposed business-logic surface** available to each agent loop, not to prescribe where MCP servers should be hosted.

## What it produces

For a target system defined by a list of repositories (via interactive onboarding or `evaluations/<name>/repos.yaml`), the `embedded-vs-distributed` skill:

1. Clones/syncs the target repositories into a gitignored `evaluations/<name>/repos/` workspace.
2. Discovers existing AI agents, MCP servers, tool surfaces, and domain boundaries (plus any planned/candidate agents you specify).
3. Evaluates each agent across **8 architectural quality attributes** (Security & Isolation, Performance & Latency, Reliability & Fault Tolerance, Maintainability & Coupling, Portability & Vendor Lock-in, Scalability & Resource Profile, Operability & Observability, Cost & Engineering Overhead) with explicit positive and negative impacts.
4. Generates a professional **Markdown** report, a self-contained **HTML** report with rendered diagrams, and a **clickable PDF with Table of Contents** in `evaluations/<name>/report/`.

## Quickstart

Invoke the [`embedded-vs-distributed`](.agents/skills/embedded-vs-distributed/SKILL.md) skill in your agent and give it a list of repositories (Git URLs or local paths) plus any planned/candidate agents and platform constraints.

To run the underlying scripts directly from the repository root (requires [`uv`](https://docs.astral.sh/uv/) and local Chrome/Chromium for PDF export):

```sh
# 1. Create a target manifest from the example template
mkdir -p evaluations/my-system
cp .agents/skills/embedded-vs-distributed/templates/repos.yaml.example evaluations/my-system/repos.yaml

# 2. Sync/validate repos and run static agent/MCP discovery
uv run .agents/skills/embedded-vs-distributed/scripts/sync_repos.py evaluations/my-system/repos.yaml
uv run .agents/skills/embedded-vs-distributed/scripts/scan_repos.py evaluations/my-system/repos.yaml

# 3. After authoring evaluations/my-system/report/report.md, validate and render HTML + clickable PDF
uv run .agents/skills/embedded-vs-distributed/scripts/render_report.py evaluations/my-system/report/report.md
```

Pass `--html-only` to `render_report.py` to skip PDF generation if Chrome/Chromium is not installed, or `--validate-only` to check rubric compliance before rendering.

## Development

This repository uses spec-driven development via `.agents/skills/gh-spec-driven/`. See [AGENTS.md](AGENTS.md) to get started.
