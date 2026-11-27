"""Record commands typed into an actual interactive GNOME Terminal via X11.

Run from Xvfb and a private D-Bus session with the MCP SDK, binary and build tools on PATH.
Clones and generated projects are confined to a temporary directory.
"""
from __future__ import annotations

import ctypes
import io
import os
import re
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
SHIFTED = {"!": "1", "@": "2", "#": "3", "$": "4", "%": "5", "^": "6", "&": "7", "*": "8",
           "(": "9", ")": "0", "_": "-", "+": "=", "{": "[", "}": "]", "|": "\\",
           ":": ";", '"': "'", "<": ",", ">": ".", "?": "/", "~": "`"}


class Keyboard:
    def __init__(self, window: int) -> None:
        self.x = ctypes.CDLL("libX11.so.6")
        self.xtest = ctypes.CDLL("libXtst.so.6")
        self.x.XOpenDisplay.restype = ctypes.c_void_p
        self.x.XOpenDisplay.argtypes = [ctypes.c_char_p]
        self.x.XKeysymToKeycode.argtypes = [ctypes.c_void_p, ctypes.c_ulong]
        self.x.XKeysymToKeycode.restype = ctypes.c_uint
        self.x.XSetInputFocus.argtypes = [ctypes.c_void_p, ctypes.c_ulong, ctypes.c_int, ctypes.c_ulong]
        self.x.XFlush.argtypes = [ctypes.c_void_p]
        self.xtest.XTestFakeKeyEvent.argtypes = [ctypes.c_void_p, ctypes.c_uint, ctypes.c_int, ctypes.c_ulong]
        self.display = self.x.XOpenDisplay(None)
        if not self.display:
            raise RuntimeError("Cannot open the X11 display")
        self.x.XSetInputFocus(self.display, window, 2, 0)
        self.x.XFlush(self.display)
        self.shift = self.x.XKeysymToKeycode(self.display, 0xFFE1)

    def key(self, character: str) -> None:
        shifted = character in SHIFTED or character.isupper()
        base = SHIFTED.get(character, character.lower() if character.isupper() else character)
        keysym = 0xFF0D if base == "\n" else ord(base)
        code = self.x.XKeysymToKeycode(self.display, keysym)
        if not code:
            raise ValueError(f"No X11 keycode for {character!r}")
        if shifted:
            self.xtest.XTestFakeKeyEvent(self.display, self.shift, 1, 0)
        self.xtest.XTestFakeKeyEvent(self.display, code, 1, 0)
        self.xtest.XTestFakeKeyEvent(self.display, code, 0, 0)
        if shifted:
            self.xtest.XTestFakeKeyEvent(self.display, self.shift, 0, 0)
        self.x.XFlush(self.display)

    def type(self, text: str) -> None:
        for character in text:
            self.key(character)
            time.sleep(0.022)

    def clear(self) -> None:
        control = self.x.XKeysymToKeycode(self.display, 0xFFE3)
        code = self.x.XKeysymToKeycode(self.display, ord("l"))
        self.xtest.XTestFakeKeyEvent(self.display, control, 1, 0)
        self.xtest.XTestFakeKeyEvent(self.display, code, 1, 0)
        self.xtest.XTestFakeKeyEvent(self.display, code, 0, 0)
        self.xtest.XTestFakeKeyEvent(self.display, control, 0, 0)
        self.x.XFlush(self.display)
        time.sleep(0.2)


def find_window(title: str) -> int:
    for _ in range(200):
        result = subprocess.run(["xwininfo", "-root", "-tree"], text=True, capture_output=True, check=True)
        for line in result.stdout.splitlines():
            if title in line:
                match = re.match(r"\s*(0x[0-9a-f]+)", line)
                if match:
                    return int(match.group(1), 16)
        time.sleep(0.2)
    raise RuntimeError("Terminal window not found")


def record(name: str, command: str, keyboard: Keyboard, window: int, signal: Path) -> None:
    previous = signal.stat().st_mtime_ns
    errors: list[BaseException] = []

    def enter() -> None:
        try:
            time.sleep(0.35)
            keyboard.type(command + "\n")
        except BaseException as exc:
            errors.append(exc)

    threading.Thread(target=enter, daemon=True).start()
    frames: list[Image.Image] = []
    done_at: float | None = None
    deadline = time.monotonic() + 180
    while time.monotonic() < deadline:
        started = time.monotonic()
        shot = subprocess.run(["import", "-window", hex(window), "png:-"], capture_output=True, check=True)
        with Image.open(io.BytesIO(shot.stdout)) as image:
            frames.append(image.convert("P", palette=Image.Palette.ADAPTIVE, colors=64))
        if errors:
            raise errors[0]
        if signal.exists() and signal.stat().st_mtime_ns != previous and done_at is None:
            status = int(signal.read_text(encoding="utf-8"))
            if status:
                raise RuntimeError(f"Command failed with status {status}: {command}")
            done_at = time.monotonic()
        if done_at and time.monotonic() - done_at >= 1.6:
            break
        time.sleep(max(0, 0.16 - (time.monotonic() - started)))
    if done_at is None:
        raise TimeoutError(command)
    out = ROOT / "images" / f"{name}.gif"
    frames[0].save(out, save_all=True, append_images=frames[1:], duration=160, loop=0, optimize=True)
    frames[-1].convert("RGB").save(ROOT / "images" / f"{name}.png")
    print(f"Recorded {name}: {len(frames)} frames; command exited 0", flush=True)


def main() -> None:
    with tempfile.TemporaryDirectory(prefix="neon-guide-terminal-") as tmp:
        demo = Path(tmp)
        signal = demo / "prompt.status"
        os.environ["NEON_GUIDE_SIGNAL"] = str(signal)
        os.environ["NEON_DEMO_ROOT"] = str(demo)
        os.environ["NEON_GUIDE_DIR"] = str(ROOT)
        title = "NEON guide actual shell"
        subprocess.run(["gnome-terminal", f"--title={title}", "--geometry=105x12", f"--working-directory={demo}",
                        "--", "bash", "--noprofile", "--rcfile", str(ROOT / "scripts/demo_bashrc.sh"), "-i"],
                       check=True)
        window = find_window(title)
        for _ in range(100):
            if signal.exists():
                break
            time.sleep(0.1)
        else:
            raise RuntimeError("Interactive shell did not start")
        keyboard = Keyboard(window)
        commands = [("12-home", 'cd "$HOME"')] if "--home-only" in sys.argv else [
            ("08-mkdir", "mkdir -p neon-work neon-projects"),
            ("09-cd", "cd neon-work"),
            ("10-clone-sdk", "git -c advice.detachedHead=false clone --branch v1.0.0 \\\n  https://github.com/ftel-cdc/neon_mdf.git"),
            ("11-clone-mcp", "git clone https://github.com/QuocBuu/cdc_mcp.git"),
        ]
        for name, command in commands:
            keyboard.clear()
            record(name, command, keyboard, window, signal)
        keyboard.type('exit\n')


if __name__ == "__main__":
    main()
