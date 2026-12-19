---
id: 003
name: report-and-pdf-renderer
description: Create Markdown/HTML report templates, Mermaid rendering, and clickable PDF generator
---

# 003 report-and-pdf-renderer

**Depends on:** 001.

## Goal
Build the report templates, report validator, and HTML-to-clickable-PDF rendering pipeline under `.agents/skills/embedded-vs-distributed/` so every evaluation produces three synchronized, executive-ready artifacts in `evaluations/<name>/report/`:
1. `report.md` — comprehensive, well-structured Markdown report with Mermaid diagrams and exact repo file/line citations.
2. `report.html` — self-contained, professionally styled HTML report with rendered SVG diagrams and an interactive/clickable Table of Contents.
3. `report.pdf` — print-quality, clickable PDF generated from the HTML, with PDF outline/bookmarks, clickable Table of Contents links, crisp vector diagrams, clean page breaks, and headers/footers with page numbers.

## Background
The final deliverable of an evaluation is a professional architectural report suitable for engineering leadership, architects, and domain teams. Requirements established during design:
- Must produce **both** a high-quality Markdown report and a professionally formatted **HTML → clickable PDF with Table of Contents** containing rendered architecture/topology diagrams.
- Must cover: Executive Summary (verdict table for all existing & planned agents), System & MCP/Agent Topology (showing how every agent interacts with business logic, directly or via MCP servers), per-agent deep dives (what the agent does, current vs. recommended placement across Embedded / Distributed / Hybrid, 8-attribute `+`/`-` trade-off matrix, migration path / ADR draft), and Research & Evidence Citations.

## Approach
1. Create a canonical Markdown report template at `.agents/skills/embedded-vs-distributed/templates/report.md.template` defining all required sections:
   - Executive Summary & Recommendation Matrix (existing + planned agents, current placement, recommended verdict: Embedded / Distributed / Hybrid, migration action, confidence).
   - System Overview & Agent/MCP Topology (Mermaid architecture diagram showing repos, domain bounded contexts, agents, MCP servers, and business-logic call paths).
   - Discovered MCP Servers & Tool Surfaces (inventory table + business-logic coupling analysis).
   - Per-Agent Deep Dives (one section per existing or planned agent):
     - Agent Profile & Business-Logic Interaction Map (how it works, tools/MCPs used, read vs. write/transactional boundaries, data sensitivity, session profile).
     - 8-Attribute Quality Trade-Off Matrix (Security & Isolation, Performance & Latency, Reliability & Fault Tolerance, Maintainability & Coupling, Portability & Vendor Lock-in, Scalability & Resource Profile, Operability & Observability, Cost & Engineering Overhead — each with explicit `+` and `-` impacts for Embedded, Distributed, and Hybrid).
     - Verdict, Migration / Implementation Guidance & Key Risks.
   - Draft Architecture Decision Record (ADR) with explicit reversibility and exit criteria.
   - Evidence Index & Research References.
2. Create a professional HTML/CSS print-and-screen template (`.agents/skills/embedded-vs-distributed/templates/report.html.template`) featuring:
   - Clean editorial typography, cover/title block, auto-generated clickable Table of Contents with anchor links, styled verdict badges (Embedded / Distributed / Hybrid), readable multi-column trade-off tables, callout boxes, `@page` print CSS (margins, running headers/footers, page numbers, `break-inside: avoid` on tables/diagrams/cards).
3. Implement `.agents/skills/embedded-vs-distributed/scripts/render_report.py` (PEP 723 `uv` single-file script):
   - Validates `report.md` against required sections (presence of all 8 quality attributes, 3-way verdicts, TOC headings, no unresolved template placeholders).
   - Converts `report.md` to self-contained `report.html`, generating stable heading IDs and a clickable Table of Contents.
   - Renders fenced ```` ```mermaid ```` blocks into crisp inline SVG diagrams (e.g., via Playwright/Chromium mermaid rendering or `mmdc` when available, with clean fallback and clear error reporting if a diagram fails to render).
   - Renders `report.html` to `report.pdf` using headless Chromium (via Playwright) or WeasyPrint — verifying that the resulting PDF has clickable internal TOC links, PDF outline/bookmarks, vector SVGs, and non-zero page count.
   - Supports `--validate-only`, `--html-only`, and full Markdown → HTML → PDF pipeline.
4. Add a verification test using a rich sample `report.md` (with Mermaid diagrams, 8-attribute matrices, and MCP topology) and verify the generated PDF programmatically (e.g., using `pypdf` / `pymupdf` to assert page count > 1, clickable internal link annotations in the TOC, and PDF bookmarks/outline entries).

## Verification
- `uv run .agents/skills/embedded-vs-distributed/scripts/render_report.py --help` exits 0.
- Running `render_report.py` on a sample multi-agent `report.md` produces valid `report.html` (with inline `<svg>` diagrams and clickable `#anchor` TOC links) and `report.pdf`.
- Automated PDF verification confirms: valid PDF, non-empty pages, embedded internal link annotations (clickable TOC), and PDF outline/bookmarks.
- `uv run .agents/skills/gh-spec-driven/scripts/gh-spec-manager.py check` passes.

## Out of scope
- Performing the actual codebase analysis of target repos (covered by `002-repo-sync-and-scanner` and `004-embedded-vs-distributed-skill`).

## Result
Implemented the Markdown/HTML report templates, report validator, Mermaid-to-inline-SVG renderer, and clickable PDF generation pipeline under `.agents/skills/embedded-vs-distributed/`:

- **Markdown template** (`.agents/skills/embedded-vs-distributed/templates/report.md.template`): covers Title & metadata block, Executive Summary & Recommendation Matrix (existing + planned agents, 3-way target verdicts, migration verdicts, confidence), System Overview & Agent/MCP Topology (Mermaid flowchart + bounded context map), Discovered MCP Servers & Tool Surfaces (4-axis classification), Per-Agent Deep Dives (profile, ordered 8-gate check, full 8-attribute `+`/`-` trade-off matrix aligned with `research/evaluation-rubric.md`), Draft ADR with reversibility seams and exit criteria, and Evidence Index & Research References (`[S1]`–`[S5]`).
- **HTML/CSS print-and-screen template** (`.agents/skills/embedded-vs-distributed/templates/report.html.template`): clean editorial typography, cover/title block, clickable `#anchor` Table of Contents card, styled verdict badges (`Embedded`, `Distributed`, `Hybrid`), green/red `+`/`-` markers, readable tables, callouts, and `@page` print CSS (margins, running headers/footers, page numbers, `break-inside: avoid`).
- **Renderer & validator CLI** (`.agents/skills/embedded-vs-distributed/scripts/render_report.py`): PEP 723 single-file `uv` script (`markdown2`, `pydantic`, `pypdf`). Validates required sections, all 8 quality attributes, 3-way verdicts, unresolved `{{...}}` placeholders, and Mermaid fences. Renders Mermaid diagrams via `mmdc` → headless Chrome + local `mermaid.min.js` → built-in deterministic offline SVG renderer (`flowchart`/`graph` and `sequenceDiagram`). Exports `report.pdf` via headless Chrome/Chromium (`--headless=new --print-to-pdf`), injects nested PDF outline/bookmarks via `pypdf` from Chrome's named destinations, and verifies page count, internal link annotations, and outline entries. Supports `--validate-only`, `--html-only`, `--strict-mermaid`, `--json`, and `-v/--verbose`.
- **Automated tests** (`.agents/skills/embedded-vs-distributed/scripts/tests/test_render_report.py`): 6/6 tests passing (`pytest`). End-to-end sample multi-agent report produced `report.html` (34 KB, 2 inline `<svg>` diagrams, clickable `#anchor` TOC links, verdict badges) and `report.pdf` (5 pages, 14 clickable internal TOC link annotations, 14 matching PDF outline bookmarks) in ~0.7 s.

### Decisions & Limitations
- Chose **headless Chrome/Chromium + `pypdf` bookmark injection** over WeasyPrint because `pango`/`cairo` native libraries are not installed on this host, whereas Google Chrome/Chromium is available and emits exact named destinations and clickable `/Link` annotations directly from CSS `@page` HTML.
- Included a built-in pure-Python SVG renderer for `flowchart`/`graph` and `sequenceDiagram` so offline/sandboxed runs always produce crisp vector `<svg>` diagrams even when `mmdc` and `mermaid.min.js` are absent. Pass `--strict-mermaid` to require `mmdc` or local `mermaid.min.js`.
- Verified offline with `gh-spec-manager.py check --offline`; live GitHub sync awaits coordinator merge/push.
