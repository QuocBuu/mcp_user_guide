# NEON MCP User Guide

An English, illustrated guide to installing and using NEON MCP with NEON-MDF on Ubuntu 22.04, including a complete first-project tutorial.

**[Read the published guide](https://quocbuu.github.io/mcp_user_guide/)** or download/clone this repository and open [index.html](index.html) in a browser. The guide is self-contained and works offline; links to external projects require an internet connection.

The guide is based on NEON MCP **0.3.0** (source commit `923663b`) and NEON-MDF **1.0.0**. It covers installation, client configuration, discovery, projects, builds, programming, debugging and troubleshooting. Numbered red and yellow boxes explain important precautions.

## Files

- `index.html` — complete guide and table of contents.
- `images/` — animated and still GNOME Terminal captures from Ubuntu 22.04.5 LTS. The clone demos type and execute commands in a real interactive shell; other demos run real commands with paced typing for the recording. Results depend on the host and SDK. No physical board was used for the captures.
- `scripts/mcp_call.py` — small stdio MCP client used to run the documented terminal examples; it prints selected result fields where requested.
- `scripts/animate_terminal.py` and `scripts/capture_animations.py` — animation capture helpers. Capturing again requires GNOME Terminal, Xvfb, D-Bus, ImageMagick, Pillow, and an installed NEON MCP Python environment.
- `scripts/record_terminal.py` records real interactive clone commands in an isolated temporary workspace; `scripts/crop_animations.py` removes unused screen space.
- `AGENTS.md` — writing, command formatting, GIF and verification requirements for future guide changes.
- `benchmarks/` — recorded Codex comparison results, validation and measurement details.
- `.github/workflows/pages.yml` — checks local links and assets on pushes and pull requests, then publishes `main` to GitHub Pages.

The captures represent real commands and tool results, but are not recordings of an AI client. Your AI client may present the same results differently. The project demonstration was built with an Arm toolchain and newer CMake on PATH; the default-path environment recording shows the missing prerequisites before that adjustment.

## Publish as a separate repository

Create an empty repository on your Git hosting service, then run these commands **inside this guide folder**. Replace the remote URL with your own:

```sh
cd /path/to/neon-mcp-user-guide
git init -b main
git add README.md index.html images scripts .github AGENTS.md
git commit -m "Add NEON MCP user guide"
git remote add origin https://github.com/YOUR_USER/YOUR_REPOSITORY.git
git push -u origin main
```

To publish the HTML, configure GitHub Pages to use **GitHub Actions** as its source. The workflow publishes `index.html` and the images after validation succeeds.

## Reproduce a terminal tool call

Run the helper from this folder using the Python environment where NEON MCP is installed:

```sh
export NEON_MCP_SDK_PATH="$HOME/neon-work/neon_mdf"
export NEON_MCP_BIN="$HOME/neon-work/cdc_mcp/.venv/bin/neon-mcp"
"$HOME/neon-work/cdc_mcp/.venv/bin/python" scripts/mcp_call.py \
  sdk_find_examples '{"module":"spi"}' --fields count,examples --names
```

The helper opens a fresh session for each invocation. `--fields`, `--checks`, and `--names` filter the printed output; omit them to inspect the full response. It is for illustration, not a replacement for an AI client.
