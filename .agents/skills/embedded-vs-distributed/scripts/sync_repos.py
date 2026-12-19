#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.12"
# dependencies = [
#     "pydantic>=2.7",
#     "pyyaml>=6.0",
# ]
# ///
"""Validate repos.yaml and shallow-clone or validate target repositories.

What it does:
  Reads an evaluation's `repos.yaml` manifest, validates its schema with Pydantic v2,
  shallow-clones remote git URLs into `evaluations/<name>/repos/<repo_name>` (or fetches
  and fast-forwards existing clones), and validates local path repositories in place
  without copying them. Writes a resolved `sync_manifest.json` next to `repos.yaml`
  unless `--dry-run` is set. Individual repository failures are logged as ERROR and
  recorded in the manifest; the run exits 1 if the manifest is invalid or any repository
  fails to sync.

Output:
  stdout  Human-readable summary table, or JSON (`SyncResult`) with --json. This is
          plain output, not logging, so it can be piped (e.g. `| jq`).
  stderr  Log lines: "YYYY-MM-DD HH:MM LEVEL message key=value ...".
          Levels: DEBUG (only with -v), INFO, WARN, ERROR, FAIL.

Exit codes:
  0  success (all repositories synced/validated, or --dry-run passed)
  1  failure (a FAIL line on stderr says why)
  2  invalid command line (printed by argparse)

Side effects:
  Runs `git clone` / `git fetch` / `git checkout` / `git merge` for remote repositories,
  creates `<repos-dir>` if needed, and writes `<output>` (default: `sync_manifest.json`)
  unless `--dry-run` is passed.

Examples:
  ./sync_repos.py evaluations/acme/repos.yaml --dry-run
  ./sync_repos.py evaluations/acme/repos.yaml --json | jq '.repos[]'
  ./sync_repos.py evaluations/acme/repos.yaml --depth 1 -v

--help output:
[BEGIN HELP]
  $ sync_repos.py --help
  usage: sync_repos.py [-h] [--repos-dir DIR] [--output PATH] [--depth N]
                       [--dry-run] [--json] [-v]
                       MANIFEST

  Validate repos.yaml and shallow-clone or validate target repositories.

  positional arguments:
    MANIFEST         path to evaluations/<name>/repos.yaml

  options:
    -h, --help       show this help message and exit
    --repos-dir DIR  directory for cloned repositories; defaults to <manifest-
                     dir>/repos (default: None)
    --output PATH    path to write sync_manifest.json; defaults to <manifest-
                     dir>/sync_manifest.json (default: None)
    --depth N        git shallow clone/fetch depth (default: 1)
    --dry-run        validate manifest and log planned actions without cloning
                     or writing files (default: False)
    --json           print SyncResult JSON instead of a summary table (default:
                     False)
    -v, --verbose    log DEBUG lines too (default: False)
[END HELP]
"""

from __future__ import annotations

import argparse
import json
import logging
import os
import re
import subprocess
import sys
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any, Literal

import yaml
from pydantic import AliasChoices, BaseModel, ConfigDict, Field, ValidationError, field_validator

log = logging.getLogger("sync_repos")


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


# --------------------------------------------------------------------------- models

_REPO_NAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*$")
_GIT_URL_RE = re.compile(r"^(?:https?|ssh|git|file)://|^git@[^:]+:.+", re.IGNORECASE)


class RepoEntry(BaseModel):
    model_config = ConfigDict(frozen=True, populate_by_name=True)

    name: str
    source: str
    ref: str | None = Field(default=None, validation_alias=AliasChoices("ref", "branch"))
    role: str | None = None

    @field_validator("name")
    @classmethod
    def validate_name(cls, value: str) -> str:
        if not _REPO_NAME_RE.match(value):
            raise ValueError(
                f"invalid repo name {value!r}; must start with alphanumeric and contain only [A-Za-z0-9._-]"
            )
        return value

    @field_validator("source")
    @classmethod
    def validate_source(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("repo source must not be empty")
        return stripped


class PlannedAgent(BaseModel):
    model_config = ConfigDict(frozen=True)

    name: str
    goal: str
    target_repos: list[str] = Field(default_factory=list)
    notes: str | None = None


class ReposManifest(BaseModel):
    model_config = ConfigDict(frozen=True)

    system_name: str
    description: str | None = None
    platform_context: dict[str, Any] | str | None = None
    repos: list[RepoEntry]
    planned_agents: list[PlannedAgent] = Field(default_factory=list)

    @field_validator("repos")
    @classmethod
    def validate_unique_repo_names(cls, entries: list[RepoEntry]) -> list[RepoEntry]:
        if not entries:
            raise ValueError("repos list must not be empty")
        seen: set[str] = set()
        for entry in entries:
            if entry.name in seen:
                raise ValueError(f"duplicate repo name {entry.name!r} in manifest")
            seen.add(entry.name)
        return entries


SourceType = Literal["git", "local"]
SyncAction = Literal[
    "cloned",
    "updated",
    "validated",
    "would-clone",
    "would-update",
    "would-validate",
    "failed",
]


class SyncedRepo(BaseModel):
    model_config = ConfigDict(frozen=True)

    name: str
    source: str
    source_type: SourceType
    ref: str | None = None
    role: str | None = None
    resolved_path: str
    action: SyncAction
    commit: str | None = None
    error: str | None = None


class SyncResult(BaseModel):
    model_config = ConfigDict(frozen=True)

    system_name: str
    manifest_path: str
    repos_dir: str
    dry_run: bool
    repos: list[SyncedRepo]
    planned_agents: list[PlannedAgent] = Field(default_factory=list)


class CommandOutcome(BaseModel):
    model_config = ConfigDict(frozen=True)

    returncode: int
    stdout: str
    stderr: str


# --------------------------------------------------------------------------- pure core


def is_git_url(source: str) -> bool:
    """Return True if `source` looks like a remote or file:// Git URL."""
    return bool(_GIT_URL_RE.match(source.strip()))


def parse_manifest_yaml(raw_text: str, source_label: str = "repos.yaml") -> ReposManifest:
    """Parse and validate YAML text into a `ReposManifest`."""
    try:
        raw_data = yaml.safe_load(raw_text)
    except yaml.YAMLError as exc:
        raise ScriptFailure(f"invalid YAML in manifest {kv(path=source_label, error=str(exc))}") from exc

    if not isinstance(raw_data, dict):
        raise ScriptFailure(
            f"manifest root must be a YAML mapping {kv(path=source_label, actual_type=type(raw_data).__name__)}"
        )

    try:
        return ReposManifest.model_validate(raw_data)
    except ValidationError as exc:
        first_err = exc.errors()[0] if exc.errors() else {"msg": str(exc), "loc": ()}
        loc = ".".join(str(part) for part in first_err.get("loc", ()))
        msg = str(first_err.get("msg", exc))
        raise ScriptFailure(
            f"manifest validation failed {kv(path=source_label, field=loc or 'root', error=msg, errors=len(exc.errors()))}"
        ) from exc


def resolve_local_path(source: str, base_dir: Path) -> Path:
    """Resolve a local repo path relative to `base_dir` (expanding `~`)."""
    candidate = Path(source).expanduser()
    if not candidate.is_absolute():
        candidate = base_dir / candidate
    return candidate.resolve(strict=False)


def build_clone_command(source: str, target_dir: Path, depth: int, ref: str | None) -> list[str]:
    cmd = ["git", "clone", "--depth", str(depth)]
    if ref:
        cmd.extend(["--branch", ref])
    cmd.extend([source, str(target_dir)])
    return cmd


def sync_single_repo(
    entry: RepoEntry,
    base_dir: Path,
    repos_dir: Path,
    depth: int,
    dry_run: bool,
    run_cmd: Callable[[list[str]], CommandOutcome],
    path_exists: Callable[[Path], bool],
    is_dir: Callable[[Path], bool],
    is_git_repo: Callable[[Path], bool],
    mkdir: Callable[[Path], None],
) -> SyncedRepo:
    """Sync or validate one repository entry using injected IO callables."""
    if not is_git_url(entry.source):
        resolved = resolve_local_path(entry.source, base_dir)
        if not path_exists(resolved):
            msg = f"local path does not exist: {resolved}"
            log.error("local repo missing %s", kv(repo=entry.name, path=resolved))
            return SyncedRepo(
                name=entry.name,
                source=entry.source,
                source_type="local",
                ref=entry.ref,
                role=entry.role,
                resolved_path=str(resolved),
                action="failed",
                error=msg,
            )
        if not is_dir(resolved):
            msg = f"local path is not a directory: {resolved}"
            log.error("local repo not a directory %s", kv(repo=entry.name, path=resolved))
            return SyncedRepo(
                name=entry.name,
                source=entry.source,
                source_type="local",
                ref=entry.ref,
                role=entry.role,
                resolved_path=str(resolved),
                action="failed",
                error=msg,
            )

        commit: str | None = None
        if is_git_repo(resolved):
            rev = run_cmd(["git", "-C", str(resolved), "rev-parse", "HEAD"])
            if rev.returncode == 0:
                commit = rev.stdout.strip() or None

        action: SyncAction = "would-validate" if dry_run else "validated"
        log.info("local repo %s %s", action, kv(repo=entry.name, path=resolved, commit=commit or "none"))
        return SyncedRepo(
            name=entry.name,
            source=entry.source,
            source_type="local",
            ref=entry.ref,
            role=entry.role,
            resolved_path=str(resolved),
            action=action,
            commit=commit,
        )

    target_dir = repos_dir / entry.name
    exists = path_exists(target_dir)
    if exists and not is_git_repo(target_dir):
        msg = f"target directory exists but is not a git repository: {target_dir}"
        log.error("target collision %s", kv(repo=entry.name, path=target_dir))
        return SyncedRepo(
            name=entry.name,
            source=entry.source,
            source_type="git",
            ref=entry.ref,
            role=entry.role,
            resolved_path=str(target_dir),
            action="failed",
            error=msg,
        )

    if dry_run:
        planned: SyncAction = "would-update" if exists else "would-clone"
        log.info(
            "dry-run plan %s",
            kv(repo=entry.name, action=planned, source=entry.source, ref=entry.ref or "default", target=target_dir),
        )
        return SyncedRepo(
            name=entry.name,
            source=entry.source,
            source_type="git",
            ref=entry.ref,
            role=entry.role,
            resolved_path=str(target_dir),
            action=planned,
        )

    if not exists:
        mkdir(repos_dir)
        cmd = build_clone_command(entry.source, target_dir, depth=depth, ref=entry.ref)
        log.info("cloning repo %s", kv(repo=entry.name, source=entry.source, ref=entry.ref or "default", depth=depth))
        outcome = run_cmd(cmd)
        if outcome.returncode != 0:
            err = outcome.stderr.strip() or outcome.stdout.strip() or f"exit code {outcome.returncode}"
            log.error("clone failed %s", kv(repo=entry.name, rc=outcome.returncode, error=err))
            return SyncedRepo(
                name=entry.name,
                source=entry.source,
                source_type="git",
                ref=entry.ref,
                role=entry.role,
                resolved_path=str(target_dir),
                action="failed",
                error=err,
            )
        commit_out = run_cmd(["git", "-C", str(target_dir), "rev-parse", "HEAD"])
        commit = commit_out.stdout.strip() if commit_out.returncode == 0 else None
        return SyncedRepo(
            name=entry.name,
            source=entry.source,
            source_type="git",
            ref=entry.ref,
            role=entry.role,
            resolved_path=str(target_dir),
            action="cloned",
            commit=commit or None,
        )

    # Existing clone: fetch and fast-forward.
    fetch_cmd = ["git", "-C", str(target_dir), "fetch", "--depth", str(depth), "origin"]
    if entry.ref:
        fetch_cmd.append(entry.ref)
    log.info("updating repo %s", kv(repo=entry.name, ref=entry.ref or "default", depth=depth))
    fetch_outcome = run_cmd(fetch_cmd)
    if fetch_outcome.returncode != 0:
        err = fetch_outcome.stderr.strip() or fetch_outcome.stdout.strip() or f"exit code {fetch_outcome.returncode}"
        log.error("fetch failed %s", kv(repo=entry.name, rc=fetch_outcome.returncode, error=err))
        return SyncedRepo(
            name=entry.name,
            source=entry.source,
            source_type="git",
            ref=entry.ref,
            role=entry.role,
            resolved_path=str(target_dir),
            action="failed",
            error=err,
        )

    merge_outcome = run_cmd(["git", "-C", str(target_dir), "merge", "--ff-only", "FETCH_HEAD"])
    if merge_outcome.returncode != 0:
        err = merge_outcome.stderr.strip() or merge_outcome.stdout.strip() or f"exit code {merge_outcome.returncode}"
        log.error("fast-forward failed %s", kv(repo=entry.name, rc=merge_outcome.returncode, error=err))
        return SyncedRepo(
            name=entry.name,
            source=entry.source,
            source_type="git",
            ref=entry.ref,
            role=entry.role,
            resolved_path=str(target_dir),
            action="failed",
            error=err,
        )

    commit_out = run_cmd(["git", "-C", str(target_dir), "rev-parse", "HEAD"])
    commit = commit_out.stdout.strip() if commit_out.returncode == 0 else None
    return SyncedRepo(
        name=entry.name,
        source=entry.source,
        source_type="git",
        ref=entry.ref,
        role=entry.role,
        resolved_path=str(target_dir),
        action="updated",
        commit=commit or None,
    )


def sync_all(
    manifest: ReposManifest,
    manifest_path: Path,
    repos_dir: Path,
    depth: int,
    dry_run: bool,
    run_cmd: Callable[[list[str]], CommandOutcome],
    path_exists: Callable[[Path], bool],
    is_dir: Callable[[Path], bool],
    is_git_repo: Callable[[Path], bool],
    mkdir: Callable[[Path], None],
) -> SyncResult:
    """Sync or validate every repository entry in `manifest`."""
    base_dir = manifest_path.parent
    results: list[SyncedRepo] = []
    for entry in manifest.repos:
        results.append(
            sync_single_repo(
                entry=entry,
                base_dir=base_dir,
                repos_dir=repos_dir,
                depth=depth,
                dry_run=dry_run,
                run_cmd=run_cmd,
                path_exists=path_exists,
                is_dir=is_dir,
                is_git_repo=is_git_repo,
                mkdir=mkdir,
            )
        )
    return SyncResult(
        system_name=manifest.system_name,
        manifest_path=str(manifest_path),
        repos_dir=str(repos_dir),
        dry_run=dry_run,
        repos=results,
        planned_agents=manifest.planned_agents,
    )


def render_table(result: SyncResult) -> str:
    name_w = max(len("REPO"), *(len(r.name) for r in result.repos))
    type_w = max(len("TYPE"), *(len(r.source_type) for r in result.repos))
    act_w = max(len("ACTION"), *(len(r.action) for r in result.repos))
    lines = [
        f"System: {result.system_name} ({'dry-run' if result.dry_run else 'synced'})",
        f"{'REPO':<{name_w}}  {'TYPE':<{type_w}}  {'ACTION':<{act_w}}  PATH",
    ]
    for repo in result.repos:
        suffix = f"  [error: {repo.error}]" if repo.error else ""
        lines.append(
            f"{repo.name:<{name_w}}  {repo.source_type:<{type_w}}  {repo.action:<{act_w}}  {repo.resolved_path}{suffix}"
        )
    if result.planned_agents:
        lines.append(f"Planned agents: {len(result.planned_agents)}")
    return "\n".join(lines)


# --------------------------------------------------------------------------- io edge


def read_text_file(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8")
    except OSError as exc:
        raise ScriptFailure(f"cannot read manifest {kv(path=path, error=type(exc).__name__, detail=str(exc))}") from exc


def write_text_file(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def run_subprocess(cmd: list[str]) -> CommandOutcome:
    log.debug("exec %s", kv(cmd=" ".join(cmd)))
    started = time.monotonic()
    completed = subprocess.run(cmd, capture_output=True, text=True, check=False)
    elapsed_ms = (time.monotonic() - started) * 1000
    log.debug("exec done %s", kv(rc=completed.returncode, elapsed_ms=elapsed_ms))
    return CommandOutcome(
        returncode=completed.returncode,
        stdout=completed.stdout,
        stderr=completed.stderr,
    )


def fs_exists(path: Path) -> bool:
    return path.exists()


def fs_is_dir(path: Path) -> bool:
    return path.is_dir()


def fs_is_git_repo(path: Path) -> bool:
    return (path / ".git").exists()


def fs_mkdir(path: Path) -> None:
    path.mkdir(parents=True, exist_ok=True)


# --------------------------------------------------------------------------- cli


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description=(__doc__ or "").splitlines()[0],
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    parser.add_argument("manifest", type=Path, metavar="MANIFEST", help="path to evaluations/<name>/repos.yaml")
    parser.add_argument(
        "--repos-dir",
        type=Path,
        default=None,
        metavar="DIR",
        help="directory for cloned repositories; defaults to <manifest-dir>/repos",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=None,
        metavar="PATH",
        help="path to write sync_manifest.json; defaults to <manifest-dir>/sync_manifest.json",
    )
    parser.add_argument("--depth", type=int, default=1, metavar="N", help="git shallow clone/fetch depth")
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="validate manifest and log planned actions without cloning or writing files",
    )
    parser.add_argument("--json", action="store_true", help="print SyncResult JSON instead of a summary table")
    parser.add_argument("-v", "--verbose", action="store_true", help="log DEBUG lines too")
    return parser.parse_args(argv)


def main() -> int:
    args = parse_args()
    setup_logging(args.verbose)
    started = time.monotonic()

    if args.depth < 1:
        log.critical("invalid depth %s; must be >= 1", kv(depth=args.depth))
        return 1

    manifest_path = args.manifest.resolve(strict=False)
    repos_dir = (args.repos_dir or (manifest_path.parent / "repos")).resolve(strict=False)
    output_path = (args.output or (manifest_path.parent / "sync_manifest.json")).resolve(strict=False)

    log.info(
        "starting %s",
        kv(
            manifest=manifest_path,
            repos_dir=repos_dir,
            output=output_path,
            depth=args.depth,
            dry_run=args.dry_run,
            json=args.json,
        ),
    )

    try:
        raw_text = read_text_file(manifest_path)
        manifest = parse_manifest_yaml(raw_text, source_label=str(manifest_path))
        log.info(
            "manifest validated %s",
            kv(
                system_name=manifest.system_name,
                repos=len(manifest.repos),
                planned_agents=len(manifest.planned_agents),
            ),
        )
        result = sync_all(
            manifest=manifest,
            manifest_path=manifest_path,
            repos_dir=repos_dir,
            depth=args.depth,
            dry_run=args.dry_run,
            run_cmd=run_subprocess,
            path_exists=fs_exists,
            is_dir=fs_is_dir,
            is_git_repo=fs_is_git_repo,
            mkdir=fs_mkdir,
        )
    except ScriptFailure as exc:
        log.critical("%s", exc)
        return 1

    if not args.dry_run:
        write_text_file(output_path, result.model_dump_json(indent=2) + "\n")
        log.info("wrote sync manifest %s", kv(path=output_path, repos=len(result.repos)))

    if args.json:
        print(result.model_dump_json(indent=2))
    else:
        print(render_table(result))

    failed = [r.name for r in result.repos if r.action == "failed"]
    elapsed_s = time.monotonic() - started
    if failed:
        log.critical("sync completed with failures %s", kv(failed=failed, total=len(result.repos), elapsed_s=elapsed_s))
        return 1

    log.info("done %s", kv(repos=len(result.repos), dry_run=args.dry_run, elapsed_s=elapsed_s))
    return 0


if __name__ == "__main__":
    sys.exit(main())
