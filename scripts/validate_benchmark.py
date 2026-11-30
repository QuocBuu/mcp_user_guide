"""Check that the published comparison agrees with the measured run records."""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def main() -> None:
    page = (ROOT / "index.html").read_text(encoding="utf-8")
    for file in ("codex-first-trial.json", "codex-comparison.json"):
        runs = json.loads((ROOT / "benchmarks" / file).read_text(encoding="utf-8"))["runs"]
        assert [r["mode"] for r in runs] == ["without-mcp", "with-mcp"]
        assert len({r["model"] for r in runs}) == len({r["sdk_revision"] for r in runs}) == 1
        for run in runs:
            usage = run["usage"]
            assert run["ok"] and all(run["validation"].values())
            assert run["total_tokens"] == usage["input_tokens"] + usage["output_tokens"]
            assert 0 <= usage["cached_input_tokens"] <= usage["input_tokens"]
            if file == "codex-comparison.json":
                assert f"{run['elapsed_s']:.2f} s" in page
                assert f"{run['total_tokens']:,}" in page
                for field in ("input_tokens", "cached_input_tokens", "output_tokens"):
                    assert f"{usage[field]:,}" in page
        if file == "codex-comparison.json":
            faster = 100 * (runs[0]["elapsed_s"] - runs[1]["elapsed_s"]) / runs[0]["elapsed_s"]
            fewer = 100 * (runs[0]["total_tokens"] - runs[1]["total_tokens"]) / runs[0]["total_tokens"]
            assert f"{faster:.1f}% less time" in page
            assert f"{fewer:.1f}% fewer total tokens" in page
    print("Codex benchmark records and displayed metrics agree")


if __name__ == "__main__":
    main()
