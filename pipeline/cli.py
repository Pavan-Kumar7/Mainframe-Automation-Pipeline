"""Zowe CLI orchestration for a simple JCL submission workflow."""
from __future__ import annotations

import argparse
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

JOB_ID_RE = re.compile(r"\b(JOB[0-9]{5,})\b", re.IGNORECASE)
DATASET_MEMBER_RE = re.compile(r"^[A-Z0-9@$#-]+(?:\.[A-Z0-9@$#-]+)*\([A-Z0-9@$#-]+\)$", re.IGNORECASE)


class PipelineError(RuntimeError):
    """Raised when validation or a Zowe CLI operation fails."""


def load_config(path: Path) -> dict[str, Any]:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise PipelineError(f"Config file not found: {path}") from exc
    except json.JSONDecodeError as exc:
        raise PipelineError(f"Invalid JSON in config: {exc}") from exc
    required = ("jcl_target", "spool_dir")
    missing = [key for key in required if not data.get(key)]
    if missing:
        raise PipelineError("Missing config value(s): " + ", ".join(missing))
    if not DATASET_MEMBER_RE.fullmatch(str(data["jcl_target"]).strip()):
        raise PipelineError("jcl_target must be a fully qualified data set member, e.g. USER.JCL(MEMBER)")
    return data


def validate_jcl(path: Path) -> None:
    if not path.is_file():
        raise PipelineError(f"JCL file does not exist: {path}")
    content = path.read_text(encoding="utf-8", errors="replace")
    if not content.strip():
        raise PipelineError("JCL file is empty")
    if not any(line.lstrip().startswith("//") for line in content.splitlines()):
        raise PipelineError("JCL validation failed: no // JCL statements found")


def build_zowe_command(args: list[str]) -> list[str]:
    profile = os.getenv("ZOWE_PROFILE")
    command = ["zowe", *args]
    if profile:
        command.extend(["-- zos-profile", profile])
    return command


def run_command(args: list[str], *, dry_run: bool = False) -> str:
    command = build_zowe_command(args)
    printable = shlex.join(command)
    print(f"$ {printable}")
    if dry_run:
        return ""
    if shutil.which("zowe") is None:
        raise PipelineError("Zowe CLI executable 'zowe' was not found on PATH")
    completed = subprocess.run(command, text=True, capture_output=True, check=False)
    if completed.stdout:
        print(completed.stdout.rstrip())
    if completed.returncode != 0:
        if completed.stderr:
            print(completed.stderr.rstrip(), file=sys.stderr)
        raise PipelineError(f"Command failed with exit code {completed.returncode}: {printable}")
    return completed.stdout.strip()


def extract_job_id(output: str) -> str:
    match = JOB_ID_RE.search(output)
    if not match:
        raise PipelineError("Could not find a JOBnnnnn identifier in Zowe submit output")
    return match.group(1).upper()


def run_pipeline(config: dict[str, Any], jcl_path: Path, *, dry_run: bool = False) -> str | None:
    validate_jcl(jcl_path)
    target = str(config["jcl_target"]).strip().upper()
    spool_dir = Path(config["spool_dir"]).expanduser()
    timeout = int(os.getenv("PIPELINE_TIMEOUT_SECONDS", config.get("timeout_seconds", 600)))
    interval = int(os.getenv("PIPELINE_POLL_INTERVAL_SECONDS", config.get("poll_interval_seconds", 10)))
    if timeout <= 0 or interval <= 0:
        raise PipelineError("Timeout and poll interval must be positive integers")

    print("[1/5] JCL validation passed")
    print("[2/5] Upload JCL member")
    run_command(["zos-files", "upload", "file-to-data-set", str(jcl_path), target], dry_run=dry_run)
    print("[3/5] Submit JCL")
    submit_output = run_command(["zos-jobs", "submit", "data-set", target], dry_run=dry_run)
    if dry_run:
        print("Dry run complete. No remote commands were executed.")
        return None
    job_id = extract_job_id(submit_output)
    print(f"Submitted job: {job_id}")

    print("[4/5] Monitor job status")
    deadline = time.monotonic() + timeout
    terminal_statuses = {"OUTPUT", "ABEND", "JCL ERROR", "CANCELED", "CANCELLED"}
    while time.monotonic() < deadline:
        status_output = run_command(["zos-jobs", "view", "job-status-by-jobid", job_id])
        upper_status = status_output.upper()
        if any(status in upper_status for status in terminal_statuses):
            break
        time.sleep(interval)
    else:
        raise PipelineError(f"Timed out waiting for {job_id} after {timeout} seconds")

    print("[5/5] Download spool output")
    spool_dir.mkdir(parents=True, exist_ok=True)
    run_command(["zos-jobs", "download", "all-spool-by-jobid", job_id,
                 "--directory", str(spool_dir)])
    print(f"Spool output downloaded to: {spool_dir.resolve()}")
    return job_id


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Upload, submit, monitor and collect a z/OS batch job using Zowe CLI")
    parser.add_argument("--config", type=Path, default=Path("config/config.json"))
    parser.add_argument("--jcl", type=Path, required=True, help="Local JCL file to upload")
    parser.add_argument("--dry-run", action="store_true", help="Validate and display planned commands without running Zowe")
    options = parser.parse_args(argv)
    try:
        config = load_config(options.config)
        run_pipeline(config, options.jcl, dry_run=options.dry_run)
        return 0
    except (PipelineError, OSError, ValueError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
