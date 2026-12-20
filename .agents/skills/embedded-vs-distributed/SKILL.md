---
name: embedded-vs-distributed
description: Evaluate whether existing or planned AI agent loops across a multi-repository software system should run Embedded (in-process) or Distributed (dedicated runtime), inspecting MCP servers as exposed tool surfaces (not MCP hosting) and treating enterprise governance as out of scope for placement. Use when the user asks to evaluate AI agent-loop placement/architecture across one or more repos, audit MCP tool surfaces and business-logic coupling, compare embedded vs. distributed trade-offs across the 8 quality attributes, produce a migration verdict or ADR, or generate a Markdown/HTML/clickable-PDF architectural evaluation report.
---

# Embedded vs. Distributed AI Agents Evaluator

Evaluate existing and planned/candidate AI agents across a multi-repository system against the research-backed rubric in `research/evaluation-rubric.md` to decide where each **agent loop** (`plan → act → observe`) should run (**Embedded** vs. **Distributed**), producing:

- `evaluations/<name>/inventory.json` — deterministic static discovery map
- `evaluations/<name>/report/report.md` — evidence-backed Markdown report
- `evaluations/<name>/report/report.html` — self-contained HTML with clickable `#anchor` TOC and inline `<svg>` diagrams
- `evaluations/<name>/report/report.pdf` — print-quality PDF with clickable TOC links and nested bookmarks

> **Scope boundaries:**
> - **Focus on agent-loop placement:** Every verdict decides where the *agent loop* runs from a software architecture and engineering productivity perspective (**Embedded** vs. **Distributed**; if Gate 1 triggers for untrusted code/browser execution, keep the loop **Embedded** and note isolating *only* the untrusted sandbox remotely).
> - **Governance is out of scope for placement:** Enterprise governance platforms and organizational mandates have second-order priority vs. architecture and productivity and do not drive placement verdicts.
> - **MCP analysis = exposed tool surface:** Inspect MCP servers to understand what business-logic capabilities are exposed to the agent loop—*not* to prescribe where MCP servers themselves should be hosted.
> - **Workspace isolation:** Everything under `evaluations/` is gitignored. Never commit private target repos, manifests, or generated reports.

## Key Repository Paths

| Purpose | Path |
| --- | --- |
| Evaluation rubric (8 attributes, 7 gates, MCP surface rules, ADR checklist) | `research/evaluation-rubric.md` |
| Research corpus (`[S1]`–`[S5]`) | `research/sources/` |
| Example manifest template | `.agents/skills/embedded-vs-distributed/templates/repos.yaml.example` |
| Markdown report template | `.agents/skills/embedded-vs-distributed/templates/report.md.template` |
| HTML report template | `.agents/skills/embedded-vs-distributed/templates/report.html.template` |
| Repo sync / validation script | `.agents/skills/embedded-vs-distributed/scripts/sync_repos.py` |
| Static agent / MCP / boundary scanner | `.agents/skills/embedded-vs-distributed/scripts/scan_repos.py` |
| Report validator + HTML/PDF renderer | `.agents/skills/embedded-vs-distributed/scripts/render_report.py` |

Run all commands from the repository root using `uv run`.

---

## 6-Phase Workflow

### Phase 1 — Onboarding & Manifest Setup

Accept either an existing `evaluations/<name>/repos.yaml` or interactively gather the missing inputs from the user:

1. **System name** (`<name>`, kebab-case) and brief system description.
2. **Target repositories** — each with `name`, `source` (Git URL or local path), optional `ref`, and `role` (e.g., `domain-service`, `agent-service`, `mcp-server`).
3. **Planned / candidate agents** (optional) — `name`, `goal`, `target_repos`, and `notes`.
4. **Platform & compliance context** (optional) — cloud provider, deployment platform, compliance requirements (e.g., PCI-DSS, SOC2, GDPR), organizational mandates, and latency/availability SLAs.

Write `evaluations/<name>/repos.yaml` following `.agents/skills/embedded-vs-distributed/templates/repos.yaml.example`. Validate the manifest immediately with `--dry-run`:

```sh
uv run .agents/skills/embedded-vs-distributed/scripts/sync_repos.py evaluations/<name>/repos.yaml --dry-run
```

If the user has not provided repositories or key constraints, ask concisely before proceeding.

---

### Phase 2 — Repo Sync & Static Discovery

Sync (shallow-clone remote URLs or validate local path repos in place) and run deterministic static discovery:

```sh
uv run .agents/skills/embedded-vs-distributed/scripts/sync_repos.py evaluations/<name>/repos.yaml
uv run .agents/skills/embedded-vs-distributed/scripts/scan_repos.py evaluations/<name>/repos.yaml
```

This writes:
- `evaluations/<name>/repos/<repo_name>/` (for remote git repos; local paths are validated in place)
- `evaluations/<name>/sync_manifest.json`
- `evaluations/<name>/inventory.json` (agent frameworks, LLM SDKs, MCP servers/clients, tool decorators, API controllers, DB/transaction boundaries, message brokers, and deployment manifests with exact `path:line` hits)

Review the summary output to identify every repository hosting an existing agent, MCP server, or core domain boundary.

---

### Phase 3 — Deep System, Agent & MCP Investigation

Use `evaluations/<name>/inventory.json` as your map—do not blindly grep the entire workspace. For larger systems (≥4 repos or multiple agents), dispatch parallel subagents scoped per repository or bounded context, each returning structured findings with exact `repo/path:line` citations.

For each **existing agent**, **MCP server**, and **target domain repository**, inspect:

1. **Agent loop & lifecycle:** Purpose, framework (e.g., Strands, Spring AI, LangGraph, custom loop), prompt/tool loop, remote model inference provider, state/memory store, and session lifetime/load profile (seconds vs. minutes–hours, burstiness).
2. **Business-logic interaction paths:** Exact call path from agent tool to domain logic (in-process aggregate/application service vs. REST/gRPC vs. MCP `stdio` or `HTTP/SSE`). Identify tool granularity (coarse intent commands vs. generic CRUD/raw SQL) and typical tool-call count per task (*k*).
3. **Transactional & DDD boundaries:** Read-only vs. mutating operations, DB transaction boundaries (watch for transactions held open across LLM calls), idempotency keys, transactional outbox, optimistic locking, DDD Bounded Context ownership, and owning team alignment.
4. **Trust, security & auth boundaries:** Caller identity propagation (3LO/OIDC/JWT vs. static M2M secrets), multi-tenancy / session-to-user binding, authorization enforcement inside the domain, secret handling, PII in prompts/logs, and any untrusted code/browser execution (`eval`, `exec`, subprocess, sandbox).
5. **Observability & deployment posture:** OpenTelemetry GenAI spans, trace propagation, evaluation pipelines, warm pools/cold starts, timeouts, retries, circuit breakers, and manual fallbacks.
6. **Planned / candidate agents:** Map each entry in `planned_agents` onto the real codebase bounded contexts, APIs, and data stores you observed—flagging missing seams or coupling risks.

Distinguish clearly between **observed evidence** (citing `repo/path:line`), **inferred configuration**, and **missing / open verification items**.

---

### Phase 4 — Rubric Evaluation (8 Quality Attributes & Agent-Loop Verdict)

Read `research/evaluation-rubric.md` (use it as the authoritative scoring rubric; consult `research/sources/` only if a deeper citation or edge case is needed). Remember: **governance is out of scope for placement**, **MCP analysis inspects the exposed surface (not MCP hosting)**, and the verdict is strictly on **agent-loop placement**.

For every existing and planned agent:

1. **Score the 4 placement dimensions** (`research/evaluation-rubric.md` §2): Agent Loop (primary decision), Model Inference, Tools/Domain Logic, and State & Memory.
2. **Run the Ordered Gating Sequence (Gates 1–7)** (`research/evaluation-rubric.md` §3.2) in order to isolate *what* actually needs distribution (Gate 1 keeps the loop **Embedded** and isolates *only* the untrusted sandbox remotely; Gates 2–7 justify a **Distributed** agent loop).
3. **Analyze every MCP server / tool adapter as an exposed surface** (`research/evaluation-rubric.md` §5 — do *not* prescribe where MCP servers should be hosted):
   - **Transport:** Local `stdio` vs. Remote `HTTP/SSE`
   - **Domain Scope:** Single bounded context vs. Cross-domain (≥2 bounded contexts) vs. External SaaS
   - **Mutation Profile:** Read-only vs. Mutating business logic
   - **Granularity:** Coarse-grained intent command vs. Generic CRUD / raw DB (critical anti-pattern)
   - **In-Process Embeddability:** `Verified in-process`, `Assumed embeddable (unverified)` (only for **domain-related** MCP servers whose backing domain logic could not be fully verified as in-process callable from the inspected repos), or `External egress (not embeddable)` (never assume third-party SaaS MCPs like GitHub/Slack/Jira can be embedded in-process).
4. **Evaluate all 8 core quality attributes** (`research/evaluation-rubric.md` §4) with explicit **`+` (positive)** and **`-` (negative)** impacts across **Embedded** vs. **Distributed**:
   1. Security & Isolation
   2. Performance & Latency
   3. Reliability & Fault Tolerance
   4. Maintainability & Coupling
   5. Portability & Vendor Lock-in
   6. Scalability & Resource Profile
   7. Operability & Observability
   8. Cost & Engineering Overhead
5. **Assign agent-loop verdicts** (`research/evaluation-rubric.md` §3):
   - **Target agent-loop verdict:** **Embedded** (default when Gates 2–7 are No; note remote sandbox split if Gate 1 is Yes) or **Distributed** (only when ≥1 gate 2–7 is Yes for the agent loop itself).
   - **Migration verdict (for existing agents):** `Keep`, `Migrate to Embedded`, or `Migrate to Distributed`.
   - **Confidence level:** High / Medium / Low (based on evidence completeness). **Cap Confidence at `Medium`** (never `High`) whenever an **Embedded** (`Migrate to Embedded`) verdict relies on an `Assumed embeddable (unverified)` domain-related MCP server, and add `"Verify MCP backing logic can be called in-process via AgentToolPort"` as a mandatory pre-migration verification item.
6. **Check anti-patterns** (`research/evaluation-rubric.md` §8): distributed monolith, anemic domain / CRUD tools, prompt-as-unversioned-API, chatty network agent (>10 hops), partial failure on writes, dual source of truth, static M2M fallback.
7. **Draft an ADR** (`research/evaluation-rubric.md` §6) with reversibility seams (`AgentToolPort`, intent commands, authoritative state in domain DB, portable OTel GenAI telemetry), automated fitness functions, and measurable **exit / rollback criteria**.

---

### Phase 5 — Report Authoring & Validation

Write `evaluations/<name>/report/report.md` following `.agents/skills/embedded-vs-distributed/templates/report.md.template`.

Ensure the report includes:
- No unresolved `{{...}}` template placeholders.
- All required sections: Executive Summary & Recommendation Matrix, System Overview & Topology, Discovered MCP Servers & Tool Surfaces, Per-Agent Deep Dives (with 8-gate check + 8-attribute `+`/`-` matrix), Draft ADR with reversibility seams & exit criteria, and Evidence Index & Research References.
- At least one valid fenced ```` ```mermaid ```` topology diagram (`flowchart` / `graph` / `sequenceDiagram`) showing real repos, agents, MCP servers, LLM inference, and governance plane.
- Exact `repo/path:line` evidence citations backing every material claim.
- Whenever any verdict relies on an `Assumed embeddable (unverified)` domain-related MCP server, emit the unverified in-process MCP disclaimer in **all three places**: (1) a footnote marker on Confidence in Section 1 (e.g., `Medium*`), (2) the `In-Process Embeddability` column + disclaimer callout in Section 3, and (3) a brief disclaimer callout + mandatory `AgentToolPort` verification item in each affected agent's Section 4 deep dive. If no MCP server is unverified, omit the optional disclaimer callouts cleanly.

Validate `report.md` before rendering:

```sh
uv run .agents/skills/embedded-vs-distributed/scripts/render_report.py evaluations/<name>/report/report.md --validate-only
```

Fix any reported validation errors before proceeding to Phase 6.

---

### Phase 6 — HTML & Clickable PDF Generation

Render the final self-contained HTML and clickable PDF artifacts:

```sh
uv run .agents/skills/embedded-vs-distributed/scripts/render_report.py evaluations/<name>/report/report.md
```

This generates:
- `evaluations/<name>/report/report.html` (clickable `#anchor` Table of Contents, verdict badges, inline `<svg>` diagrams)
- `evaluations/<name>/report/report.pdf` (print-quality PDF with clickable TOC links and nested bookmarks)

If Chrome/Chromium is unavailable in the environment, pass `--html-only` to generate `report.html` and note that PDF generation requires a local Chrome/Chromium installation.

Finish by presenting a concise executive summary to the user:
- Headline recommendation matrix (agent, current placement, verdict, migration action, key gate).
- Any critical anti-patterns or artificial MCP seams discovered.
- Clickable `file://` links to `report.md`, `report.html`, `report.pdf`, and `inventory.json`.
- Top open verification items needing human input.
