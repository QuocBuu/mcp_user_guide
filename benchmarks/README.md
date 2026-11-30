# Codex comparison

The GIF shows the second pair of real Codex CLI runs on November 30, 2026. The runs were sequential, without MCP first, then with MCP. Terminal recordings show shortened summaries of actual Codex JSON events; the side-by-side playback is accelerated and does not imply the runs were simultaneous.

| Pair | Without MCP | With MCP |
| --- | --- | --- |
| First | 36.46 s; 162,353 tokens | 28.34 s; 126,568 tokens |
| Second (GIF) | 32.50 s; 119,645 tokens | 23.30 s; 98,768 tokens |

Both modes used Codex CLI 0.165.0, `gpt-6.1-terra`, low reasoning, separate temporary workspaces, identical prompts, the same existing SDK, and a shallow clone of NEON-MDF v1.0.0. Both had network access for the clone. The MCP run used `knowledge_get_device` and `dev_create_project`; the other run used SDK files and shell tools. Hardware access was disabled for the MCP server. Neither mode built or flashed firmware.

Wall time includes Codex startup, tool use and cloning. Token counts are the `turn.completed` values: total is input plus output; cached input is included in input. They do not directly represent monetary cost. Cache, network and other conditions were not controlled; two pairs are illustrative, not a general benchmark.

The SDK was commit `8c9c04358994152e41494b228b1522f29442cb69`. The MCP server was version 0.3.0 at commit `923663b0fbb43b26af3c7a3e88ecb29ed3b08696` **with uncommitted local changes**, so these numbers do not necessarily describe the publicly released commit. The tracked source diff hash is recorded in each JSON result.

After each run the harness checked the clone revision, expected project files, replaced template placeholders, resolvable CMake preset paths, the reported core and boot code, and the expected MCP usage. These checks are not a firmware build or hardware test.

The prompt, model and runner are in [`scripts/benchmark_codex.py`](../scripts/benchmark_codex.py); [`scripts/record_codex_comparison.py`](../scripts/record_codex_comparison.py) records and composes the two real terminal windows. Paths in saved command traces are replaced with `$SDK` and `$BENCH_WORKSPACE` to avoid publishing local paths. The JSON files contain the model-reported token counts, elapsed time, checks, event summaries and final responses.
