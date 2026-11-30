"""Run one real Codex benchmark turn and save a compact, independently checkable result."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import queue
import signal
import subprocess
import threading
import textwrap
import time
from datetime import datetime, timezone
from pathlib import Path

MODEL = "gpt-6.1-terra"
CLONE_URL = "https://github.com/ftel-cdc/neon_mdf.git"

PROMPT = """Complete the same three tasks in this directory:
1. Clone {CLONE_URL} at tag v1.0.0 into ./sdk-clone (git clone --depth 1).
2. Using the existing SDK at {sdk}, identify the GT32U2086 CPU core and explain logical boot mode 100.
3. Create ./projects/HelloBench using the SDK bare-metal template, with the SDK paths configured.
If NEON MCP is available, use knowledge_get_device and dev_create_project for tasks 2 and 3;
otherwise use SDK files and normal shell tools. Use git for the clone in both cases.
Do not build, flash, modify the existing SDK, or access hardware. Give a short factual summary.
"""


def clean(value: str, workspace: Path, sdk: Path) -> str:
    return value.replace(str(workspace), "$BENCH_WORKSPACE").replace(str(sdk), "$SDK")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", choices=("with-mcp", "without-mcp"), required=True)
    parser.add_argument("--workspace", type=Path, required=True)
    parser.add_argument("--result", type=Path, required=True)
    parser.add_argument("--sdk", type=Path, required=True)
    parser.add_argument("--server", type=Path, required=True)
    parser.add_argument("--start-signal", type=Path)
    args = parser.parse_args()
    workspace = args.workspace.resolve()
    sdk, server = args.sdk.resolve(), args.server.resolve()
    workspace.mkdir(parents=True, exist_ok=True)
    (workspace / "projects").mkdir(exist_ok=True)

    cmd = ["codex", "exec", "--ignore-user-config", "--ephemeral", "--skip-git-repo-check",
           "--sandbox", "workspace-write", "-c", "sandbox_workspace_write.network_access=true",
           "-m", MODEL, "-c", 'model_reasoning_effort="low"', "--json", "-C", str(workspace)]
    if args.mode == "with-mcp":
        cmd += ["-c", f"mcp_servers.neon.command={json.dumps(str(server))}",
                "-c", "mcp_servers.neon.args=" + json.dumps([
                    "--sdk", str(sdk), "--workspace", str(workspace), "--no-hardware"])]
    cmd.append(PROMPT.format(CLONE_URL=CLONE_URL, sdk=sdk))
    print(f"\033[1;36mCODEX EXEC  /  {args.mode.upper()}\033[0m", flush=True)
    print("Tasks: clone SDK  |  read chip  |  create project", flush=True)
    print(f"Model: {MODEL}  |  reasoning: low", flush=True)

    if args.start_signal:
        args.start_signal.write_text("started\n", encoding="utf-8")
    started_utc = datetime.now(timezone.utc).isoformat()
    started = time.monotonic()
    events: list[dict] = []
    usage = None
    final = ""
    failure = None
    successful_mcp_calls: list[str] = []
    with (workspace / "codex.stderr").open("w+", encoding="utf-8") as err:
        process = subprocess.Popen(cmd, cwd=workspace, stdout=subprocess.PIPE, stderr=err,
                                   stdin=subprocess.DEVNULL, text=True, bufsize=1, start_new_session=True)
        assert process.stdout is not None
        lines: queue.Queue[str | None] = queue.Queue()

        def collect() -> None:
            assert process.stdout is not None
            for item in process.stdout:
                lines.put(item)
            lines.put(None)

        threading.Thread(target=collect, daemon=True).start()
        deadline = started + 600
        while time.monotonic() < deadline:
            try:
                line = lines.get(timeout=1)
            except queue.Empty:
                continue
            if line is None:
                break
            try:
                event = json.loads(line)
            except json.JSONDecodeError:
                continue
            kind = event.get("type")
            item = event.get("item") or {}
            elapsed = round(time.monotonic() - started, 2)
            if kind == "item.started" and item.get("type") == "command_execution":
                command = clean(item.get("command", ""), workspace, sdk)
                events.append({"at_s": elapsed, "kind": "command", "detail": command})
                short = textwrap.shorten(" ".join(command.split()), width=65, placeholder=" ...")
                print(f"\033[0;33m[{elapsed:6.1f}s] shell\033[0m  {short}", flush=True)
            elif kind == "item.started" and item.get("type") == "mcp_tool_call":
                tool = f"{item.get('server', '')}.{item.get('tool', '')}"
                events.append({"at_s": elapsed, "kind": "mcp", "detail": tool})
                print(f"\033[0;35m[{elapsed:6.1f}s] MCP\033[0m    {tool}", flush=True)
            elif kind == "item.completed" and item.get("type") == "mcp_tool_call":
                result = item.get("result") or {}
                if (item.get("status") == "completed" and not item.get("error") and
                        not result.get("is_error") and not result.get("isError")):
                    successful_mcp_calls.append(item.get("tool", ""))
            elif kind == "item.completed" and item.get("type") == "agent_message":
                final = clean(item.get("text", ""), workspace, sdk)
            elif kind == "turn.completed":
                usage = event.get("usage")
            elif kind in ("turn.failed", "error"):
                failure = str(event.get("error") or event.get("message") or event)
        try:
            process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            os.killpg(process.pid, signal.SIGTERM)
            try:
                process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                os.killpg(process.pid, signal.SIGKILL)
                process.wait()
            failure = failure or "benchmark timed out"
        returncode = process.returncode
        elapsed = round(time.monotonic() - started, 2)
        if returncode and not failure:
            err.seek(0)
            failure = clean(err.read()[-1500:], workspace, sdk)

    project = workspace / "projects" / "HelloBench"
    required = [project / "CMakeLists.txt", project / "CMakePresets.json", project / "Src/main.c"]
    files = all(p.is_file() for p in required)
    placeholders = files and all("__APP_NAME__" not in p.read_text(errors="replace") and
                                 "__NEON_MDF_RELATIVE_PATH__" not in p.read_text(errors="replace") for p in required)
    preset_resolves = False
    if files:
        try:
            preset = json.loads((project / "CMakePresets.json").read_text())
            preset_resolves = bool(preset.get("include")) and all(
                (project / item).resolve().is_file() for item in preset["include"])
        except (OSError, ValueError, TypeError):
            pass
    clone = workspace / "sdk-clone"
    clone_rev = subprocess.run(["git", "-C", str(clone), "rev-parse", "HEAD"], capture_output=True,
                               text=True, check=False).stdout.strip() if clone.is_dir() else ""
    sdk_rev = subprocess.run(["git", "-C", str(sdk), "rev-parse", "HEAD"], capture_output=True,
                             text=True, check=True).stdout.strip()
    source_root = server.parents[2]
    source_rev = subprocess.run(["git", "-C", str(source_root), "rev-parse", "HEAD"], capture_output=True,
                                text=True, check=True).stdout.strip()
    source_diff = subprocess.run(["git", "-C", str(source_root), "diff", "--binary"], capture_output=True,
                                 check=True).stdout
    mcp_calls = [event["detail"] for event in events if event["kind"] == "mcp"]
    validation = {"clone_at_sdk_revision": bool(clone_rev and clone_rev == sdk_rev),
                  "project_files_present": files, "template_placeholders_replaced": placeholders,
                  "preset_paths_resolve": preset_resolves,
                  "cpu_and_boot_in_answer": "cortex-m0" in final.lower() and "100" in final,
                  "expected_mcp_usage": ("dev_create_project" in successful_mcp_calls and
                                         any(t in successful_mcp_calls for t in
                                             ("knowledge_get_device", "prog_list_boot_modes")))
                  if args.mode == "with-mcp" else not mcp_calls}
    ok = returncode == 0 and usage is not None and all(validation.values())
    total = (usage["input_tokens"] + usage["output_tokens"]) if usage else None
    result = {"mode": args.mode, "model": MODEL, "reasoning_effort": "low", "started_utc": started_utc,
              "elapsed_s": elapsed, "usage": usage, "total_tokens": total,
              "sdk_revision": sdk_rev, "mcp_revision": source_rev,
              "mcp_modified": bool(source_diff), "mcp_diff_sha256": hashlib.sha256(source_diff).hexdigest(),
              "clone_url": CLONE_URL, "returncode": returncode, "ok": ok, "validation": validation,
              "events": events, "final": final, "failure": failure}
    args.result.parent.mkdir(parents=True, exist_ok=True)
    args.result.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"\n\033[1;32m{'SUCCESS' if ok else 'INVALID'}\033[0m  {elapsed:.2f} s", flush=True)
    if usage:
        print(f"Input {usage['input_tokens']:,}  |  Output {usage['output_tokens']:,}  |  Total {total:,}", flush=True)
        print(f"Cached input {usage.get('cached_input_tokens', 0):,} (included in input)", flush=True)
    print("Checks: " + ("all passed" if all(validation.values()) else "FAILED (see results)"), flush=True)
    if failure:
        print(f"ERROR: {failure[:500]}", flush=True)
    if not ok:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
