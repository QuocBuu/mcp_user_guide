"""Record real Ubuntu GNOME Terminal windows as GIFs (run inside Xvfb + D-Bus)."""
from __future__ import annotations

import io
import json
import os
import re
import subprocess
import tempfile
import time
from pathlib import Path

from PIL import Image

GUIDE = Path(__file__).resolve().parent.parent
EXAMPLES = [
    ("01-version", "neon-mcp --version"),
    ("02-session", "python scripts/mcp_call.py session_get_context --fields sdk_version,permissions,targets"),
    ("03-environment", "python scripts/mcp_call.py dev_check_environment --fields ready_to_build,checks --checks"),
    ("04-examples", "python scripts/mcp_call.py sdk_find_examples '{\"module\":\"spi\"}' --fields count,examples --names"),
    ("05-log", "python scripts/mcp_call.py analysis_analyze_log '{\"text\":\"[INFO] ready\\n[PASS] complete\"}' --fields line_count,tags,verdict"),
]


def window_id(title: str) -> str:
    deadline = time.monotonic() + 40
    while time.monotonic() < deadline:
        result = subprocess.run(["xwininfo", "-root", "-tree"], text=True, capture_output=True, check=True)
        for line in result.stdout.splitlines():
            if title in line:
                match = re.match(r"\s*(0x[0-9a-f]+)", line)
                if match:
                    return match.group(1)
        time.sleep(0.2)
    raise RuntimeError(f"GNOME Terminal window did not appear: {title}")


def record(name: str, command: str, temporary: Path) -> None:
    title = f"NEON MCP animated guide {name}"
    done = temporary / f"{name}.done"
    subprocess.run(["gnome-terminal", f"--title={title}", "--geometry=120x38", "--",
                    "/usr/bin/python3", str(GUIDE / "scripts/animate_terminal.py"), command, str(done)],
                   check=True, cwd=GUIDE)
    window = window_id(title)
    frames = []
    started = time.monotonic()
    finished = None
    while time.monotonic() - started < 45:
        before = time.monotonic()
        result = subprocess.run(["import", "-window", window, "png:-"], capture_output=True, check=True)
        with Image.open(io.BytesIO(result.stdout)) as image:
            frames.append(image.convert("P", palette=Image.Palette.ADAPTIVE, colors=64))
        if done.exists() and finished is None:
            returncode = int(done.read_text(encoding="utf-8"))
            if returncode:
                raise RuntimeError(f"Command {command!r} exited {returncode}")
            finished = time.monotonic()
        if finished is not None and time.monotonic() - finished >= 2.0:
            break
        time.sleep(max(0, 0.16 - (time.monotonic() - before)))
    if finished is None:
        raise RuntimeError(f"Command {command!r} did not finish in time")
    destination = GUIDE / "images" / f"{name}.gif"
    # Remove the initial window-startup pause so the prompt is visible immediately.
    def prompt_visible(frame: Image.Image) -> bool:
        row = frame.convert("RGB").crop((0, 26, 400, 46))
        return sum(1 for r, g, b in row.getdata() if r > 180 and g > 180 and b > 180) > 300

    first = next((i for i, frame in enumerate(frames) if prompt_visible(frame)), 0)
    frames = frames[first:]
    frames[0].save(destination, save_all=True, append_images=frames[1:], duration=160, loop=0, optimize=True)
    if name in {"06-create", "07-build"}:
        frames[-1].convert("RGB").save(GUIDE / "images" / f"{name}.png")
    print(f"Recorded {destination.name}: {len(frames)} frames", flush=True)


def main() -> None:
    os.chdir(GUIDE)
    with tempfile.TemporaryDirectory(prefix="neon-guide-gif-") as directory:
        if "--project" in os.sys.argv:
            workspace = Path(directory) / "projects"
            workspace.mkdir()
            create = json.dumps({"name": "HelloNeon", "parent_dir": str(workspace)}, separators=(",", ":"))
            build = json.dumps({"app_dir": str(workspace / "HelloNeon")}, separators=(",", ":"))
            examples = [
                ("06-create", f"python scripts/mcp_call.py dev_create_project '{create}' --workspace {workspace} --fields name,app_dir,files"),
                ("07-build", f"python scripts/mcp_call.py dev_build '{build}' --workspace {workspace} --fields ok,stage,profile,artifacts --require-ok"),
            ]
        else:
            examples = EXAMPLES
        for name, command in examples:
            record(name, command, Path(directory))


if __name__ == "__main__":
    main()
