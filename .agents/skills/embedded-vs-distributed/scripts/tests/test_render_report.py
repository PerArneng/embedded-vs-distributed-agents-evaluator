"""Automated tests for render_report.py (validation, Mermaid SVG, HTML, and clickable PDF)."""

from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest
from pypdf import PdfReader

SCRIPT_PATH = Path(__file__).resolve().parent.parent / "render_report.py"
TEMPLATE_PATH = SCRIPT_PATH.parent.parent / "templates" / "report.html.template"

_SPEC = importlib.util.spec_from_file_location("render_report", SCRIPT_PATH)
assert _SPEC is not None and _SPEC.loader is not None
render_report = importlib.util.module_from_spec(_SPEC)
sys.modules["render_report"] = render_report
_SPEC.loader.exec_module(render_report)


SAMPLE_REPORT_MD = """\
# Acme Claims Platform — Embedded vs. Distributed AI Agents Evaluation

| Field | Value |
| --- | --- |
| **System / Scope** | Acme Claims Platform (3 repositories evaluated) |
| **Evaluation Date** | 2026-12-19 |
| **Overall Posture** | Hybrid (embedded domain loops + centralized MCP egress gateway) |

---

## 1. Executive Summary & Recommendation Matrix

We evaluated two existing AI agents and one planned agent across the Acme Claims Platform (`claims-service`, `triage-agent`, and `integrations-mcp`). The primary takeaway is to keep single-context transactional reasoning **Embedded** while centralizing governance and external SaaS tool egress behind a **Hybrid** gateway.

### Recommendation Matrix

| Agent / Candidate | Status | Bounded Context | Current Placement | Recommended Verdict | Migration Action | Confidence |
| --- | --- | --- | --- | --- | --- | --- |
| FNOL Intake Agent | Existing | Claims Intake (`claims-service`) | Embedded | **Embedded** | Keep | High |
| Triage Coordinator | Existing | Claims Intake (`triage-agent`) | Distributed | **Hybrid** | Migrate to Embedded | High |
| Sandbox Doc Parser | Planned | Document Ops (`doc-ops`) | N/A | **Distributed** | Adopt Hybrid Governance | Medium |

> **Summary:** Avoid governance-by-relocation. Standardize telemetry, policy, and OAuth token vending via SDK and egress gateway rather than moving every agent loop onto a separate runtime `[S1][S4]`.

---

## 2. System Overview & Agent/MCP Topology

The platform consists of three repositories spanning Claims Intake and External Integrations.

### Architecture & Call-Path Topology

```mermaid
flowchart LR
  subgraph Claims["Claims Bounded Context"]
    Agent["FNOL Intake Agent"]
    Service["ClaimsApplicationService"]
    DB[("Claims DB")]
    Agent -->|"in-process AgentToolPort"| Service
    Service --> DB
  end

  subgraph Gov["Central Governance Plane"]
    GW["MCP Egress Gateway"]
    Obs["OTel GenAI + Evals"]
  end

  subgraph Ext["External Systems"]
    LLM["Foundation Model API"]
    CRM["External CRM SaaS"]
  end

  Agent -->|"HTTPS inference"| LLM
  Agent -.->|"OTel spans"| Obs
  Agent -->|"remote HTTP/SSE"| GW
  GW --> CRM
```

### Runtime Sequence

```mermaid
sequenceDiagram
  participant User as Adjuster
  participant Agent as FNOL Agent
  participant Domain as Claims Service
  participant GW as MCP Gateway
  User->>Agent: Submit claim narrative
  Agent->>Domain: CreateDraftClaim (in-process)
  Domain-->>Agent: ClaimDraftCreated
  Agent->>GW: FetchPolicySummary (remote)
  GW-->>Agent: PolicySummary
  Agent-->>User: Draft claim ready for review
```

---

## 3. Discovered MCP Servers & Tool Surfaces

### MCP Server Inventory

| MCP Server | Repo & Location | Transport | Scope | Mutation Profile | Granularity | Verdict |
| --- | --- | --- | --- | --- | --- | --- |
| `integrations-mcp` | `integrations-mcp/src/server.ts:42` | Remote `HTTP/SSE` | External SaaS | Read-only | Intent command | Justified egress Gateway (**Hybrid**) |
| `claims-internal-mcp` | `triage-agent/mcp/claims.py:18` | Remote `HTTP/SSE` | Domain-internal | Mutating | CRUD | Artificial distributed seam — refactor to `AgentToolPort` |

---

## 4. Per-Agent Deep Dives

### 4.1 FNOL Intake Agent (Existing)

**Verdict:** **Embedded** · **Migration Action:** **Keep** · **Confidence:** High

#### 8-Attribute Quality Trade-Off Matrix

| Quality Attribute | Embedded (In-Process) | Distributed (Dedicated Runtime) | Hybrid (Embedded Loop + Central Governance) | Evidence |
| --- | --- | --- | --- | --- |
| **Security & Isolation** | **+** Fewer hops and secrets in transit<br>**-** Host blast radius | **+** Per-session microVM isolation<br>**-** Extra delegated tokens | **+** Minimal internal surface plus central policy<br>**-** Dual enforcement discipline | `claims-service/src/auth.py:12` |
| **Performance & Latency** | **+** In-process tool calls (~1 ms)<br>**-** Shared host thread pool | **+** Isolated compute<br>**-** Adds 1+k network round trips | **+** Zero overhead on local tools<br>**-** Egress hop for SaaS | `claims-service/src/agent.py:88` |
| **Reliability & Fault Tolerance** | **+** Local ACID transactions<br>**-** Shared host fate | **+** Blast-radius isolation<br>**-** Extra serial deps lower uptime | **+** ACID local writes + fallback<br>**-** External retries need idempotency | `claims-service/src/tx.py:45` |
| **Maintainability & Coupling** | **+** Single deploy, shared types<br>**-** Risk of leaking internals | **+** Independent lifecycle<br>**-** Distributed monolith lockstep | **+** Clean `AgentToolPort` boundary<br>**-** Port governance required | `claims-service/src/ports.py:10` |
| **Portability & Vendor Lock-in** | **+** Open SDK + OTel spans<br>**-** Model API adapter needed | **+** Open MCP/A2A protocols<br>**-** Proprietary runtime lock-in | **+** Portable loop + swappable edges<br>**-** Partial gateway coupling | `claims-service/pyproject.toml:14` |
| **Scalability & Resource Profile** | **+** Zero extra runtime infra<br>**-** Couples scaling to host | **+** Scale-to-zero active CPU<br>**-** Warm pools & quota caps | **+** Steady local + bursty sandboxes<br>**-** Monitor host headroom | `claims-service/deploy/svc.yaml:22` |
| **Operability & Observability** | **+** Single unified trace<br>**-** Self-wire GenAI spans | **+** Managed fleet dashboards<br>**-** Trace fragmentation | **+** Single trace to central ADOT<br>**-** Keep conventions consistent | `claims-service/src/otel.py:30` |
| **Cost & Engineering Overhead** | **+** Runs on existing compute<br>**-** Library wiring effort | **+** Shared platform primitives<br>**-** Warm pools & multi-account TCO | **+** Avoids runtime floor<br>**-** Pays egress gateway meters | `infra/terraform/main.tf:19` |

#### Verdict & Guidance

Keep the FNOL Intake Agent **Embedded** inside `claims-service` behind `AgentToolPort`.

### 4.2 Triage Coordinator (Existing)

**Verdict:** **Hybrid** · **Migration Action:** **Migrate to Embedded** · **Confidence:** High

Currently deployed remotely in `triage-agent`, calling `claims-internal-mcp` over synchronous HTTP for single-context reads and writes. None of gates 1–7 trigger.

---

## 5. Draft Architecture Decision Record (ADR)

### ADR-001: Placement Topology for Acme Claims AI Agents

- **Status:** Proposed
- **Date:** 2026-12-19
- **Decision Owner:** Claims Platform Architecture Group

#### Decision

Adopt **Hybrid** posture: keep single-context agent loops **Embedded** inside their owning bounded context behind `AgentToolPort`, and route external SaaS egress and untrusted code execution through centralized **Distributed** gateway/sandbox services.

#### Reversibility & Exit Criteria

- Hexagonal `AgentToolPort` allows swapping in-process vs. remote MCP adapters without rewriting domain code.
- Exit trigger: extract loop to a dedicated runtime if p95 host thread contention exceeds 15% or session durations exceed 5 minutes.

---

## 6. Evidence Index & Research References

| ID | Repository | File & Line Citation | Observation |
| --- | --- | --- | --- |
| E1 | `claims-service` | `src/agent.py:88` | In-process LangGraph loop calling `ClaimsApplicationService` |
| E2 | `triage-agent` | `mcp/claims.py:18` | Remote mutating CRUD MCP endpoint over HTTP |

### Research References

- **`[S1]`** *Architecting Enterprise AI Agents* (`research/sources/architecting-enterprise-ai-agents.md`)
- **`[S4]`** *Embedded vs. Distributed AI Agents in Enterprise Domain Systems* (`research/sources/embedded-vs-distributed-ai-agents-in-enterprise-domain-systems.md`)
"""


def test_validate_markdown_passes_sample() -> None:
    report = render_report.validate_markdown(SAMPLE_REPORT_MD)
    assert report.valid is True
    assert len(report.attributes_found) == 8
    assert set(report.verdicts_found) == {"Embedded", "Distributed", "Hybrid"}
    assert report.mermaid_count == 2
    assert report.issues == []


def test_validate_markdown_catches_errors() -> None:
    broken = "# Minimal Title\n\n## Executive Summary\n\nUnresolved {{FOO_BAR}}.\n\n```mermaid\n\n```\n"
    report = render_report.validate_markdown(broken)
    assert report.valid is False
    codes = {i.code for i in report.issues}
    assert "unresolved_placeholder" in codes
    assert "missing_attribute" in codes
    assert "missing_verdict" in codes
    assert "missing_section" in codes
    assert "empty_mermaid" in codes


def test_builtin_mermaid_renders_flowchart_and_sequence() -> None:
    fc_svg = render_report.render_mermaid_to_svg_builtin(
        'flowchart LR\n  subgraph G["Ctx"]\n    A["Agent"] -->|"call"| B[("DB")]\n  end\n',
        1,
    )
    assert "<svg" in fc_svg and "</svg>" in fc_svg
    assert "Agent" in fc_svg and "DB" in fc_svg and "Ctx" in fc_svg

    seq_svg = render_report.render_mermaid_to_svg_builtin(
        "sequenceDiagram\n  User->>Agent: Hello\n  Agent-->>User: Hi\n",
        2,
    )
    assert "<svg" in seq_svg and "</svg>" in seq_svg
    assert "User" in seq_svg and "Hello" in seq_svg


def test_builtin_mermaid_rejects_unsupported_type() -> None:
    with pytest.raises(render_report.ScriptFailure):
        render_report.render_mermaid_to_svg_builtin("pie\n  \"A\": 50\n  \"B\": 50\n", 1)


def test_end_to_end_validate_only_and_html_only(tmp_path: Path) -> None:
    md_path = tmp_path / "report.md"
    md_path.write_text(SAMPLE_REPORT_MD, encoding="utf-8")

    # --validate-only writes no files
    res_val = subprocess.run(
        [sys.executable, str(SCRIPT_PATH), str(md_path), "--validate-only", "--json"],
        capture_output=True,
        text=True,
    )
    assert res_val.returncode == 0, res_val.stderr
    assert not md_path.with_suffix(".html").exists()
    assert not md_path.with_suffix(".pdf").exists()

    # --html-only writes styled HTML with inline SVG and clickable TOC
    res_html = subprocess.run(
        [sys.executable, str(SCRIPT_PATH), str(md_path), "--html-only", "--template", str(TEMPLATE_PATH), "--json"],
        capture_output=True,
        text=True,
    )
    assert res_html.returncode == 0, res_html.stderr
    html_path = md_path.with_suffix(".html")
    assert html_path.is_file()
    html_text = html_path.read_text(encoding="utf-8")
    assert "<svg " in html_text
    assert html_text.count("<svg ") == 2
    assert 'class="toc-card"' in html_text
    assert 'href="#1-executive-summary-recommendation-matrix"' in html_text
    assert "badge-embedded" in html_text
    assert "badge-distributed" in html_text
    assert "badge-hybrid" in html_text
    assert "{{" not in html_text


def test_end_to_end_full_pdf_with_clickable_toc_and_bookmarks(tmp_path: Path) -> None:
    md_path = tmp_path / "report.md"
    md_path.write_text(SAMPLE_REPORT_MD, encoding="utf-8")

    res = subprocess.run(
        [sys.executable, str(SCRIPT_PATH), str(md_path), "--template", str(TEMPLATE_PATH), "--json"],
        capture_output=True,
        text=True,
    )
    assert res.returncode == 0, res.stderr
    payload = json.loads(res.stdout)
    assert payload["validation"]["valid"] is True
    assert payload["diagram_count"] == 2

    pdf_path = Path(payload["pdf_path"])
    assert pdf_path.is_file() and pdf_path.stat().st_size > 10_000

    # Independently verify PDF using pypdf
    reader = PdfReader(str(pdf_path))
    assert len(reader.pages) > 1

    # Verify clickable internal link annotations in the TOC
    internal_dests: list[str] = []
    for page in reader.pages:
        for annot_ref in page.get("/Annots") or []:
            annot = annot_ref.get_object()
            if annot.get("/Subtype") == "/Link" and annot.get("/Dest") is not None:
                internal_dests.append(str(annot["/Dest"]).lstrip("/"))
    assert len(internal_dests) >= 6

    # Verify PDF outline / bookmarks are populated
    def flatten_titles(outline: list[object]) -> list[str]:
        titles: list[str] = []
        for item in outline:
            if isinstance(item, list):
                titles.extend(flatten_titles(item))
            elif hasattr(item, "title") and item.title:
                titles.append(str(item.title))
        return titles

    bookmark_titles = flatten_titles(list(reader.outline))
    assert len(bookmark_titles) >= 6
    assert any("Executive Summary" in t for t in bookmark_titles)
    assert any("Architecture Decision Record" in t for t in bookmark_titles)
