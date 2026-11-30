"""Record two sequential real Codex runs in GNOME Terminal and combine them into one GIF."""
from __future__ import annotations

import argparse
import bisect
import io
import json
import math
import os
import re
import shlex
import subprocess
import tempfile
import time
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
FONT_DIR = Path("/usr/share/fonts/truetype/ubuntu")


def find_window(title: str) -> str:
    for _ in range(200):
        listing = subprocess.run(["xwininfo", "-root", "-tree"], capture_output=True, text=True, check=True).stdout
        for line in listing.splitlines():
            if title in line:
                match = re.match(r"\s*(0x[0-9a-f]+)", line)
                if match:
                    return match.group(1)
        time.sleep(0.2)
    raise RuntimeError(f"Cannot find terminal {title!r}")


def record(mode: str, temporary: Path, sdk: Path, server: Path) -> tuple[dict, list[tuple[float, bytes]]]:
    workspace = temporary / mode
    result = temporary / f"{mode}.json"
    marker = temporary / f"{mode}.started"
    title = f"Codex benchmark {mode}"
    arguments = ["python3", "-u", str(ROOT / "scripts/benchmark_codex.py"), "--mode", mode,
                 "--workspace", str(workspace), "--result", str(result), "--start-signal", str(marker),
                 "--sdk", str(sdk), "--server", str(server)]
    shell = "sleep 2; " + shlex.join(arguments) + "; sleep 6"
    subprocess.run(["gnome-terminal", f"--title={title}", "--geometry=90x18", "--",
                    "bash", "-c", shell], check=True, cwd=ROOT)
    window = find_window(title)
    for _ in range(200):
        if marker.exists():
            break
        time.sleep(0.1)
    else:
        raise RuntimeError(f"Codex {mode} did not start")
    started = time.monotonic()
    frames: list[tuple[float, bytes]] = []
    end_at = None
    while time.monotonic() - started < 660:
        before = time.monotonic()
        screenshot = subprocess.run(["import", "-window", window, "png:-"], capture_output=True, check=True)
        frames.append((round(time.monotonic() - started, 2), screenshot.stdout))
        if result.exists() and end_at is None:
            end_at = time.monotonic()
        if end_at and time.monotonic() - end_at >= 2:
            break
        time.sleep(max(0, 1.0 - (time.monotonic() - before)))
    if not result.exists():
        raise RuntimeError(f"Codex {mode} did not produce a result")
    data = json.loads(result.read_text(encoding="utf-8"))
    if not data["ok"]:
        raise RuntimeError(f"Invalid {mode} run: {json.dumps(data, ensure_ascii=False)}")
    print(f"Recorded {mode}: {data['elapsed_s']:.2f}s, {data['total_tokens']:,} tokens", flush=True)
    return data, frames


def image_at(frames: list[tuple[float, bytes]], elapsed: float) -> Image.Image:
    index = max(0, bisect.bisect_right([f[0] for f in frames], elapsed) - 1)
    with Image.open(io.BytesIO(frames[index][1])) as source:
        return source.convert("RGB")


def compose(left: dict, left_frames: list[tuple[float, bytes]], right: dict,
            right_frames: list[tuple[float, bytes]]) -> None:
    first = image_at(left_frames, 0)
    width, height = first.size
    gap, margin, header, footer = 20, 28, 106, 96
    canvas_width = width * 2 + margin * 2 + gap
    canvas_height = height + header + footer
    headline = ImageFont.truetype(str(FONT_DIR / "Ubuntu-B.ttf"), 30)
    label = ImageFont.truetype(str(FONT_DIR / "Ubuntu-B.ttf"), 23)
    body = ImageFont.truetype(str(FONT_DIR / "Ubuntu-R.ttf"), 19)
    small = ImageFont.truetype(str(FONT_DIR / "Ubuntu-R.ttf"), 16)
    frames: list[Image.Image] = []
    duration = max(left["elapsed_s"], right["elapsed_s"])
    times = list(range(0, math.ceil(duration) + 2, 2))
    for second in times:
        image = Image.new("RGB", (canvas_width, canvas_height), "#0c1420")
        draw = ImageDraw.Draw(image)
        draw.text((margin, 13), "CODEX  /  ONE TASK, TWO RUNS", font=headline, fill="#eef6ff")
        draw.text((margin, 54), "Sequential runs  •  accelerated replay  •  actual elapsed time and token counts",
                  font=small, fill="#9bb0c0")
        draw.text((margin, 78), "WITHOUT MCP", font=label, fill="#ffcc80")
        draw.text((margin + width + gap, 78), "WITH NEON MCP", font=label, fill="#70e5cf")
        image.paste(image_at(left_frames, second), (margin, header))
        image.paste(image_at(right_frames, second), (margin + width + gap, header))
        y = header + height + 14
        for x, data, color in ((margin, left, "#ffcc80"), (margin + width + gap, right, "#70e5cf")):
            if second >= data["elapsed_s"]:
                draw.text((x, y), f"{data['elapsed_s']:.1f} s  |  {data['total_tokens']:,} tokens", font=label, fill=color)
                draw.text((x, y + 31), f"Input {data['usage']['input_tokens']:,}  /  output {data['usage']['output_tokens']:,}",
                          font=body, fill="#d6e2ed")
            else:
                draw.text((x, y), "RUNNING…", font=label, fill="#a6b9c9")
        frames.append(image.convert("P", palette=Image.Palette.ADAPTIVE, colors=96))
    durations = [240] * len(frames)
    durations[-1] = 3500
    out = ROOT / "images" / "13-codex-comparison.gif"
    frames[0].save(out, save_all=True, append_images=frames[1:], duration=durations, loop=0, optimize=True)
    frames[-1].convert("RGB").save(ROOT / "images" / "13-codex-comparison.png")
    print(f"Saved {out} ({len(frames)} frames)", flush=True)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--sdk", type=Path, required=True)
    parser.add_argument("--server", type=Path, required=True)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="neon-codex-benchmark-") as directory:
        temporary = Path(directory)
        without, without_frames = record("without-mcp", temporary, args.sdk.resolve(), args.server.resolve())
        with_mcp, with_frames = record("with-mcp", temporary, args.sdk.resolve(), args.server.resolve())
        if without["sdk_revision"] != with_mcp["sdk_revision"]:
            raise RuntimeError("SDK revisions differ between runs")
        if (without["mcp_revision"], without["mcp_diff_sha256"]) != (with_mcp["mcp_revision"], with_mcp["mcp_diff_sha256"]):
            raise RuntimeError("MCP checkout changed between runs")
        compose(without, without_frames, with_mcp, with_frames)
        results = {"method": "One sequential run per mode; same prompt, model, SDK and clone target; "
                             "elapsed wall time includes Codex startup and clone. Cached input is a subset of input.",
                   "runs": [without, with_mcp]}
        destination = ROOT / "benchmarks" / "codex-comparison.json"
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_text(json.dumps(results, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print(f"Saved {destination}", flush=True)


if __name__ == "__main__":
    main()
