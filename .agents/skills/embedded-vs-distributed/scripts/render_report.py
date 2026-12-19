#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.12"
# dependencies = [
#     "markdown2>=2.4",
#     "pydantic>=2.7",
#     "pypdf>=5.0",
# ]
# ///
"""Validate Markdown reports and render styled HTML and clickable PDF artifacts.

What it does:
  Validates an evaluation `report.md` against the `research/evaluation-rubric.md`
  requirements (all 8 quality attributes, 3-way verdicts, required section
  headings, no unresolved `{{...}}` placeholders, and valid Mermaid blocks).
  Converts `report.md` into a self-contained `report.html` with stable heading
  IDs, an auto-generated clickable `#anchor` Table of Contents, styled verdict
  badges, and inline `<svg>` diagrams rendered from fenced ```mermaid blocks.
  Finally renders `report.html` to a print-quality `report.pdf` via headless
  Chrome/Chromium and injects nested PDF outline/bookmarks via `pypdf` using the
  named destinations emitted by Chrome.

  Mermaid renderer selection order:
    1. Local `mmdc` CLI if installed on PATH.
    2. Headless Chrome/Chromium with a local `mermaid.min.js` (via --mermaid-js,
       MERMAID_JS_PATH, or `.agents/skills/embedded-vs-distributed/assets/`).
    3. Built-in pure-Python vector SVG renderer for `flowchart`/`graph` and
       `sequenceDiagram` (works fully offline; disabled by --strict-mermaid).

Output:
  stdout  Human-readable summary, or JSON `RenderResult` with --json. This is
          plain output, not logging, so it can be piped (e.g. `| jq`).
  stderr  Log lines: "YYYY-MM-DD HH:MM LEVEL message key=value ...".
          Levels: DEBUG (only with -v), INFO, WARN, ERROR, FAIL.

Exit codes:
  0  success
  1  failure (validation error, rendering failure, or missing dependency; a FAIL
     line on stderr says why)
  2  invalid command line (printed by argparse)

Side effects:
  Writes `report.html` (unless --validate-only) and `report.pdf` (unless
  --validate-only or --html-only). Runs local Chrome/Chromium in a temporary
  user-data directory when generating PDFs.

Examples:
  ./render_report.py evaluations/acme/report/report.md --validate-only
  ./render_report.py evaluations/acme/report/report.md --html-only
  ./render_report.py evaluations/acme/report/report.md --json | jq .pdf

--help output:
[BEGIN HELP]
  $ render_report.py --help
  usage: render_report.py [-h] [--html-out PATH] [--pdf-out PATH]
                          [--template PATH] [--mermaid-js PATH]
                          [--validate-only] [--html-only] [--strict-mermaid]
                          [--json] [-v]
                          REPORT_MD

  Validate Markdown reports and render styled HTML and clickable PDF artifacts.

  positional arguments:
    REPORT_MD          path to input report.md

  options:
    -h, --help         show this help message and exit
    --html-out PATH    output HTML path (default: <report_md>.html)
    --pdf-out PATH     output PDF path (default: <report_md>.pdf)
    --template PATH    HTML report template path
    --mermaid-js PATH  optional local mermaid.min.js for Chrome SVG rendering
    --validate-only    validate report.md without writing HTML or PDF
    --html-only        render report.html only (skip PDF generation)
    --strict-mermaid   require mmdc or local mermaid.js; fail instead of using
                       built-in SVG renderer
    --json             print RenderResult JSON to stdout
    -v, --verbose      log DEBUG lines too
[END HELP]
"""

from __future__ import annotations

import argparse
import html as html_mod
import json
import logging
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from collections import defaultdict, deque
from collections.abc import Callable
from datetime import date
from pathlib import Path
from typing import Literal

import markdown2
from pydantic import BaseModel, ConfigDict
from pypdf import PdfReader, PdfWriter
from pypdf.generic import IndirectObject

log = logging.getLogger("render_report")


# --------------------------------------------------------------------------- logging

# Rename the stdlib levels to the four-letter house style.
logging.addLevelName(logging.WARNING, "WARN")
logging.addLevelName(logging.CRITICAL, "FAIL")

_RESET = "\033[0m"
_KEY_STYLE = "\033[1;97m"  # bold bright white
_TIME_STYLE = "\033[2m"  # dim
_LEVEL_STYLES = {
    logging.DEBUG: "\033[36m",  # cyan
    logging.INFO: "\033[32m",  # green
    logging.WARNING: "\033[33m",  # yellow
    logging.ERROR: "\033[31m",  # red
    logging.CRITICAL: "\033[1;97;41m",  # bold white on red
}
_KEY_RE = re.compile(r"(?<![\w.\-/=])([A-Za-z_][\w.\-]*)=")


class LogFormatter(logging.Formatter):
    """Formats `2021-01-12 15:56 INFO message key=value`, colored when writing to a TTY."""

    def __init__(self, color: bool) -> None:
        super().__init__(datefmt="%Y-%m-%d %H:%M")
        self.color = color

    def format(self, record: logging.LogRecord) -> str:
        stamp = self.formatTime(record, self.datefmt)
        level = record.levelname
        message = record.getMessage()
        if self.color:
            stamp = f"{_TIME_STYLE}{stamp}{_RESET}"
            level = f"{_LEVEL_STYLES.get(record.levelno, '')}{level}{_RESET}"
            message = _KEY_RE.sub(rf"{_KEY_STYLE}\1{_RESET}=", message)
        line = f"{stamp} {level} {message}"
        if record.exc_info:
            line += "\n" + self.formatException(record.exc_info)
        return line


def setup_logging(verbose: bool) -> None:
    handler = logging.StreamHandler(sys.stderr)
    color = sys.stderr.isatty() and "NO_COLOR" not in os.environ
    handler.setFormatter(LogFormatter(color))
    root = logging.getLogger()
    root.handlers[:] = [handler]
    root.setLevel(logging.DEBUG if verbose else logging.INFO)


def kv(**fields: object) -> str:
    """Render fields as `key=value` pairs; strings with spaces or quotes are JSON-quoted."""
    return " ".join(f"{key}={_fmt_value(value)}" for key, value in fields.items())


def _fmt_value(value: object) -> str:
    if isinstance(value, Path):
        value = str(value)
    if isinstance(value, str):
        needs_quotes = value == "" or any(c.isspace() or c in "\"'=" for c in value)
        return json.dumps(value, ensure_ascii=False) if needs_quotes else value
    if isinstance(value, float):
        return f"{value:.3f}".rstrip("0").rstrip(".")
    if isinstance(value, (list, tuple, set, frozenset)):
        return "[" + ",".join(_fmt_value(v) for v in value) + "]"
    if isinstance(value, BaseModel):
        return value.model_dump_json()
    return str(value)


class ScriptFailure(Exception):
    """Raised for an expected, explainable failure. main() logs it as FAIL and exits 1."""


# --------------------------------------------------------------------------- constants

REQUIRED_QUALITY_ATTRIBUTES: tuple[str, ...] = (
    "Security & Isolation",
    "Performance & Latency",
    "Reliability & Fault Tolerance",
    "Maintainability & Coupling",
    "Portability & Vendor Lock-in",
    "Scalability & Resource Profile",
    "Operability & Observability",
    "Cost & Engineering Overhead",
)

REQUIRED_VERDICTS: tuple[str, ...] = (
    "Embedded",
    "Distributed",
    "Hybrid",
)

REQUIRED_SECTION_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("Executive Summary", re.compile(r"executive\s+summary", re.IGNORECASE)),
    ("System Overview / Topology", re.compile(r"system\s+overview|topology", re.IGNORECASE)),
    ("MCP Servers", re.compile(r"\bmcp\b", re.IGNORECASE)),
    ("Agent Deep Dives", re.compile(r"deep\s+dive|per-agent|agent\s+evaluation", re.IGNORECASE)),
    ("Architecture Decision Record (ADR)", re.compile(r"\badr\b|architecture\s+decision\s+record", re.IGNORECASE)),
    ("Evidence / References", re.compile(r"evidence|research\s+references", re.IGNORECASE)),
)

DEFAULT_TEMPLATE_PATH = Path(__file__).resolve().parent.parent / "templates" / "report.html.template"
DEFAULT_MERMAID_ASSETS = Path(__file__).resolve().parent.parent / "assets" / "mermaid.min.js"

PLACEHOLDER_RE = re.compile(r"\{\{[A-Z0-9_]+\}\}")
MERMAID_FENCE_RE = re.compile(r"```mermaid[ \t]*\r?\n(.*?)```", re.DOTALL | re.IGNORECASE)
HEADING_RE = re.compile(r"<h([1-6])([^>]*)>(.*?)</h\1>", re.DOTALL | re.IGNORECASE)
TAG_RE = re.compile(r"<[^>]+>")


# --------------------------------------------------------------------------- models


class Heading(BaseModel):
    model_config = ConfigDict(frozen=True)

    level: int
    text: str
    slug: str


class ValidationIssue(BaseModel):
    model_config = ConfigDict(frozen=True)

    severity: Literal["error", "warn"]
    code: str
    message: str


class ValidationReport(BaseModel):
    model_config = ConfigDict(frozen=True)

    valid: bool
    title: str
    heading_count: int
    mermaid_count: int
    attributes_found: list[str]
    verdicts_found: list[str]
    issues: list[ValidationIssue]


class DiagramNode(BaseModel):
    model_config = ConfigDict(frozen=True)

    node_id: str
    label: str
    shape: Literal["rect", "rounded", "db", "circle", "diamond"] = "rect"
    subgraph: str | None = None


class DiagramEdge(BaseModel):
    model_config = ConfigDict(frozen=True)

    source: str
    target: str
    label: str = ""
    style: Literal["solid", "dotted", "thick"] = "solid"


class SubgraphDef(BaseModel):
    model_config = ConfigDict(frozen=True)

    subgraph_id: str
    label: str


class PdfVerification(BaseModel):
    model_config = ConfigDict(frozen=True)

    page_count: int
    internal_link_count: int
    toc_link_targets: list[str]
    outline_count: int
    outline_titles: list[str]


class RenderResult(BaseModel):
    model_config = ConfigDict(frozen=True)

    input_md: Path
    validation: ValidationReport
    html_path: Path | None = None
    pdf_path: Path | None = None
    mermaid_renderer: str | None = None
    diagram_count: int = 0
    pdf_verification: PdfVerification | None = None


# --------------------------------------------------------------------------- pure core: validation


def _strip_fenced_code(md_text: str) -> str:
    return re.sub(r"```.*?```", "", md_text, flags=re.DOTALL)


def _strip_html_tags(text: str) -> str:
    return html_mod.unescape(TAG_RE.sub("", text)).strip()


def slugify(text: str) -> str:
    clean = _strip_html_tags(text).lower()
    clean = re.sub(r"[^\w\s-]", "", clean)
    clean = re.sub(r"[\s_-]+", "-", clean).strip("-")
    return clean or "section"


def extract_markdown_headings(md_text: str) -> list[tuple[int, str]]:
    headings: list[tuple[int, str]] = []
    in_fence = False
    for line in md_text.splitlines():
        if line.lstrip().startswith("```"):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        match = re.match(r"^(#{1,6})\s+(.*?)\s*#*\s*$", line)
        if match:
            headings.append((len(match.group(1)), match.group(2).strip()))
    return headings


def validate_markdown(md_text: str) -> ValidationReport:
    """Validate report Markdown against rubric requirements and template hygiene."""
    issues: list[ValidationIssue] = []
    if not md_text.strip():
        issues.append(ValidationIssue(severity="error", code="empty_report", message="report Markdown is empty"))

    body_no_code = _strip_fenced_code(md_text)
    headings = extract_markdown_headings(md_text)
    title = next((text for level, text in headings if level == 1), "Architecture Evaluation Report")

    if not any(level == 1 for level, _ in headings):
        issues.append(ValidationIssue(severity="error", code="missing_h1", message="missing top-level '# Title' heading"))

    if not any(level >= 2 for level, _ in headings):
        issues.append(ValidationIssue(severity="error", code="missing_toc_headings", message="no h2+ headings found for Table of Contents"))

    # Unresolved placeholders
    placeholders = sorted(set(PLACEHOLDER_RE.findall(body_no_code)))
    if placeholders:
        issues.append(
            ValidationIssue(
                severity="error",
                code="unresolved_placeholder",
                message=f"unresolved template placeholders found: {', '.join(placeholders[:10])}",
            )
        )

    # Required sections
    heading_texts = [text for _, text in headings]
    for section_name, pattern in REQUIRED_SECTION_PATTERNS:
        if not any(pattern.search(h) for h in heading_texts):
            issues.append(
                ValidationIssue(
                    severity="error",
                    code="missing_section",
                    message=f"missing required section heading matching '{section_name}'",
                )
            )

    # 8 exact quality attributes
    lower_body = body_no_code.lower()
    attrs_found: list[str] = []
    for attr in REQUIRED_QUALITY_ATTRIBUTES:
        if attr.lower() in lower_body:
            attrs_found.append(attr)
        else:
            issues.append(
                ValidationIssue(
                    severity="error",
                    code="missing_attribute",
                    message=f"missing required quality attribute '{attr}'",
                )
            )

    # 3-way verdicts
    verdicts_found: list[str] = []
    for verdict in REQUIRED_VERDICTS:
        if re.search(rf"\b{re.escape(verdict)}\b", body_no_code, re.IGNORECASE):
            verdicts_found.append(verdict)
        else:
            issues.append(
                ValidationIssue(
                    severity="error",
                    code="missing_verdict",
                    message=f"missing 3-way verdict label '{verdict}'",
                )
            )

    # Mermaid blocks
    mermaid_blocks = [m.group(1) for m in MERMAID_FENCE_RE.finditer(md_text)]
    for idx, block in enumerate(mermaid_blocks, start=1):
        if not block.strip():
            issues.append(
                ValidationIssue(
                    severity="error",
                    code="empty_mermaid",
                    message=f"mermaid diagram #{idx} is empty",
                )
            )

    valid = not any(i.severity == "error" for i in issues)
    return ValidationReport(
        valid=valid,
        title=title,
        heading_count=len(headings),
        mermaid_count=len(mermaid_blocks),
        attributes_found=attrs_found,
        verdicts_found=verdicts_found,
        issues=issues,
    )


# --------------------------------------------------------------------------- pure core: built-in mermaid -> svg


_NODE_DEF_PATTERNS: tuple[tuple[Literal["rect", "rounded", "db", "circle", "diamond"], re.Pattern[str]], ...] = (
    ("db", re.compile(r"^([A-Za-z0-9_.-]+)\[\((.+?)\)\]$")),
    ("rounded", re.compile(r"^([A-Za-z0-9_.-]+)\(\[(.+?)\]\)$")),
    ("circle", re.compile(r"^([A-Za-z0-9_.-]+)\(\((.+?)\)\)$")),
    ("diamond", re.compile(r"^([A-Za-z0-9_.-]+)\{(.+?)\}$")),
    ("rect", re.compile(r"^([A-Za-z0-9_.-]+)\[(.+?)\]$")),
    ("rounded", re.compile(r"^([A-Za-z0-9_.-]+)\((.+?)\)$")),
)

_EDGE_SPLIT_RE = re.compile(
    r"^\s*(.+?)\s*(<-->|-->|-\.->|==>|---|-\.-)\s*(?:\|([^|]*)\|\s*)?(.+?)\s*$"
)


def _strip_quotes(label: str) -> str:
    text = label.strip()
    if len(text) >= 2 and text[0] == text[-1] and text[0] in {'"', "'"}:
        text = text[1:-1]
    return text.replace("<br/>", "\n").replace("<br>", "\n").replace("\\n", "\n")


def _parse_node_token(raw: str) -> tuple[str, str | None, Literal["rect", "rounded", "db", "circle", "diamond"]]:
    token = raw.strip()
    # Strip optional inline class suffix :::className
    token = re.sub(r":::[A-Za-z0-9_-]+$", "", token).strip()
    for shape, pattern in _NODE_DEF_PATTERNS:
        m = pattern.match(token)
        if m:
            return m.group(1), _strip_quotes(m.group(2)), shape
    bare_id = re.sub(r"[^A-Za-z0-9_.-]", "_", token)
    return bare_id, None, "rect"


def _parse_flowchart(lines: list[str]) -> tuple[str, list[SubgraphDef], list[DiagramNode], list[DiagramEdge]]:
    header = lines[0].strip()
    m_dir = re.match(r"^(?:flowchart|graph)\s+(LR|RL|TD|TB|BT)\b", header, re.IGNORECASE)
    direction = (m_dir.group(1).upper() if m_dir else "LR")
    if direction == "TB":
        direction = "TD"

    subgraphs: list[SubgraphDef] = []
    sg_stack: list[str] = []
    nodes_map: dict[str, DiagramNode] = {}
    edges: list[DiagramEdge] = []

    def upsert_node(node_id: str, label: str | None, shape: Literal["rect", "rounded", "db", "circle", "diamond"]) -> None:
        current_sg = sg_stack[-1] if sg_stack else None
        existing = nodes_map.get(node_id)
        if existing is None:
            nodes_map[node_id] = DiagramNode(
                node_id=node_id,
                label=label if label is not None else node_id,
                shape=shape,
                subgraph=current_sg,
            )
        else:
            new_label = label if (label is not None and existing.label == existing.node_id) else existing.label
            new_shape = shape if (label is not None and existing.shape == "rect") else existing.shape
            new_sg = existing.subgraph or current_sg
            nodes_map[node_id] = DiagramNode(
                node_id=node_id,
                label=new_label,
                shape=new_shape,
                subgraph=new_sg,
            )

    for raw_line in lines[1:]:
        line = raw_line.strip()
        if not line or line.startswith("%%") or line.startswith("classDef ") or line.startswith("class ") or line.startswith("style ") or line.startswith("linkStyle "):
            continue
        if line.lower().startswith("subgraph "):
            rest = line[9:].strip()
            m_sg = re.match(r'^([A-Za-z0-9_.-]+)\s*\[(.+?)\]$', rest)
            if m_sg:
                sg_id = m_sg.group(1)
                sg_label = _strip_quotes(m_sg.group(2))
            else:
                sg_label = _strip_quotes(rest)
                sg_id = slugify(sg_label)
            subgraphs.append(SubgraphDef(subgraph_id=sg_id, label=sg_label))
            sg_stack.append(sg_id)
            continue
        if line.lower() == "end":
            if sg_stack:
                sg_stack.pop()
            continue

        # Handle `-- label -->` syntax
        norm = re.sub(r"\s+--\s+([^->]+?)\s+-->\s+", r" -->|\1| ", line)
        edge_match = _EDGE_SPLIT_RE.match(norm)
        if edge_match:
            src_raw, arrow, label, dst_raw = edge_match.groups()
            src_id, src_label, src_shape = _parse_node_token(src_raw)
            dst_id, dst_label, dst_shape = _parse_node_token(dst_raw)
            upsert_node(src_id, src_label, src_shape)
            upsert_node(dst_id, dst_label, dst_shape)
            style: Literal["solid", "dotted", "thick"] = "solid"
            if "." in arrow:
                style = "dotted"
            elif "=" in arrow:
                style = "thick"
            edges.append(
                DiagramEdge(
                    source=src_id,
                    target=dst_id,
                    label=_strip_quotes(label or ""),
                    style=style,
                )
            )
            continue

        node_id, label, shape = _parse_node_token(line)
        if node_id:
            upsert_node(node_id, label, shape)

    return direction, subgraphs, list(nodes_map.values()), edges


def _wrap_label_lines(label: str, max_chars: int = 24) -> list[str]:
    result: list[str] = []
    for paragraph in label.splitlines():
        words = paragraph.split()
        if not words:
            continue
        current = words[0]
        for word in words[1:]:
            if len(current) + 1 + len(word) <= max_chars:
                current += " " + word
            else:
                result.append(current)
                current = word
        result.append(current)
    return result or [label]


def _render_flowchart_svg(lines: list[str], index: int) -> str:
    direction, subgraphs, nodes, edges = _parse_flowchart(lines)
    if not nodes:
        raise ScriptFailure(f"mermaid diagram #{index} produced no nodes")

    # Compute topological layer assignment (longest path from sources)
    indeg: dict[str, int] = {n.node_id: 0 for n in nodes}
    adj: dict[str, list[str]] = defaultdict(list)
    for e in edges:
        if e.source in indeg and e.target in indeg and e.source != e.target:
            adj[e.source].append(e.target)
            indeg[e.target] += 1

    layer: dict[str, int] = {n.node_id: 0 for n in nodes}
    queue: deque[str] = deque(nid for nid, d in indeg.items() if d == 0)
    visited = 0
    while queue:
        u = queue.popleft()
        visited += 1
        for v in adj[u]:
            if layer[u] + 1 > layer[v]:
                layer[v] = layer[u] + 1
            indeg[v] -= 1
            if indeg[v] == 0:
                queue.append(v)

    # Size each node based on wrapped text
    node_lines: dict[str, list[str]] = {}
    node_size: dict[str, tuple[float, float]] = {}
    for n in nodes:
        wrapped = _wrap_label_lines(n.label, max_chars=22)
        node_lines[n.node_id] = wrapped
        max_len = max(len(t) for t in wrapped)
        w = max(124.0, min(230.0, max_len * 7.2 + 28.0))
        h = max(44.0, len(wrapped) * 16.0 + 20.0)
        if n.shape == "db":
            h += 10.0
        elif n.shape == "diamond":
            w += 24.0
            h += 18.0
        node_size[n.node_id] = (w, h)

    # Group nodes into layers; keep subgraph peers close together
    sg_order = {sg.subgraph_id: i for i, sg in enumerate(subgraphs)}
    layers_map: dict[int, list[DiagramNode]] = defaultdict(list)
    for n in nodes:
        layers_map[layer[n.node_id]].append(n)
    for lv in layers_map:
        layers_map[lv].sort(key=lambda n: (sg_order.get(n.subgraph or "", 999), n.node_id))

    max_layer = max(layers_map)
    if direction == "RL":
        ordered_layers = [max_layer - lv for lv in range(max_layer + 1)]
    else:
        ordered_layers = list(range(max_layer + 1))

    is_horizontal = direction in {"LR", "RL"}
    gap_main = 84.0
    gap_cross = 34.0
    pad = 44.0

    positions: dict[str, tuple[float, float, float, float]] = {}
    if is_horizontal:
        x_cursor = pad
        max_col_h = 0.0
        col_heights: dict[int, float] = {}
        col_widths: dict[int, float] = {}
        for lv in ordered_layers:
            col = layers_map[lv]
            col_w = max(node_size[n.node_id][0] for n in col)
            col_h = sum(node_size[n.node_id][1] for n in col) + gap_cross * (len(col) - 1)
            col_widths[lv] = col_w
            col_heights[lv] = col_h
            max_col_h = max(max_col_h, col_h)
        for lv in ordered_layers:
            col = layers_map[lv]
            col_w = col_widths[lv]
            y_cursor = pad + (max_col_h - col_heights[lv]) / 2.0
            for n in col:
                w, h = node_size[n.node_id]
                positions[n.node_id] = (x_cursor + (col_w - w) / 2.0, y_cursor, w, h)
                y_cursor += h + gap_cross
            x_cursor += col_w + gap_main
        canvas_w = x_cursor - gap_main + pad
        canvas_h = max_col_h + 2 * pad
    else:
        y_cursor = pad
        max_row_w = 0.0
        row_widths: dict[int, float] = {}
        row_heights: dict[int, float] = {}
        for lv in ordered_layers:
            row = layers_map[lv]
            row_w = sum(node_size[n.node_id][0] for n in row) + gap_cross * (len(row) - 1)
            row_h = max(node_size[n.node_id][1] for n in row)
            row_widths[lv] = row_w
            row_heights[lv] = row_h
            max_row_w = max(max_row_w, row_w)
        for lv in ordered_layers:
            row = layers_map[lv]
            row_h = row_heights[lv]
            x_cursor = pad + (max_row_w - row_widths[lv]) / 2.0
            for n in row:
                w, h = node_size[n.node_id]
                positions[n.node_id] = (x_cursor, y_cursor + (row_h - h) / 2.0, w, h)
                x_cursor += w + gap_cross
            y_cursor += row_h + gap_main
        canvas_w = max_row_w + 2 * pad
        canvas_h = y_cursor - gap_main + pad

    parts: list[str] = []
    marker_id = f"arrow-{index}"
    parts.append(
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {canvas_w:.1f} {canvas_h:.1f}" '
        f'width="{canvas_w:.1f}" height="{canvas_h:.1f}" role="img" aria-label="Architecture diagram {index}" '
        f'font-family="-apple-system, BlinkMacSystemFont, Segoe UI, Roboto, sans-serif">'
    )
    parts.append(f"<title>Architecture diagram {index}</title>")
    parts.append(
        f"<defs>"
        f'<marker id="{marker_id}" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">'
        f'<path d="M 0 1 L 10 5 L 0 9 z" fill="#475569"/></marker>'
        f"</defs>"
    )
    parts.append(f'<rect x="0" y="0" width="{canvas_w:.1f}" height="{canvas_h:.1f}" rx="8" fill="#ffffff"/>')

    # Subgraph boxes
    sg_palette = [
        ("#f8fafc", "#94a3b8", "#334155"),
        ("#eff6ff", "#60a5fa", "#1e3a8a"),
        ("#f0fdf4", "#4ade80", "#14532d"),
        ("#fffbeb", "#fbbf24", "#78350f"),
    ]
    for sg_idx, sg in enumerate(subgraphs):
        members = [n for n in nodes if n.subgraph == sg.subgraph_id]
        if not members:
            continue
        xs1 = [positions[n.node_id][0] for n in members]
        ys1 = [positions[n.node_id][1] for n in members]
        xs2 = [positions[n.node_id][0] + positions[n.node_id][2] for n in members]
        ys2 = [positions[n.node_id][1] + positions[n.node_id][3] for n in members]
        sx, sy = min(xs1) - 18.0, min(ys1) - 32.0
        sw, sh = (max(xs2) + 18.0) - sx, (max(ys2) + 18.0) - sy
        fill, stroke, title_fg = sg_palette[sg_idx % len(sg_palette)]
        parts.append(
            f'<rect x="{sx:.1f}" y="{sy:.1f}" width="{sw:.1f}" height="{sh:.1f}" '
            f'rx="10" fill="{fill}" stroke="{stroke}" stroke-width="1.4" stroke-dasharray="5 3"/>'
        )
        parts.append(
            f'<text x="{sx + 10:.1f}" y="{sy + 18:.1f}" font-size="11.5" font-weight="700" '
            f'fill="{title_fg}">{html_mod.escape(sg.label)}</text>'
        )

    # Edges
    for e in edges:
        if e.source not in positions or e.target not in positions:
            continue
        x1, y1, w1, h1 = positions[e.source]
        x2, y2, w2, h2 = positions[e.target]
        c1x, c1y = x1 + w1 / 2.0, y1 + h1 / 2.0
        c2x, c2y = x2 + w2 / 2.0, y2 + h2 / 2.0
        if is_horizontal:
            if c2x >= c1x:
                sx, sy = x1 + w1, c1y
                tx, ty = x2, c2y
            else:
                sx, sy = x1, c1y
                tx, ty = x2 + w2, c2y
            mid_x = (sx + tx) / 2.0
            path_d = f"M {sx:.1f} {sy:.1f} C {mid_x:.1f} {sy:.1f}, {mid_x:.1f} {ty:.1f}, {tx:.1f} {ty:.1f}"
        else:
            if c2y >= c1y:
                sx, sy = c1x, y1 + h1
                tx, ty = c2x, y2
            else:
                sx, sy = c1x, y1
                tx, ty = c2x, y2 + h2
            mid_y = (sy + ty) / 2.0
            path_d = f"M {sx:.1f} {sy:.1f} C {sx:.1f} {mid_y:.1f}, {tx:.1f} {mid_y:.1f}, {tx:.1f} {ty:.1f}"

        stroke_width = "2.2" if e.style == "thick" else "1.4"
        dash = ' stroke-dasharray="5 4"' if e.style == "dotted" else ""
        parts.append(
            f'<path d="{path_d}" fill="none" stroke="#475569" stroke-width="{stroke_width}"{dash} '
            f'marker-end="url(#{marker_id})"/>'
        )
        if e.label:
            lx, ly = (sx + tx) / 2.0, (sy + ty) / 2.0 - 4.0
            lw = len(e.label) * 6.0 + 10.0
            parts.append(
                f'<rect x="{lx - lw / 2:.1f}" y="{ly - 10:.1f}" width="{lw:.1f}" height="15" '
                f'rx="3" fill="#ffffff" fill-opacity="0.92"/>'
            )
            parts.append(
                f'<text x="{lx:.1f}" y="{ly + 1:.1f}" text-anchor="middle" font-size="9.5" '
                f'fill="#334155">{html_mod.escape(e.label)}</text>'
            )

    # Nodes
    for n in nodes:
        x, y, w, h = positions[n.node_id]
        cx, cy = x + w / 2.0, y + h / 2.0
        if n.shape == "db":
            parts.append(
                f'<path d="M {x:.1f} {y + 8:.1f} L {x:.1f} {y + h - 8:.1f} '
                f'Q {cx:.1f} {y + h + 4:.1f} {x + w:.1f} {y + h - 8:.1f} '
                f'L {x + w:.1f} {y + 8:.1f} Z" fill="#f8fafc" stroke="#1e293b" stroke-width="1.4"/>'
            )
            parts.append(
                f'<ellipse cx="{cx:.1f}" cy="{y + 8:.1f}" rx="{w / 2:.1f}" ry="8" '
                f'fill="#e2e8f0" stroke="#1e293b" stroke-width="1.4"/>'
            )
        elif n.shape == "diamond":
            pts = f"{cx:.1f},{y:.1f} {x + w:.1f},{cy:.1f} {cx:.1f},{y + h:.1f} {x:.1f},{cy:.1f}"
            parts.append(f'<polygon points="{pts}" fill="#fef3c7" stroke="#92400e" stroke-width="1.4"/>')
        elif n.shape == "circle":
            r = min(w, h) / 2.0
            parts.append(f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{r:.1f}" fill="#e0e7ff" stroke="#3730a3" stroke-width="1.4"/>')
        elif n.shape == "rounded":
            parts.append(
                f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" rx="{h / 2:.1f}" '
                f'fill="#eef2ff" stroke="#3730a3" stroke-width="1.4"/>'
            )
        else:
            parts.append(
                f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" rx="6" '
                f'fill="#ffffff" stroke="#1e293b" stroke-width="1.4"/>'
            )

        lines_txt = node_lines[n.node_id]
        line_h = 15.0
        start_y = cy - (len(lines_txt) - 1) * line_h / 2.0 + 4.0
        if n.shape == "db":
            start_y += 4.0
        for i, txt in enumerate(lines_txt):
            parts.append(
                f'<text x="{cx:.1f}" y="{start_y + i * line_h:.1f}" text-anchor="middle" '
                f'font-size="11.5" font-weight="600" fill="#0f172a">{html_mod.escape(txt)}</text>'
            )

    parts.append("</svg>")
    return "\n".join(parts)


def _render_sequence_svg(lines: list[str], index: int) -> str:
    participants: list[tuple[str, str]] = []
    seen: set[str] = set()
    messages: list[tuple[str, str, str, bool]] = []

    def ensure_participant(pid: str, label: str | None = None) -> None:
        if pid not in seen:
            seen.add(pid)
            participants.append((pid, label or pid))

    for raw in lines[1:]:
        line = raw.strip()
        if not line or line.startswith("%%"):
            continue
        m_part = re.match(r"^(?:participant|actor)\s+([A-Za-z0-9_.-]+)(?:\s+as\s+(.+))?$", line, re.IGNORECASE)
        if m_part:
            ensure_participant(m_part.group(1), _strip_quotes(m_part.group(2) or m_part.group(1)))
            continue
        m_msg = re.match(r"^([A-Za-z0-9_.-]+)\s*(-->>|->>|-->|->)\s*([A-Za-z0-9_.-]+)\s*:\s*(.*)$", line)
        if m_msg:
            src, arrow, dst, text = m_msg.groups()
            ensure_participant(src)
            ensure_participant(dst)
            messages.append((src, dst, text.strip(), arrow.startswith("--")))

    if not participants:
        raise ScriptFailure(f"mermaid sequenceDiagram #{index} has no participants")

    col_w = 160.0
    pad_x = 48.0
    top_y = 26.0
    box_h = 38.0
    row_h = 46.0
    canvas_w = pad_x * 2 + max(1, len(participants) - 1) * col_w + 130.0
    canvas_h = top_y + box_h + 36.0 + max(1, len(messages)) * row_h + 38.0
    p_x = {pid: pad_x + 65.0 + i * col_w for i, (pid, _) in enumerate(participants)}

    marker_id = f"seq-arrow-{index}"
    parts: list[str] = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {canvas_w:.1f} {canvas_h:.1f}" '
        f'width="{canvas_w:.1f}" height="{canvas_h:.1f}" role="img" aria-label="Sequence diagram {index}" '
        f'font-family="-apple-system, BlinkMacSystemFont, Segoe UI, Roboto, sans-serif">',
        f"<title>Sequence diagram {index}</title>",
        f"<defs><marker id=\"{marker_id}\" viewBox=\"0 0 10 10\" refX=\"9\" refY=\"5\" markerWidth=\"7\" markerHeight=\"7\" orient=\"auto\">"
        f"<path d=\"M 0 1 L 10 5 L 0 9 z\" fill=\"#334155\"/></marker></defs>",
        f'<rect x="0" y="0" width="{canvas_w:.1f}" height="{canvas_h:.1f}" rx="8" fill="#ffffff"/>',
    ]

    for pid, label in participants:
        cx = p_x[pid]
        bw = max(108.0, min(148.0, len(label) * 7.2 + 24.0))
        parts.append(
            f'<line x1="{cx:.1f}" y1="{top_y + box_h:.1f}" x2="{cx:.1f}" y2="{canvas_h - 24:.1f}" '
            f'stroke="#cbd5e1" stroke-width="1.4" stroke-dasharray="4 4"/>'
        )
        parts.append(
            f'<rect x="{cx - bw / 2:.1f}" y="{top_y:.1f}" width="{bw:.1f}" height="{box_h:.1f}" '
            f'rx="6" fill="#eff6ff" stroke="#1e3a8a" stroke-width="1.4"/>'
        )
        parts.append(
            f'<text x="{cx:.1f}" y="{top_y + box_h / 2 + 4:.1f}" text-anchor="middle" '
            f'font-size="11.5" font-weight="650" fill="#1e3a8a">{html_mod.escape(label)}</text>'
        )

    for idx, (src, dst, text, dashed) in enumerate(messages):
        y = top_y + box_h + 36.0 + idx * row_h
        x1, x2 = p_x[src], p_x[dst]
        dash = ' stroke-dasharray="5 4"' if dashed else ""
        if src == dst:
            parts.append(
                f'<path d="M {x1:.1f} {y:.1f} L {x1 + 36:.1f} {y:.1f} L {x1 + 36:.1f} {y + 18:.1f} L {x1 + 2:.1f} {y + 18:.1f}" '
                f'fill="none" stroke="#334155" stroke-width="1.4"{dash} marker-end="url(#{marker_id})"/>'
            )
            lx, ly = x1 + 42.0, y + 12.0
            anchor = "start"
        else:
            parts.append(
                f'<line x1="{x1:.1f}" y1="{y:.1f}" x2="{x2:.1f}" y2="{y:.1f}" '
                f'stroke="#334155" stroke-width="1.4"{dash} marker-end="url(#{marker_id})"/>'
            )
            lx, ly = (x1 + x2) / 2.0, y - 6.0
            anchor = "middle"
        if text:
            parts.append(
                f'<text x="{lx:.1f}" y="{ly:.1f}" text-anchor="{anchor}" '
                f'font-size="10.2" fill="#0f172a">{html_mod.escape(text)}</text>'
            )

    parts.append("</svg>")
    return "\n".join(parts)


def render_mermaid_to_svg_builtin(source: str, index: int) -> str:
    """Deterministic offline Mermaid-to-SVG renderer for flowchart/graph and sequenceDiagram."""
    lines = [ln for ln in source.splitlines() if ln.strip()]
    if not lines:
        raise ScriptFailure(f"mermaid diagram #{index} is empty")
    first = lines[0].strip().lower()
    if first.startswith(("flowchart", "graph")):
        return _render_flowchart_svg(lines, index)
    if first.startswith("sequencediagram"):
        return _render_sequence_svg(lines, index)
    raise ScriptFailure(
        f"mermaid diagram #{index} uses unsupported diagram type '{lines[0].strip()}'; "
        f"install `mmdc` or pass --mermaid-js for full Mermaid rendering"
    )


# --------------------------------------------------------------------------- pure core: markdown -> html


def extract_headings_and_inject_ids(html_body: str) -> tuple[str, list[Heading]]:
    """Assign unique slug IDs to headings and return the Heading list in document order."""
    seen: dict[str, int] = {}
    headings: list[Heading] = []

    def _replace(match: re.Match[str]) -> str:
        level = int(match.group(1))
        attrs = match.group(2)
        inner = match.group(3)
        text = _strip_html_tags(inner)

        existing_id = re.search(r'\bid="([^"]+)"', attrs)
        if existing_id:
            slug = existing_id.group(1)
        else:
            base = slugify(text)
            count = seen.get(base, 0)
            seen[base] = count + 1
            slug = base if count == 0 else f"{base}-{count}"
            attrs = f'{attrs} id="{slug}"'

        headings.append(Heading(level=level, text=text, slug=slug))
        return f"<h{level}{attrs}>{inner}</h{level}>"

    updated = HEADING_RE.sub(_replace, html_body)
    return updated, headings


def build_toc_html(headings: list[Heading], max_level: int = 3) -> str:
    """Generate a clickable HTML Table of Contents from h2..max_level headings."""
    entries = [h for h in headings if 2 <= h.level <= max_level]
    if not entries:
        return ""
    items = [
        f'<li class="toc-item toc-level-{h.level}"><a href="#{html_mod.escape(h.slug)}">{html_mod.escape(h.text)}</a></li>'
        for h in entries
    ]
    return (
        '<nav class="toc-card" aria-label="Table of Contents">\n'
        '  <div class="toc-title">Table of Contents</div>\n'
        '  <ul class="toc-list">\n    '
        + "\n    ".join(items)
        + "\n  </ul>\n</nav>"
    )


def enhance_badges_and_markers(html_body: str) -> str:
    """Style 3-way verdict badges and +/- trade-off markers cleanly."""
    # Bold verdict tokens -> styled pill badges
    html_body = re.sub(
        r"<strong>(Embedded|Distributed|Hybrid)</strong>",
        lambda m: f'<span class="badge badge-{m.group(1).lower()}">{m.group(1)}</span>',
        html_body,
    )
    # Standalone verdict table cells
    html_body = re.sub(
        r"<td>\s*(Embedded|Distributed|Hybrid)\s*</td>",
        lambda m: f'<td><span class="badge badge-{m.group(1).lower()}">{m.group(1)}</span></td>',
        html_body,
    )
    # Explicit + and - markers in 8-attribute trade-off tables
    html_body = html_body.replace("<strong>+</strong>", '<span class="pm-pos">+</span>')
    html_body = html_body.replace("<strong>-</strong>", '<span class="pm-neg">&minus;</span>')
    html_body = html_body.replace("<strong>&minus;</strong>", '<span class="pm-neg">&minus;</span>')
    return html_body


def convert_markdown_to_html(
    md_text: str,
    template_html: str,
    render_mermaid: Callable[[str, int], str],
    generated_at: str,
) -> tuple[str, list[Heading], int]:
    """Convert Markdown + Mermaid blocks into a self-contained HTML document."""
    mermaid_svgs: dict[str, str] = {}
    diagram_idx = 0

    def _replace_mermaid(match: re.Match[str]) -> str:
        nonlocal diagram_idx
        diagram_idx += 1
        token = f"EVDMERMAIDDIAGRAM{diagram_idx}TOKEN"
        svg = render_mermaid(match.group(1), diagram_idx)
        mermaid_svgs[token] = (
            f'<figure class="diagram-figure">\n{svg}\n'
            f'<figcaption class="diagram-caption">Figure {diagram_idx}: Architecture / Interaction Diagram</figcaption>\n'
            f"</figure>"
        )
        return f"\n\n{token}\n\n"

    preprocessed = MERMAID_FENCE_RE.sub(_replace_mermaid, md_text)
    raw_html = str(
        markdown2.markdown(
            preprocessed,
            extras=["tables", "fenced-code-blocks", "strike", "cuddled-lists", "break-on-newline"],
        )
    )

    body_with_ids, headings = extract_headings_and_inject_ids(raw_html)
    body_enhanced = enhance_badges_and_markers(body_with_ids)

    for token, figure_html in mermaid_svgs.items():
        body_enhanced = body_enhanced.replace(f"<p>{token}</p>", figure_html)
        body_enhanced = body_enhanced.replace(token, figure_html)

    title = next((h.text for h in headings if h.level == 1), "Architecture Evaluation Report")
    toc_html = build_toc_html(headings, max_level=3)

    final_html = (
        template_html
        .replace("{{TITLE}}", html_mod.escape(title))
        .replace("{{HEADER_TITLE}}", html_mod.escape(title.replace('"', "'")))
        .replace("{{FOOTER_NOTE}}", "Embedded vs. Distributed AI Agents Evaluator")
        .replace("{{GENERATED_AT}}", html_mod.escape(generated_at))
        .replace("{{DIAGRAM_COUNT}}", str(diagram_idx))
        .replace("{{TOC_HTML}}", toc_html)
        .replace("{{BODY_HTML}}", body_enhanced)
    )
    return final_html, headings, diagram_idx


# --------------------------------------------------------------------------- io edge


def read_text_file(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def write_text_file(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


def find_mmdc() -> Path | None:
    found = shutil.which("mmdc")
    return Path(found) if found else None


def find_chrome() -> Path | None:
    for name in ("google-chrome", "chromium", "chromium-browser"):
        found = shutil.which(name)
        if found:
            return Path(found)
    mac_chrome = Path("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome")
    if mac_chrome.exists():
        return mac_chrome
    pw_cache = Path.home() / "Library" / "Caches" / "ms-playwright"
    if pw_cache.exists():
        candidates = sorted(pw_cache.glob("chromium-*/chrome-mac*/Google Chrome for Testing.app/Contents/MacOS/Google Chrome for Testing"))
        if candidates:
            return candidates[-1]
        shell_candidates = sorted(pw_cache.glob("chromium_headless_shell-*/chrome-headless-shell-*/chrome-headless-shell"))
        if shell_candidates:
            return shell_candidates[-1]
    return None


def find_mermaid_js(explicit: Path | None) -> Path | None:
    candidates: list[Path] = []
    if explicit is not None:
        candidates.append(explicit)
    env_path = os.environ.get("MERMAID_JS_PATH")
    if env_path:
        candidates.append(Path(env_path))
    candidates.append(DEFAULT_MERMAID_ASSETS)
    for c in candidates:
        if c.is_file():
            return c
    return None


def render_mermaid_with_mmdc(source: str, mmdc_path: Path, index: int) -> str:
    with tempfile.TemporaryDirectory(prefix="evd-mermaid-") as tmp:
        in_path = Path(tmp) / f"d{index}.mmd"
        out_path = Path(tmp) / f"d{index}.svg"
        in_path.write_text(source, encoding="utf-8")
        proc = subprocess.run(
            [str(mmdc_path), "-i", str(in_path), "-o", str(out_path), "-b", "white"],
            capture_output=True,
            text=True,
            timeout=60,
        )
        if proc.returncode != 0 or not out_path.exists():
            raise ScriptFailure(f"mmdc failed on diagram #{index} {kv(rc=proc.returncode, stderr=proc.stderr[:300])}")
        return out_path.read_text(encoding="utf-8")


def render_mermaid_with_chrome(source: str, chrome_path: Path, mermaid_js_path: Path, index: int) -> str:
    with tempfile.TemporaryDirectory(prefix="evd-mermaid-chrome-") as tmp:
        tmp_dir = Path(tmp)
        html_path = tmp_dir / "render.html"
        ud_dir = tmp_dir / "user-data"
        ud_dir.mkdir(parents=True, exist_ok=True)
        escaped_src = html_mod.escape(source)
        html_path.write_text(
            f'<!doctype html><html><head><meta charset="utf-8">'
            f'<script src="{mermaid_js_path.resolve().as_uri()}"></script></head>'
            f'<body><div id="diagram" class="mermaid">{escaped_src}</div>'
            f"<script>mermaid.initialize({{startOnLoad:true, securityLevel:'loose'}});</script>"
            f"</body></html>",
            encoding="utf-8",
        )
        proc = subprocess.run(
            [
                str(chrome_path),
                "--headless=new",
                "--disable-gpu",
                "--no-sandbox",
                f"--user-data-dir={ud_dir}",
                "--dump-dom",
                "--virtual-time-budget=8000",
                html_path.resolve().as_uri(),
            ],
            capture_output=True,
            text=True,
            timeout=60,
        )
        if proc.returncode != 0:
            raise ScriptFailure(f"chrome mermaid render failed {kv(index=index, rc=proc.returncode)}")
        match = re.search(r"(<svg\b.*?</svg>)", proc.stdout, re.DOTALL | re.IGNORECASE)
        if not match:
            raise ScriptFailure(f"chrome did not produce <svg> for mermaid diagram #{index}")
        return match.group(1)


def render_pdf_with_chrome(html_path: Path, pdf_path: Path, chrome_path: Path) -> None:
    pdf_path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="evd-chrome-pdf-") as ud_dir:
        proc = subprocess.run(
            [
                str(chrome_path),
                "--headless=new",
                "--disable-gpu",
                "--no-sandbox",
                f"--user-data-dir={ud_dir}",
                "--no-pdf-header-footer",
                f"--print-to-pdf={pdf_path.resolve()}",
                html_path.resolve().as_uri(),
            ],
            capture_output=True,
            text=True,
            timeout=90,
        )
        if proc.returncode != 0 or not pdf_path.exists() or pdf_path.stat().st_size == 0:
            raise ScriptFailure(
                f"chrome PDF export failed {kv(rc=proc.returncode, pdf=pdf_path, stderr=proc.stderr[:300])}"
            )
    log.info("chrome rendered raw pdf %s", kv(pdf=pdf_path, size_bytes=pdf_path.stat().st_size))


def _flatten_outline_titles(outline: list[object]) -> list[str]:
    titles: list[str] = []
    for item in outline:
        if isinstance(item, list):
            titles.extend(_flatten_outline_titles(item))
        elif hasattr(item, "title") and item.title:
            titles.append(str(item.title))
        elif isinstance(item, dict) and "/Title" in item:
            titles.append(str(item["/Title"]))
    return titles


def inject_pdf_bookmarks_and_verify(pdf_path: Path, headings: list[Heading]) -> PdfVerification:
    """Inject hierarchical PDF outline/bookmarks from Chrome's named destinations and verify PDF."""
    reader = PdfReader(str(pdf_path))
    dest_pages: dict[str, int] = {}
    for name, dest in reader.named_destinations.items():
        clean_name = str(name).lstrip("/")
        try:
            dest_pages[clean_name] = reader.get_destination_page_number(dest)
        except Exception:
            continue

    writer = PdfWriter()
    writer.clone_document_from_reader(reader)

    # Insert nested outline items for h2..h4 headings that have resolved destinations
    toc_headings = [h for h in headings if 2 <= h.level <= 4]
    parent_by_level: dict[int, IndirectObject] = {}
    added_count = 0
    for h in toc_headings:
        page_num = dest_pages.get(h.slug)
        if page_num is None or page_num < 0 or page_num >= len(writer.pages):
            continue
        parent = None
        for ancestor_lvl in range(h.level - 1, 1, -1):
            if ancestor_lvl in parent_by_level:
                parent = parent_by_level[ancestor_lvl]
                break
        node = writer.add_outline_item(title=h.text, page_number=page_num, parent=parent)
        parent_by_level[h.level] = node
        # Clear deeper cached parents
        for deeper in list(parent_by_level.keys()):
            if deeper > h.level:
                del parent_by_level[deeper]
        added_count += 1

    with tempfile.NamedTemporaryFile(dir=pdf_path.parent, suffix=".pdf", delete=False) as tmp:
        tmp_path = Path(tmp.name)
    try:
        with tmp_path.open("wb") as fh:
            writer.write(fh)
        tmp_path.replace(pdf_path)
    finally:
        if tmp_path.exists():
            tmp_path.unlink()

    # Re-read and verify final PDF
    verified = PdfReader(str(pdf_path))
    internal_link_count = 0
    toc_link_targets: list[str] = []
    for page in verified.pages:
        for annot_ref in page.get("/Annots") or []:
            annot = annot_ref.get_object()
            if annot.get("/Subtype") == "/Link":
                dest = annot.get("/Dest")
                if dest is not None:
                    internal_link_count += 1
                    toc_link_targets.append(str(dest).lstrip("/"))

    outline_titles = _flatten_outline_titles(list(verified.outline))
    log.info(
        "pdf verified %s",
        kv(
            pages=len(verified.pages),
            internal_links=internal_link_count,
            outline_items=len(outline_titles),
            bookmarks_added=added_count,
        ),
    )
    return PdfVerification(
        page_count=len(verified.pages),
        internal_link_count=internal_link_count,
        toc_link_targets=toc_link_targets,
        outline_count=len(outline_titles),
        outline_titles=outline_titles,
    )


# --------------------------------------------------------------------------- cli


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(__doc__ or "").splitlines()[0],
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    parser.add_argument("report_md", type=Path, metavar="REPORT_MD", help="path to input report.md")
    parser.add_argument("--html-out", type=Path, default=None, metavar="PATH", help="output HTML path (default: <report_md>.html)")
    parser.add_argument("--pdf-out", type=Path, default=None, metavar="PATH", help="output PDF path (default: <report_md>.pdf)")
    parser.add_argument("--template", type=Path, default=DEFAULT_TEMPLATE_PATH, metavar="PATH", help="HTML report template path")
    parser.add_argument("--mermaid-js", type=Path, default=None, metavar="PATH", help="optional local mermaid.min.js for Chrome SVG rendering")
    parser.add_argument("--validate-only", action="store_true", help="validate report.md without writing HTML or PDF")
    parser.add_argument("--html-only", action="store_true", help="render report.html only (skip PDF generation)")
    parser.add_argument("--strict-mermaid", action="store_true", help="require mmdc or local mermaid.js; fail instead of using built-in SVG renderer")
    parser.add_argument("--json", action="store_true", help="print RenderResult JSON to stdout")
    parser.add_argument("-v", "--verbose", action="store_true", help="log DEBUG lines too")
    return parser.parse_args(argv)


def main() -> int:
    args = parse_args()
    setup_logging(args.verbose)
    started = time.monotonic()

    report_md: Path = args.report_md
    html_out: Path = args.html_out or report_md.with_suffix(".html")
    pdf_out: Path = args.pdf_out or report_md.with_suffix(".pdf")

    log.info(
        "starting %s",
        kv(
            report_md=report_md,
            validate_only=args.validate_only,
            html_only=args.html_only,
            strict_mermaid=args.strict_mermaid,
        ),
    )

    try:
        if not report_md.is_file():
            raise ScriptFailure(f"input report not found {kv(path=report_md)}")

        md_text = read_text_file(report_md)
        validation = validate_markdown(md_text)
        log.info(
            "validated markdown %s",
            kv(
                valid=validation.valid,
                headings=validation.heading_count,
                mermaid_blocks=validation.mermaid_count,
                attributes=len(validation.attributes_found),
                verdicts=len(validation.verdicts_found),
                issues=len(validation.issues),
            ),
        )
        for issue in validation.issues:
            log_fn = log.error if issue.severity == "error" else log.warning
            log_fn("validation issue %s", kv(code=issue.code, detail=issue.message))

        if not validation.valid:
            raise ScriptFailure(
                f"report validation failed {kv(errors=sum(1 for i in validation.issues if i.severity == 'error'))}"
            )

        if args.validate_only:
            result = RenderResult(input_md=report_md, validation=validation)
        else:
            if not args.template.is_file():
                raise ScriptFailure(f"HTML template not found {kv(path=args.template)}")
            template_html = read_text_file(args.template)

            mmdc_path = find_mmdc()
            chrome_path = find_chrome()
            mermaid_js = find_mermaid_js(args.mermaid_js)

            if mmdc_path is not None:
                renderer_name = f"mmdc ({mmdc_path.name})"
                render_fn: Callable[[str, int], str] = lambda src, idx: render_mermaid_with_mmdc(src, mmdc_path, idx)
            elif chrome_path is not None and mermaid_js is not None:
                renderer_name = f"chrome+mermaid.js ({mermaid_js.name})"
                render_fn = lambda src, idx: render_mermaid_with_chrome(src, chrome_path, mermaid_js, idx)
            elif args.strict_mermaid:
                raise ScriptFailure(
                    "strict Mermaid rendering requested, but neither `mmdc` nor local `mermaid.min.js` + Chrome was found"
                )
            else:
                renderer_name = "builtin-svg"
                render_fn = render_mermaid_to_svg_builtin

            log.info("using mermaid renderer %s", kv(renderer=renderer_name))
            html_doc, headings, diagram_count = convert_markdown_to_html(
                md_text=md_text,
                template_html=template_html,
                render_mermaid=render_fn,
                generated_at=date.today().isoformat(),
            )
            write_text_file(html_out, html_doc)
            log.info("wrote html %s", kv(path=html_out, size_bytes=len(html_doc.encode("utf-8")), diagrams=diagram_count))

            pdf_verif: PdfVerification | None = None
            actual_pdf: Path | None = None
            if not args.html_only:
                if chrome_path is None:
                    raise ScriptFailure("no Chrome/Chromium binary found for PDF rendering; install Chrome or pass --html-only")
                render_pdf_with_chrome(html_out, pdf_out, chrome_path)
                pdf_verif = inject_pdf_bookmarks_and_verify(pdf_out, headings)
                actual_pdf = pdf_out

            result = RenderResult(
                input_md=report_md,
                validation=validation,
                html_path=html_out,
                pdf_path=actual_pdf,
                mermaid_renderer=renderer_name,
                diagram_count=diagram_count,
                pdf_verification=pdf_verif,
            )

    except ScriptFailure as e:
        log.critical("%s", e)
        return 1

    if args.json:
        print(result.model_dump_json(indent=2))
    else:
        print(f"Validation: {'OK' if result.validation.valid else 'FAILED'} ({result.validation.heading_count} headings, {len(result.validation.attributes_found)}/8 attributes, {len(result.validation.verdicts_found)}/3 verdicts)")
        if result.html_path is not None:
            print(f"HTML: {result.html_path} ({result.diagram_count} inline SVG diagrams via {result.mermaid_renderer})")
        if result.pdf_path is not None and result.pdf_verification is not None:
            v = result.pdf_verification
            print(f"PDF:  {result.pdf_path} ({v.page_count} pages, {v.internal_link_count} internal links, {v.outline_count} bookmarks)")

    log.info("done %s", kv(elapsed_s=time.monotonic() - started))
    return 0


if __name__ == "__main__":
    sys.exit(main())
