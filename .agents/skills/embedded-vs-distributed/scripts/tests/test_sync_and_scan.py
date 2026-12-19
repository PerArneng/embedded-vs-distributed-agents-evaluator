from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

SCRIPTS_DIR = Path(__file__).resolve().parent.parent


def _load_module(name: str, filename: str) -> Any:
    path = SCRIPTS_DIR / filename
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


sync_repos = _load_module("sync_repos", "sync_repos.py")
scan_repos = _load_module("scan_repos", "scan_repos.py")


# --------------------------------------------------------------------------- sync_repos tests


def test_parse_valid_repos_yaml_example() -> None:
    example_path = SCRIPTS_DIR.parent / "templates" / "repos.yaml.example"
    manifest = sync_repos.parse_manifest_yaml(example_path.read_text(encoding="utf-8"), str(example_path))
    assert manifest.system_name == "acme-commerce"
    assert len(manifest.repos) == 4
    assert manifest.repos[0].ref == "main"
    assert manifest.repos[0].role == "domain-service"
    assert len(manifest.planned_agents) == 2
    assert manifest.planned_agents[0].name == "checkout-fraud-triage"


def test_parse_manifest_branch_alias() -> None:
    raw = """
system_name: alias-test
repos:
  - name: svc-a
    source: https://github.com/org/svc-a.git
    branch: develop
"""
    manifest = sync_repos.parse_manifest_yaml(raw)
    assert manifest.repos[0].ref == "develop"


@pytest.mark.parametrize(
    "bad_yaml",
    [
        "not: [valid: yaml",
        "- just\n- a\n- list\n",
        "repos: []\n",
        "system_name: s\nrepos: []\n",
        """
system_name: dup
repos:
  - name: api
    source: https://github.com/org/api.git
  - name: api
    source: https://github.com/org/api2.git
""",
        """
system_name: bad-name
repos:
  - name: ../escape
    source: https://github.com/org/api.git
""",
    ],
)
def test_parse_manifest_invalid_raises(bad_yaml: str) -> None:
    with pytest.raises(sync_repos.ScriptFailure):
        sync_repos.parse_manifest_yaml(bad_yaml)


def test_is_git_url() -> None:
    assert sync_repos.is_git_url("https://github.com/org/repo.git")
    assert sync_repos.is_git_url("git@github.com:org/repo.git")
    assert sync_repos.is_git_url("ssh://git@example.com/repo.git")
    assert sync_repos.is_git_url("file:///tmp/repo")
    assert not sync_repos.is_git_url("../local-repo")
    assert not sync_repos.is_git_url("/abs/path/to/repo")


def test_sync_local_repo_without_copying(tmp_path: Path) -> None:
    local_repo = tmp_path / "billing-service"
    local_repo.mkdir()
    (local_repo / "app.py").write_text("print('hi')\n", encoding="utf-8")

    eval_dir = tmp_path / "eval"
    eval_dir.mkdir()
    manifest_path = eval_dir / "repos.yaml"
    manifest_path.write_text(
        f"""
system_name: local-sys
repos:
  - name: billing
    source: {local_repo}
    role: domain-service
""",
        encoding="utf-8",
    )

    repos_dir = eval_dir / "repos"
    proc = subprocess.run(
        [sys.executable, str(SCRIPTS_DIR / "sync_repos.py"), str(manifest_path), "--json"],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr
    data = json.loads(proc.stdout)
    assert data["repos"][0]["source_type"] == "local"
    assert data["repos"][0]["action"] == "validated"
    assert Path(data["repos"][0]["resolved_path"]) == local_repo.resolve()
    # Local repo should NOT have been copied into repos_dir.
    assert not (repos_dir / "billing").exists()
    assert (eval_dir / "sync_manifest.json").exists()


def test_sync_dry_run_git_and_local_with_injected_io(tmp_path: Path) -> None:
    manifest = sync_repos.parse_manifest_yaml(
        """
system_name: dry-sys
repos:
  - name: remote-new
    source: https://github.com/org/remote-new.git
    ref: main
  - name: remote-existing
    source: https://github.com/org/remote-existing.git
  - name: local-ok
    source: ./local-svc
"""
    )
    manifest_path = tmp_path / "repos.yaml"
    repos_dir = tmp_path / "repos"
    existing_paths = {repos_dir / "remote-existing", tmp_path / "local-svc"}
    git_paths = {repos_dir / "remote-existing"}
    commands_run: list[list[str]] = []

    def fake_run(cmd: list[str]) -> Any:
        commands_run.append(cmd)
        return sync_repos.CommandOutcome(returncode=0, stdout="deadbeef\n", stderr="")

    result = sync_repos.sync_all(
        manifest=manifest,
        manifest_path=manifest_path,
        repos_dir=repos_dir,
        depth=1,
        dry_run=True,
        run_cmd=fake_run,
        path_exists=lambda p: p in existing_paths,
        is_dir=lambda p: p in existing_paths,
        is_git_repo=lambda p: p in git_paths,
        mkdir=lambda p: (_ for _ in ()).throw(AssertionError("mkdir should not be called in dry-run")),
    )
    actions = {r.name: r.action for r in result.repos}
    assert actions == {
        "remote-new": "would-clone",
        "remote-existing": "would-update",
        "local-ok": "would-validate",
    }
    assert commands_run == []


def test_sync_missing_local_repo_exits_nonzero(tmp_path: Path) -> None:
    manifest_path = tmp_path / "repos.yaml"
    manifest_path.write_text(
        """
system_name: missing-sys
repos:
  - name: ghost
    source: ./does-not-exist
""",
        encoding="utf-8",
    )
    proc = subprocess.run(
        [sys.executable, str(SCRIPTS_DIR / "sync_repos.py"), str(manifest_path), "--json"],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 1
    assert "FAIL" in proc.stderr
    data = json.loads(proc.stdout)
    assert data["repos"][0]["action"] == "failed"


# --------------------------------------------------------------------------- scan_repos tests


def test_scan_multilanguage_agents_mcp_and_surfaces(tmp_path: Path) -> None:
    # Python agent + FastMCP repo
    py_repo = tmp_path / "repos" / "py-agent"
    py_repo.mkdir(parents=True)
    (py_repo / "agent.py").write_text(
        "\n".join(
            [
                "from strands import Agent",
                "from mcp.server.fastmcp import FastMCP",
                "from pydantic_ai import Agent as PydanticAgent",
                "mcp = FastMCP('orders')",
                "@mcp.tool()",
                "def get_order(order_id: str) -> dict:",
                "    return {'id': order_id}",
                "@tool",
                "def refund(order_id: str) -> str:",
                "    return 'ok'",
                "def list_tools():",
                "    return []",
            ]
        )
        + "\n",
        encoding="utf-8",
    )
    (py_repo / ".mcp.json").write_text('{"mcpServers": {"orders": {}}}\n', encoding="utf-8")

    # Skip dirs & binary files should be ignored
    (py_repo / "node_modules" / "pkg").mkdir(parents=True)
    (py_repo / "node_modules" / "pkg" / "index.js").write_text("import { McpServer } from '@modelcontextprotocol/sdk';\n")
    (py_repo / "target").mkdir()
    (py_repo / "target" / "generated.java").write_text("import org.springframework.ai.chat.client.ChatClient;\n")
    (py_repo / "binary.dat").write_bytes(b"\x00\x01\x02@modelcontextprotocol/sdk")

    # TypeScript MCP server repo
    ts_repo = tmp_path / "repos" / "ts-mcp"
    ts_repo.mkdir(parents=True)
    (ts_repo / "server.ts").write_text(
        "\n".join(
            [
                "import { McpServer } from '@modelcontextprotocol/sdk/server/mcp.js';",
                "import { StdioServerTransport } from '@modelcontextprotocol/sdk/server/stdio.js';",
                "import { SSEServerTransport } from '@modelcontextprotocol/sdk/server/sse.js';",
                "import { StreamableHTTPServerTransport } from '@modelcontextprotocol/sdk/server/streamableHttp.js';",
                "import { streamText } from 'ai';",
                "import { BedrockRuntimeClient } from '@aws-sdk/client-bedrock-runtime';",
            ]
        )
        + "\n",
        encoding="utf-8",
    )

    # Java / Spring AI repo with REST + DB transaction boundary
    java_repo = tmp_path / "repos" / "java-svc"
    java_repo.mkdir(parents=True)
    (java_repo / "OrderController.java").write_text(
        "\n".join(
            [
                "import org.springframework.ai.chat.client.ChatClient;",
                "@RestController",
                "public class OrderController {",
                "  @GetMapping('/orders')",
                "  @Transactional",
                "  public String orders() { return \"ok\"; }",
                "}",
            ]
        )
        + "\n",
        encoding="utf-8",
    )
    (java_repo / "pom.xml").write_text(
        "<artifactId>spring-ai-mcp-server</artifactId>\n",
        encoding="utf-8",
    )

    # Manifest pointing at local dirs
    manifest_path = tmp_path / "repos.yaml"
    manifest_path.write_text(
        f"""
system_name: multi-lang
repos:
  - name: py-agent
    source: {py_repo}
    role: agent-service
  - name: ts-mcp
    source: {ts_repo}
    role: mcp-server
  - name: java-svc
    source: {java_repo}
    role: domain-service
planned_agents:
  - name: future-bot
    goal: Automate triage
    target_repos: [java-svc]
""",
        encoding="utf-8",
    )

    output_path = tmp_path / "inventory.json"
    proc = subprocess.run(
        [sys.executable, str(SCRIPTS_DIR / "scan_repos.py"), str(manifest_path), "--output", str(output_path), "--json"],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr
    assert output_path.exists()

    inv = json.loads(proc.stdout)
    assert inv["system_name"] == "multi-lang"
    assert inv["repos_scanned"] == 3
    assert len(inv["planned_agents"]) == 1
    assert inv["summary_by_category"]["agent_framework"] >= 4
    assert inv["summary_by_category"]["mcp"] >= 8
    assert inv["summary_by_category"]["integration_surface"] >= 4

    by_repo = {r["name"]: r for r in inv["repos"]}

    # Verify exact file + line citations and skipped dirs/binaries
    py_findings = by_repo["py-agent"]["findings"]
    assert any(f["file"] == "agent.py" and f["line"] == 1 and f["signal"] == "Strands Agents" for f in py_findings)
    assert any(f["file"] == "agent.py" and f["line"] == 5 and f["signal"] == "MCP Tool/Resource Decorator" for f in py_findings)
    assert any(f["file"] == ".mcp.json" and f["signal"] == "MCP Config File" for f in py_findings)
    assert not any("node_modules" in f["file"] or "target/" in f["file"] or "binary.dat" in f["file"] for f in py_findings)
    assert by_repo["py-agent"]["files_skipped"] == 1  # binary.dat

    ts_signals = set(by_repo["ts-mcp"]["signals_detected"])
    assert "@modelcontextprotocol/sdk" in ts_signals
    assert "StdioServerTransport" in ts_signals
    assert "SSEServerTransport" in ts_signals
    assert "StreamableHTTPServerTransport" in ts_signals
    assert "Vercel AI SDK" in ts_signals
    assert "AWS Bedrock / AgentCore" in ts_signals

    java_signals = set(by_repo["java-svc"]["signals_detected"])
    assert "Spring AI" in java_signals
    assert "Spring AI MCP" in java_signals
    assert "REST Controller / Route" in java_signals
    assert "DB / ORM / Transaction Boundary" in java_signals


def test_scripts_help_exit_zero() -> None:
    for script in ("sync_repos.py", "scan_repos.py"):
        proc = subprocess.run(
            [sys.executable, str(SCRIPTS_DIR / script), "--help"],
            capture_output=True,
            text=True,
            check=False,
        )
        assert proc.returncode == 0, f"{script} --help failed: {proc.stderr}"
        assert "usage:" in proc.stdout
