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
(Filled in when the spec moves to done or dropped: what was built, decisions, numbers, follow-ups.)
