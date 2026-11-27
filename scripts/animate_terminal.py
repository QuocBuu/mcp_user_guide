"""Type a command in a real terminal, execute it, and signal the recording process."""
from __future__ import annotations

import os
import shlex
import subprocess
import sys
import time
from pathlib import Path


def main() -> None:
    command, done_file = sys.argv[1:]
    # Give the capture process time to find the new GNOME Terminal window.
    time.sleep(4)
    print("ubuntu@ubuntu:~/neon-mcp-user-guide$ ", end="", flush=True)
    for character in command:
        print(character, end="", flush=True)
        time.sleep(0.025)
    print(flush=True)
    completed = subprocess.run(shlex.split(command), env=os.environ.copy(), check=False)
    print("\nubuntu@ubuntu:~/neon-mcp-user-guide$ ", end="", flush=True)
    Path(done_file).write_text(str(completed.returncode), encoding="utf-8")
    time.sleep(6)


if __name__ == "__main__":
    main()
