#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.12"
# dependencies = [
#     "pydantic>=2.7",
#     "pyyaml>=6.0",
# ]
# ///
"""Scan evaluation repositories for AI agents, MCP servers, and integration surfaces.

What it does:
  Reads either `evaluations/<name>/sync_manifest.json` (preferred when present) or
  `evaluations/<name>/repos.yaml`, walks each repository while skipping build artifacts
  and binary files, and applies deterministic static regex and filename rules to locate:
  - Agent frameworks and LLM SDKs (Strands, Spring AI, LangGraph/LangChain, CrewAI,
    AutoGen, OpenAI Agents SDK, Anthropic SDK, Bedrock/AgentCore, Semantic Kernel,
    PydanticAI, Mastra, Vercel AI SDK, Google ADK).
  - MCP servers and clients (`@modelcontextprotocol/sdk`, `mcp`/`fastmcp`,
    `spring-ai-mcp`, `mcp-go`, `mcp.json`/`.mcp.json`, `@mcp.tool`, `McpServer`,
    stdio/SSE/Streamable HTTP transports, `tools/call`/`list_tools`).
  - Tool and business-logic integration surfaces (`@tool` decorators,
    OpenAPI/GraphQL/gRPC/REST controllers, DB/ORM/transaction boundaries, message
    brokers, and AgentCore/Terraform/CDK/CloudFormation/Kubernetes manifests).

  Emits a Pydantic-validated `inventory.json` with exact file paths, 1-based line
  numbers, categories, signals, and trimmed code snippets.

Output:
  stdout  Human-readable summary table, or full `Inventory` JSON with --json. This is
          plain output, not logging, so it can be piped (e.g. `| jq`).
  stderr  Log lines: "YYYY-MM-DD HH:MM LEVEL message key=value ...".
          Levels: DEBUG (only with -v), INFO, WARN, ERROR, FAIL.

Exit codes:
  0  success
  1  failure (a FAIL line on stderr says why)
  2  invalid command line (printed by argparse)

Side effects:
  Writes `<output>` (default: `<manifest-dir>/inventory.json`). Does not modify any
  target repository.

Examples:
  ./scan_repos.py evaluations/acme/repos.yaml
  ./scan_repos.py evaluations/acme/sync_manifest.json --output /tmp/inv.json
  ./scan_repos.py evaluations/acme/repos.yaml --json | jq '.summary_by_category'

--help output:
[BEGIN HELP]
  $ scan_repos.py --help
  usage: scan_repos.py [-h] [--repos-dir DIR] [--output PATH]
                       [--max-file-bytes BYTES] [--json] [-v]
                       MANIFEST

  Scan evaluation repositories for AI agents, MCP servers, and integration
  surfaces.

  positional arguments:
    MANIFEST              path to repos.yaml or sync_manifest.json

  options:
    -h, --help            show this help message and exit
    --repos-dir DIR       directory containing cloned repos when reading
                          repos.yaml; defaults to <manifest-dir>/repos (default:
                          None)
    --output PATH         path to write inventory.json; defaults to <manifest-
                          dir>/inventory.json (default: None)
    --max-file-bytes BYTES
                          skip files larger than this size in bytes (default:
                          1048576)
    --json                print full Inventory JSON to stdout instead of a
                          summary table (default: False)
    -v, --verbose         log DEBUG lines too (default: False)
[END HELP]
"""

from __future__ import annotations

import argparse
import json
import logging
import os
import re
import sys
import time
from collections import Counter
from collections.abc import Callable
from pathlib import Path
from typing import Any, Literal

import yaml
from pydantic import AliasChoices, BaseModel, ConfigDict, Field, ValidationError

log = logging.getLogger("scan_repos")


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

SKIP_DIRS: frozenset[str] = frozenset(
    {
        ".git",
        "node_modules",
        ".venv",
        "venv",
        "__pycache__",
        ".pytest_cache",
        ".mypy_cache",
        ".ruff_cache",
        "target",
        "dist",
        "build",
        ".next",
        ".nuxt",
        "coverage",
        "vendor",
        ".terraform",
        ".gradle",
    }
)

BINARY_EXTENSIONS: frozenset[str] = frozenset(
    {
        ".png",
        ".jpg",
        ".jpeg",
        ".gif",
        ".webp",
        ".ico",
        ".svgz",
        ".pdf",
        ".zip",
        ".tar",
        ".gz",
        ".tgz",
        ".bz2",
        ".xz",
        ".7z",
        ".jar",
        ".war",
        ".ear",
        ".class",
        ".pyc",
        ".pyo",
        ".so",
        ".dylib",
        ".dll",
        ".exe",
        ".bin",
        ".woff",
        ".woff2",
        ".ttf",
        ".otf",
        ".eot",
        ".mp3",
        ".mp4",
        ".wav",
        ".mov",
        ".avi",
        ".db",
        ".sqlite",
        ".sqlite3",
        ".parquet",
        ".arrow",
        ".lockb",
    }
)

_GIT_URL_RE = re.compile(r"^(?:https?|ssh|git|file)://|^git@[^:]+:.+", re.IGNORECASE)
_SNIPPET_LIMIT = 240


# --------------------------------------------------------------------------- models

Category = Literal["agent_framework", "mcp", "integration_surface"]


class PlannedAgent(BaseModel):
    model_config = ConfigDict(frozen=True)

    name: str
    goal: str
    target_repos: list[str] = Field(default_factory=list)
    notes: str | None = None


class RepoTarget(BaseModel):
    model_config = ConfigDict(frozen=True, populate_by_name=True)

    name: str
    source: str
    role: str | None = None
    ref: str | None = Field(default=None, validation_alias=AliasChoices("ref", "branch"))
    resolved_path: str


class SignalRule(BaseModel):
    model_config = ConfigDict(frozen=True)

    rule_id: str
    category: Category
    subcategory: str
    label: str
    pattern: str
    ignore_case: bool = False
    is_filename_rule: bool = False


class Finding(BaseModel):
    model_config = ConfigDict(frozen=True)

    repo: str
    file: str
    line: int
    category: Category
    subcategory: str
    signal: str
    snippet: str


class RepoInventory(BaseModel):
    model_config = ConfigDict(frozen=True)

    name: str
    role: str | None = None
    source: str
    resolved_path: str
    status: Literal["scanned", "missing", "error"]
    files_scanned: int
    files_skipped: int
    findings_count: int
    signals_detected: list[str]
    findings: list[Finding]
    error: str | None = None


class Inventory(BaseModel):
    model_config = ConfigDict(frozen=True)

    system_name: str
    manifest_path: str
    repos_scanned: int
    files_scanned: int
    files_skipped: int
    total_findings: int
    summary_by_category: dict[str, int]
    summary_by_signal: dict[str, int]
    planned_agents: list[PlannedAgent] = Field(default_factory=list)
    repos: list[RepoInventory]


class CompiledRule(BaseModel):
    model_config = ConfigDict(frozen=True, arbitrary_types_allowed=True)

    rule: SignalRule
    regex: re.Pattern[str]


# --------------------------------------------------------------------------- signal rules

SIGNAL_RULES: tuple[SignalRule, ...] = (
    # --- Agent frameworks & LLM SDKs ---
    SignalRule(
        rule_id="strands-agents",
        category="agent_framework",
        subcategory="agent-sdk",
        label="Strands Agents",
        pattern=r"\b(?:strands_agents|strands-agents|from\s+strands\b|import\s+strands\b|@strands-agents/)",
    ),
    SignalRule(
        rule_id="spring-ai",
        category="agent_framework",
        subcategory="agent-sdk",
        label="Spring AI",
        pattern=r"(?:org\.springframework\.ai|spring-ai-(?!mcp)|ChatClient\b|ChatModel\b)",
    ),
    SignalRule(
        rule_id="langgraph-langchain",
        category="agent_framework",
        subcategory="agent-sdk",
        label="LangGraph / LangChain",
        pattern=r"\b(?:langgraph|langchain(?:_core|_community|_openai|_anthropic)?|@langchain/|StateGraph\b)",
    ),
    SignalRule(
        rule_id="crewai",
        category="agent_framework",
        subcategory="agent-sdk",
        label="CrewAI",
        pattern=r"\b(?:crewai|from\s+crewai\b|import\s+crewai\b)",
    ),
    SignalRule(
        rule_id="autogen",
        category="agent_framework",
        subcategory="agent-sdk",
        label="AutoGen",
        pattern=r"\b(?:pyautogen|autogen_agentchat|autogen_core|from\s+autogen\b|import\s+autogen\b)",
    ),
    SignalRule(
        rule_id="openai-agents-sdk",
        category="agent_framework",
        subcategory="agent-sdk",
        label="OpenAI Agents SDK",
        pattern=r"(?:@openai/agents|openai-agents|\bfrom\s+agents\s+import\b)",
    ),
    SignalRule(
        rule_id="anthropic-sdk",
        category="agent_framework",
        subcategory="llm-sdk",
        label="Anthropic SDK",
        pattern=r"(?:@anthropic-ai/sdk|\bfrom\s+anthropic\s+import\b|\bimport\s+anthropic\b|\"anthropic\")",
    ),
    SignalRule(
        rule_id="bedrock-agentcore",
        category="agent_framework",
        subcategory="cloud-agent-platform",
        label="AWS Bedrock / AgentCore",
        pattern=r"(?:bedrock-runtime|bedrock-agent|bedrock_agentcore|\bagentcore\b|BedrockRuntimeClient|@aws-sdk/client-bedrock)",
        ignore_case=True,
    ),
    SignalRule(
        rule_id="semantic-kernel",
        category="agent_framework",
        subcategory="agent-sdk",
        label="Semantic Kernel",
        pattern=r"(?:semantic_kernel|semantic-kernel|Microsoft\.SemanticKernel)",
    ),
    SignalRule(
        rule_id="pydantic-ai",
        category="agent_framework",
        subcategory="agent-sdk",
        label="PydanticAI",
        pattern=r"(?:pydantic_ai|pydantic-ai)",
    ),
    SignalRule(
        rule_id="mastra",
        category="agent_framework",
        subcategory="agent-sdk",
        label="Mastra",
        pattern=r"(?:@mastra/core|@mastra/|\bfrom\s+['\"]mastra['\"])",
    ),
    SignalRule(
        rule_id="vercel-ai-sdk",
        category="agent_framework",
        subcategory="llm-sdk",
        label="Vercel AI SDK",
        pattern=r"(?:@ai-sdk/|\bfrom\s+['\"]ai['\"]|\b(?:streamText|generateText)\s*\()",
    ),
    SignalRule(
        rule_id="google-adk",
        category="agent_framework",
        subcategory="agent-sdk",
        label="Google ADK",
        pattern=r"(?:google\.adk|google-adk|\bLlmAgent\b)",
    ),
    # --- MCP servers & clients ---
    SignalRule(
        rule_id="mcp-config-file",
        category="mcp",
        subcategory="mcp-config",
        label="MCP Config File",
        pattern=r"^\.?mcp\.json$",
        ignore_case=True,
        is_filename_rule=True,
    ),
    SignalRule(
        rule_id="mcp-ts-sdk",
        category="mcp",
        subcategory="mcp-sdk",
        label="@modelcontextprotocol/sdk",
        pattern=r"@modelcontextprotocol/sdk",
    ),
    SignalRule(
        rule_id="mcp-python-sdk",
        category="mcp",
        subcategory="mcp-sdk",
        label="MCP Python SDK / FastMCP",
        pattern=r"(?:\bfastmcp\b|\bFastMCP\b|\bfrom\s+mcp(?:\.|\s+import)|\bimport\s+mcp\b|[\"']mcp(?:>=|==|~=|\"))",
    ),
    SignalRule(
        rule_id="spring-ai-mcp",
        category="mcp",
        subcategory="mcp-sdk",
        label="Spring AI MCP",
        pattern=r"(?:spring-ai-mcp|io\.modelcontextprotocol)",
    ),
    SignalRule(
        rule_id="mcp-go",
        category="mcp",
        subcategory="mcp-sdk",
        label="mcp-go",
        pattern=r"(?:mark3labs/mcp-go|\bmcp-go\b)",
    ),
    SignalRule(
        rule_id="mcp-decorator",
        category="mcp",
        subcategory="mcp-server",
        label="MCP Tool/Resource Decorator",
        pattern=r"@mcp\.(?:tool|resource|prompt)\b",
    ),
    SignalRule(
        rule_id="mcp-server-symbol",
        category="mcp",
        subcategory="mcp-server",
        label="McpServer / mcpServers",
        pattern=r"\b(?:McpServer|MCPServer|mcpServers)\b",
    ),
    SignalRule(
        rule_id="mcp-transport-stdio",
        category="mcp",
        subcategory="mcp-transport",
        label="StdioServerTransport",
        pattern=r"\bStdioServerTransport\b",
    ),
    SignalRule(
        rule_id="mcp-transport-sse",
        category="mcp",
        subcategory="mcp-transport",
        label="SSEServerTransport",
        pattern=r"\bSSEServerTransport\b",
    ),
    SignalRule(
        rule_id="mcp-transport-streamable-http",
        category="mcp",
        subcategory="mcp-transport",
        label="StreamableHTTPServerTransport",
        pattern=r"\bStreamableHTTPServerTransport\b",
    ),
    SignalRule(
        rule_id="mcp-protocol-methods",
        category="mcp",
        subcategory="mcp-protocol",
        label="MCP Protocol Method (tools/call, list_tools)",
        pattern=r"(?:tools/call|tools/list|\blist_tools\b|\bcall_tool\b)",
    ),
    # --- Tool & business-logic integration surfaces ---
    SignalRule(
        rule_id="tool-decorator",
        category="integration_surface",
        subcategory="tool-registration",
        label="Tool Decorator / Definition",
        pattern=r"(?:@tool\b|@Tool\b|\bFunctionTool\b|\bStructuredTool\b|@McpTool\b)",
    ),
    SignalRule(
        rule_id="api-openapi",
        category="integration_surface",
        subcategory="api-boundary",
        label="OpenAPI / Swagger",
        pattern=r"(?:^\s*openapi\s*:|^\s*swagger\s*:|\bswagger-ui\b)",
        ignore_case=True,
    ),
    SignalRule(
        rule_id="api-graphql",
        category="integration_surface",
        subcategory="api-boundary",
        label="GraphQL",
        pattern=r"(?:type\s+(?:Query|Mutation)\s*\{|@Query\b|@Mutation\b|\bgraphql\b)",
    ),
    SignalRule(
        rule_id="api-grpc",
        category="integration_surface",
        subcategory="api-boundary",
        label="gRPC / Protobuf",
        pattern=r"(?:\brpc\s+[A-Z]\w*\s*\(|\bgrpc\.server\b|\b@grpc/grpc-js\b)",
    ),
    SignalRule(
        rule_id="api-rest-controller",
        category="integration_surface",
        subcategory="api-boundary",
        label="REST Controller / Route",
        pattern=r"(?:@RestController\b|@(?:Get|Post|Put|Delete|Patch)Mapping\b|@(?:app|router)\.(?:get|post|put|delete|patch)\()",
    ),
    SignalRule(
        rule_id="db-orm-transaction",
        category="integration_surface",
        subcategory="data-boundary",
        label="DB / ORM / Transaction Boundary",
        pattern=r"(?:@Transactional\b|\bsqlalchemy\b|@prisma/client|\btypeorm\b|\bsequelize\b|\bdrizzle-orm\b|\bmongoose\b|\bBEGIN\s+TRANSACTION\b|session\.commit\()",
        ignore_case=True,
    ),
    SignalRule(
        rule_id="message-broker",
        category="integration_surface",
        subcategory="messaging",
        label="Message Broker / Event Bus",
        pattern=r"(?:@KafkaListener|\bconfluent_kafka\b|\bkafkajs\b|\brabbitmq\b|\bpika\b|\bamqplib\b|\bEventBridge\b|\bSQSClient\b|\bSNSClient\b|\bcelery\b|\bnats\b)",
        ignore_case=True,
    ),
    SignalRule(
        rule_id="iac-agentcore-cloud",
        category="integration_surface",
        subcategory="iac-deployment",
        label="IaC / Bedrock AgentCore / K8s",
        pattern=r"(?:aws_bedrockagent\w*|AWS::Bedrock::|\baws-cdk-lib\b|\bkind:\s*(?:Deployment|StatefulSet|Service)\b)",
    ),
)


def compile_rules(rules: tuple[SignalRule, ...] = SIGNAL_RULES) -> list[CompiledRule]:
    compiled: list[CompiledRule] = []
    for rule in rules:
        flags = re.IGNORECASE if rule.ignore_case else 0
        compiled.append(CompiledRule(rule=rule, regex=re.compile(rule.pattern, flags)))
    return compiled


# --------------------------------------------------------------------------- pure core


def is_git_url(source: str) -> bool:
    return bool(_GIT_URL_RE.match(source.strip()))


def is_binary_bytes(sample: bytes) -> bool:
    return b"\x00" in sample[:8192]


def should_skip_dir(name: str) -> bool:
    return name in SKIP_DIRS


def should_skip_extension(path: Path) -> bool:
    return path.suffix.lower() in BINARY_EXTENSIONS


def truncate_snippet(line: str, limit: int = _SNIPPET_LIMIT) -> str:
    stripped = line.strip()
    if len(stripped) <= limit:
        return stripped
    return stripped[: limit - 3] + "..."


def load_targets_from_data(
    raw_data: dict[str, Any],
    manifest_path: Path,
    repos_dir: Path,
) -> tuple[str, list[RepoTarget], list[PlannedAgent]]:
    """Convert either a `sync_manifest.json` dict or a `repos.yaml` dict into scan targets."""
    system_name = str(raw_data.get("system_name", "")).strip()
    if not system_name:
        raise ScriptFailure(f"manifest missing required field system_name {kv(path=manifest_path)}")

    raw_repos = raw_data.get("repos")
    if not isinstance(raw_repos, list) or not raw_repos:
        raise ScriptFailure(f"manifest missing non-empty repos list {kv(path=manifest_path)}")

    targets: list[RepoTarget] = []
    for item in raw_repos:
        if not isinstance(item, dict):
            raise ScriptFailure(f"invalid repo entry in manifest {kv(path=manifest_path)}")
        name = str(item.get("name", "")).strip()
        source = str(item.get("source", "")).strip()
        role = item.get("role")
        ref = item.get("ref") or item.get("branch")
        resolved = item.get("resolved_path")
        if resolved:
            resolved_path = str(Path(str(resolved)).expanduser().resolve(strict=False))
        elif is_git_url(source):
            resolved_path = str((repos_dir / name).resolve(strict=False))
        else:
            candidate = Path(source).expanduser()
            if not candidate.is_absolute():
                candidate = manifest_path.parent / candidate
            resolved_path = str(candidate.resolve(strict=False))
        targets.append(
            RepoTarget(
                name=name,
                source=source,
                role=str(role) if role is not None else None,
                ref=str(ref) if ref is not None else None,
                resolved_path=resolved_path,
            )
        )

    planned_agents: list[PlannedAgent] = []
    raw_planned = raw_data.get("planned_agents") or []
    if isinstance(raw_planned, list):
        for entry in raw_planned:
            try:
                planned_agents.append(PlannedAgent.model_validate(entry))
            except ValidationError as exc:
                raise ScriptFailure(
                    f"invalid planned_agents entry {kv(path=manifest_path, error=str(exc.errors()[0].get('msg', exc)))}"
                ) from exc

    return system_name, targets, planned_agents


def scan_file_content(
    repo_name: str,
    rel_path: str,
    content: str,
    compiled_rules: list[CompiledRule],
) -> list[Finding]:
    """Scan a single file's text content against compiled content rules."""
    findings: list[Finding] = []
    content_rules = [c for c in compiled_rules if not c.rule.is_filename_rule]
    for line_no, line in enumerate(content.splitlines(), start=1):
        stripped = line.strip()
        if not stripped:
            continue
        snippet = truncate_snippet(stripped)
        for compiled in content_rules:
            if compiled.regex.search(line):
                findings.append(
                    Finding(
                        repo=repo_name,
                        file=rel_path,
                        line=line_no,
                        category=compiled.rule.category,
                        subcategory=compiled.rule.subcategory,
                        signal=compiled.rule.label,
                        snippet=snippet,
                    )
                )
    return findings


def scan_filename(
    repo_name: str,
    rel_path: str,
    filename: str,
    compiled_rules: list[CompiledRule],
) -> list[Finding]:
    """Check a filename against filename-based signal rules (e.g. `mcp.json`)."""
    findings: list[Finding] = []
    for compiled in compiled_rules:
        if compiled.rule.is_filename_rule and compiled.regex.search(filename):
            findings.append(
                Finding(
                    repo=repo_name,
                    file=rel_path,
                    line=1,
                    category=compiled.rule.category,
                    subcategory=compiled.rule.subcategory,
                    signal=compiled.rule.label,
                    snippet=filename,
                )
            )
    return findings


def scan_repository(
    target: RepoTarget,
    compiled_rules: list[CompiledRule],
    max_file_bytes: int,
    path_exists: Callable[[Path], bool],
    is_dir: Callable[[Path], bool],
    walk_files: Callable[[Path], list[Path]],
    read_bytes: Callable[[Path], bytes],
) -> RepoInventory:
    """Scan one repository using injected IO callables."""
    root = Path(target.resolved_path)
    if not path_exists(root) or not is_dir(root):
        msg = f"repository directory not found: {root}"
        log.warning("repo missing, skipping %s", kv(repo=target.name, path=root))
        return RepoInventory(
            name=target.name,
            role=target.role,
            source=target.source,
            resolved_path=target.resolved_path,
            status="missing",
            files_scanned=0,
            files_skipped=0,
            findings_count=0,
            signals_detected=[],
            findings=[],
            error=msg,
        )

    files_scanned = 0
    files_skipped = 0
    findings: list[Finding] = []

    for file_path in walk_files(root):
        rel_path = file_path.relative_to(root).as_posix()
        name_hits = scan_filename(target.name, rel_path, file_path.name, compiled_rules)
        if name_hits:
            findings.extend(name_hits)

        if should_skip_extension(file_path):
            files_skipped += 1
            continue

        try:
            raw = read_bytes(file_path)
        except OSError as exc:
            log.debug("cannot read file, skipping %s", kv(repo=target.name, file=rel_path, error=str(exc)))
            files_skipped += 1
            continue

        if len(raw) > max_file_bytes:
            log.debug("file too large, skipping %s", kv(repo=target.name, file=rel_path, size_bytes=len(raw)))
            files_skipped += 1
            continue

        if is_binary_bytes(raw):
            files_skipped += 1
            continue

        try:
            text = raw.decode("utf-8")
        except UnicodeDecodeError:
            text = raw.decode("utf-8", errors="ignore")

        files_scanned += 1
        findings.extend(scan_file_content(target.name, rel_path, text, compiled_rules))

    signals = sorted({f.signal for f in findings})
    log.info(
        "scanned repo %s",
        kv(
            repo=target.name,
            files_scanned=files_scanned,
            files_skipped=files_skipped,
            findings=len(findings),
            signals=len(signals),
        ),
    )
    return RepoInventory(
        name=target.name,
        role=target.role,
        source=target.source,
        resolved_path=target.resolved_path,
        status="scanned",
        files_scanned=files_scanned,
        files_skipped=files_skipped,
        findings_count=len(findings),
        signals_detected=signals,
        findings=findings,
    )


def build_inventory(
    system_name: str,
    manifest_path: Path,
    targets: list[RepoTarget],
    planned_agents: list[PlannedAgent],
    max_file_bytes: int,
    path_exists: Callable[[Path], bool],
    is_dir: Callable[[Path], bool],
    walk_files: Callable[[Path], list[Path]],
    read_bytes: Callable[[Path], bytes],
) -> Inventory:
    compiled_rules = compile_rules()
    repo_inventories: list[RepoInventory] = []
    category_counts: Counter[str] = Counter()
    signal_counts: Counter[str] = Counter()

    for target in targets:
        inv = scan_repository(
            target=target,
            compiled_rules=compiled_rules,
            max_file_bytes=max_file_bytes,
            path_exists=path_exists,
            is_dir=is_dir,
            walk_files=walk_files,
            read_bytes=read_bytes,
        )
        repo_inventories.append(inv)
        for finding in inv.findings:
            category_counts[finding.category] += 1
            signal_counts[finding.signal] += 1

    return Inventory(
        system_name=system_name,
        manifest_path=str(manifest_path),
        repos_scanned=sum(1 for r in repo_inventories if r.status == "scanned"),
        files_scanned=sum(r.files_scanned for r in repo_inventories),
        files_skipped=sum(r.files_skipped for r in repo_inventories),
        total_findings=sum(r.findings_count for r in repo_inventories),
        summary_by_category=dict(sorted(category_counts.items())),
        summary_by_signal=dict(sorted(signal_counts.items(), key=lambda item: (-item[1], item[0]))),
        planned_agents=planned_agents,
        repos=repo_inventories,
    )


def render_summary(inventory: Inventory) -> str:
    name_w = max(len("REPO"), *(len(r.name) for r in inventory.repos))
    status_w = max(len("STATUS"), *(len(r.status) for r in inventory.repos))
    lines = [
        f"System: {inventory.system_name}",
        f"Repos scanned: {inventory.repos_scanned}/{len(inventory.repos)} | "
        f"Files: {inventory.files_scanned} scanned, {inventory.files_skipped} skipped | "
        f"Findings: {inventory.total_findings}",
        "",
        f"{'REPO':<{name_w}}  {'STATUS':<{status_w}}  {'FILES':>6}  {'FINDINGS':>8}  TOP SIGNALS",
    ]
    for repo in inventory.repos:
        top = ", ".join(repo.signals_detected[:4])
        if len(repo.signals_detected) > 4:
            top += f" (+{len(repo.signals_detected) - 4})"
        lines.append(
            f"{repo.name:<{name_w}}  {repo.status:<{status_w}}  {repo.files_scanned:>6}  {repo.findings_count:>8}  {top}"
        )
    if inventory.summary_by_category:
        lines.append("")
        lines.append("By category:")
        for cat, count in inventory.summary_by_category.items():
            lines.append(f"  {cat}: {count}")
    if inventory.planned_agents:
        lines.append(f"Planned agents: {len(inventory.planned_agents)}")
    return "\n".join(lines)


# --------------------------------------------------------------------------- io edge


def read_manifest_file(path: Path) -> dict[str, Any]:
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as exc:
        raise ScriptFailure(f"cannot read manifest {kv(path=path, error=type(exc).__name__, detail=str(exc))}") from exc

    if path.suffix.lower() == ".json":
        try:
            data = json.loads(text)
        except json.JSONDecodeError as exc:
            raise ScriptFailure(f"invalid JSON manifest {kv(path=path, error=str(exc))}") from exc
    else:
        try:
            data = yaml.safe_load(text)
        except yaml.YAMLError as exc:
            raise ScriptFailure(f"invalid YAML manifest {kv(path=path, error=str(exc))}") from exc

    if not isinstance(data, dict):
        raise ScriptFailure(f"manifest root must be an object/mapping {kv(path=path)}")
    return data


def write_text_file(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def fs_exists(path: Path) -> bool:
    return path.exists()


def fs_is_dir(path: Path) -> bool:
    return path.is_dir()


def fs_walk_files(root: Path) -> list[Path]:
    found: list[Path] = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(d for d in dirnames if not should_skip_dir(d))
        parent = Path(dirpath)
        for filename in sorted(filenames):
            found.append(parent / filename)
    return found


def fs_read_bytes(path: Path) -> bytes:
    return path.read_bytes()


# --------------------------------------------------------------------------- cli


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(__doc__ or "").splitlines()[0],
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    parser.add_argument(
        "manifest",
        type=Path,
        metavar="MANIFEST",
        help="path to repos.yaml or sync_manifest.json",
    )
    parser.add_argument(
        "--repos-dir",
        type=Path,
        default=None,
        metavar="DIR",
        help="directory containing cloned repos when reading repos.yaml; defaults to <manifest-dir>/repos",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=None,
        metavar="PATH",
        help="path to write inventory.json; defaults to <manifest-dir>/inventory.json",
    )
    parser.add_argument(
        "--max-file-bytes",
        type=int,
        default=1_048_576,
        metavar="BYTES",
        help="skip files larger than this size in bytes",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="print full Inventory JSON to stdout instead of a summary table",
    )
    parser.add_argument("-v", "--verbose", action="store_true", help="log DEBUG lines too")
    return parser.parse_args(argv)


def main() -> int:
    args = parse_args()
    setup_logging(args.verbose)
    started = time.monotonic()

    manifest_path = args.manifest.resolve(strict=False)
    repos_dir = (args.repos_dir or (manifest_path.parent / "repos")).resolve(strict=False)
    output_path = (args.output or (manifest_path.parent / "inventory.json")).resolve(strict=False)

    log.info(
        "starting %s",
        kv(
            manifest=manifest_path,
            repos_dir=repos_dir,
            output=output_path,
            max_file_bytes=args.max_file_bytes,
            json=args.json,
        ),
    )

    try:
        raw_data = read_manifest_file(manifest_path)
        system_name, targets, planned_agents = load_targets_from_data(raw_data, manifest_path, repos_dir)
        inventory = build_inventory(
            system_name=system_name,
            manifest_path=manifest_path,
            targets=targets,
            planned_agents=planned_agents,
            max_file_bytes=args.max_file_bytes,
            path_exists=fs_exists,
            is_dir=fs_is_dir,
            walk_files=fs_walk_files,
            read_bytes=fs_read_bytes,
        )
    except ScriptFailure as exc:
        log.critical("%s", exc)
        return 1

    write_text_file(output_path, inventory.model_dump_json(indent=2) + "\n")
    log.info("wrote inventory %s", kv(path=output_path, findings=inventory.total_findings))

    if args.json:
        print(inventory.model_dump_json(indent=2))
    else:
        print(render_summary(inventory))

    log.info(
        "done %s",
        kv(
            repos_scanned=inventory.repos_scanned,
            files_scanned=inventory.files_scanned,
            findings=inventory.total_findings,
            elapsed_s=time.monotonic() - started,
        ),
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
