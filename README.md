# Embedded vs. Distributed AI Agents Evaluator

Evaluate whether AI agents in a multi-repository software system should run **Embedded** (in-process), **Distributed** (dedicated runtime), or **Hybrid** (embedded loop + centralized governance / MCP gateway).

## What it produces

For a target system defined by a list of repositories (via interactive onboarding or `evaluations/<name>/repos.yaml`), the `embedded-vs-distributed` skill:

1. Clones/syncs the target repositories into a gitignored `evaluations/<name>/repos/` workspace.
2. Discovers existing AI agents, MCP servers, tool surfaces, and domain boundaries (plus any planned/candidate agents you specify).
3. Evaluates each agent across **8 architectural quality attributes** (Security & Isolation, Performance & Latency, Reliability & Fault Tolerance, Maintainability & Coupling, Portability & Vendor Lock-in, Scalability & Resource Profile, Operability & Observability, Cost & Engineering Overhead) with explicit positive and negative impacts.
4. Generates a professional **Markdown** report, a self-contained **HTML** report with rendered diagrams, and a **clickable PDF with Table of Contents** in `evaluations/<name>/report/`.

## Development

This repository uses spec-driven development via `.agents/skills/gh-spec-driven/`. See [AGENTS.md](AGENTS.md) to get started.
