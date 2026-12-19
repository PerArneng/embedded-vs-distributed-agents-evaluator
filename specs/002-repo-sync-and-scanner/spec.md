---
id: 002
name: repo-sync-and-scanner
description: Build uv scripts for repos.yaml cloning and static agent/MCP discovery
---

# 002 repo-sync-and-scanner

**Depends on:** none.

## Goal
Build two deterministic, PEP 723 `uv` single-file Python scripts under `.agents/skills/embedded-vs-distributed/scripts/`:
1. `sync_repos.py` — validates an evaluation's `evaluations/<name>/repos.yaml` manifest (supporting both git URLs and local paths, plus optional planned/candidate agent entries) and shallow-clones or updates remote repositories into `evaluations/<name>/repos/`.
2. `scan_repos.py` — performs fast, deterministic static pre-discovery across all repositories in an evaluation to locate existing AI agents, LLM/agent SDK usage, MCP servers and MCP clients, tool registrations, and domain/API boundaries, emitting a structured JSON inventory (`evaluations/<name>/inventory.json`) with exact file paths and line numbers.

## Background
Evaluating a multi-repo system by hand or purely via ad-hoc shell commands is error-prone and slow. Deterministic `uv` scripts give the `embedded-vs-distributed` skill a repeatable foundation:
- Target repos can be supplied interactively (creating `repos.yaml`) or from an existing `evaluations/<name>/repos.yaml`.
- Cloned repos live in gitignored `evaluations/<name>/repos/` (shallow clone `--depth 1` by default, configurable per repo via branch/ref, or linked/referenced when a local path is given).
- Agents often interact with business logic either directly in-process or via **MCP servers** (local stdio or remote HTTP/SSE). Static scanning must detect both agent frameworks and MCP server/client implementations across common enterprise stacks (Python, TypeScript/JavaScript, Java/Spring, Go, C#/.NET, config files like `mcp.json`, Docker/IaC manifests).

## Approach
1. Follow single-file `uv` script conventions: PEP 723 inline dependency header, Python 3.12+, Pydantic v2 models for manifest and inventory schemas, full type hints, pure functions with IO injected, `argparse` with `-h/--help`, header docstring with embedded `--help`, and structured logging to stderr (`YYYY-MM-DD HH:MM LEVEL message key=value`) with clean stdout output.
2. Define the `repos.yaml` schema (Pydantic model + example template at `.agents/skills/embedded-vs-distributed/templates/repos.yaml.example`):
   - `system_name`, optional `description`, optional `platform_context` (e.g., cloud provider, mandates, compliance constraints).
   - `repos`: list of entries with `name`, `source` (git URL or local path), optional `ref`/`branch`, optional `role` (e.g., domain-service, agent-service, mcp-server, gateway, frontend).
   - `planned_agents`: optional list of candidate/planned agent descriptions (`name`, `goal`, `target_repos`, `notes`).
3. Implement `.agents/skills/embedded-vs-distributed/scripts/sync_repos.py`:
   - Reads and validates `repos.yaml`.
   - Clones remote repos with `--depth 1` (or fetches/fast-forwards if already present) into `evaluations/<name>/repos/<repo_name>`.
   - Validates local path repos without copying unnecessarily (records resolved path in sync manifest).
   - Supports `--dry-run` and `--json` summary output.
4. Implement `.agents/skills/embedded-vs-distributed/scripts/scan_repos.py`:
   - Walks each repo (skipping `.git`, `node_modules`, `.venv`, `target`, `dist`, `build`, binary files).
   - Detects signals with file path + line number + matched snippet:
     - **Agent frameworks & LLM SDKs**: Strands Agents, Spring AI, LangGraph/LangChain, CrewAI, AutoGen, OpenAI Agents SDK, Anthropic SDK, Bedrock/AgentCore, Semantic Kernel, PydanticAI, Mastra, Vercel AI SDK, Google ADK.
     - **MCP servers & clients**: `@modelcontextprotocol/sdk`, `mcp` / `fastmcp` (Python), Spring AI MCP (`spring-ai-mcp`), `mcp-go`, `mcp.json` / `.mcp.json`, `@mcp.tool`, `McpServer`, `StdioServerTransport`, `SSEServerTransport`, `StreamableHTTPServerTransport`, `tools/call` / `list_tools`.
     - **Tool & business-logic integration surfaces**: `@tool` decorators, OpenAPI/GraphQL/gRPC/REST controllers, DB/ORM/transaction boundaries, message brokers, and AgentCore / IaC definitions (Terraform, CDK, CloudFormation, Kubernetes).
   - Outputs `evaluations/<name>/inventory.json` (validated Pydantic schema) plus a human-readable summary to stderr/stdout.
5. Add unit tests (using `pytest` via `uv run --with pytest`) against temporary fixture directories covering manifest parsing, local repo sync, and multi-language agent + MCP detection.

## Verification
- `uv run .agents/skills/embedded-vs-distributed/scripts/sync_repos.py --help` and `scan_repos.py --help` exit 0 with clear documentation.
- Unit tests pass for `sync_repos.py` (valid/invalid `repos.yaml`, local path handling, `--dry-run`) and `scan_repos.py` (detects Python/TS/Java agents, MCP servers/clients, and tool boundaries with exact file/line citations).
- `uv run .agents/skills/gh-spec-driven/scripts/gh-spec-manager.py check` passes.

## Out of scope
- Deep semantic/architectural reasoning about DDD boundaries or quality-attribute trade-offs (performed by the agent in `004-embedded-vs-distributed-skill` using the inventory as a starting map).
- Report rendering and PDF generation (covered by `003-report-and-pdf-renderer`).

## Result
Built the `repos.yaml` manifest template, both PEP 723 `uv` single-file Python scripts, and unit tests:
- `.agents/skills/embedded-vs-distributed/templates/repos.yaml.example` — documents `system_name`, `description`, `platform_context`, `repos` (`name`, `source`, `ref`/`branch`, `role`), and `planned_agents` (`name`, `goal`, `target_repos`, `notes`).
- `.agents/skills/embedded-vs-distributed/scripts/sync_repos.py` — validates `repos.yaml` with Pydantic v2, shallow-clones (`--depth 1`) or fetches/fast-forwards remote git repos into `evaluations/<name>/repos/<repo_name>`, validates local path repos in place without copying, writes `sync_manifest.json`, and supports `--dry-run` and `--json`.
- `.agents/skills/embedded-vs-distributed/scripts/scan_repos.py` — reads `sync_manifest.json` or `repos.yaml`, skips build/dependency directories and binary/oversized files, detects 32 deterministic signal rules across `agent_framework`, `mcp`, and `integration_surface` categories with exact file paths, 1-based line numbers, and trimmed snippets, writes validated `inventory.json`, and supports `--json`.
- `.agents/skills/embedded-vs-distributed/scripts/tests/test_sync_and_scan.py` — 14 unit tests covering manifest parsing/validation, `branch` alias, local repo sync without copying, injected-IO dry-run planning for git/local repos, missing local repo failure exit code, multi-language Python/TS/Java agent + MCP + integration surface detection (including skip-dir and binary exclusion), and `--help` exit 0.

Verification:
- `uv run .agents/skills/embedded-vs-distributed/scripts/sync_repos.py --help` exited 0.
- `uv run .agents/skills/embedded-vs-distributed/scripts/scan_repos.py --help` exited 0.
- `uv run --offline --with pytest --with pydantic --with pyyaml pytest .agents/skills/embedded-vs-distributed/scripts/tests/ -v` passed (14 passed in 0.65s).
- `sync_help.py` could not be executed inside the sandbox due to path permissions outside the workspace; the embedded `--help` blocks in both scripts were populated from the live `--help` output.
- All logging follows the house `YYYY-MM-DD HH:MM LEVEL message key=value` format to stderr with clean stdout output.

Limitations / follow-ups:
- Static regex matching can produce false positives in comments or docs; `004-embedded-vs-distributed-skill` should treat `inventory.json` as a discovery starting map and verify findings semantically.
- Remote git clone/fetch against live remotes was exercised via dry-run and injected-IO tests; live network git testing was not run in the sandbox.
