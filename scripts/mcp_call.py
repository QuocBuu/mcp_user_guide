"""Call a NEON MCP tool over stdio for terminal demonstrations (requires the MCP Python package)."""
from __future__ import annotations

import argparse
import asyncio
import json
import os

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


async def call(args: argparse.Namespace) -> None:
    params = StdioServerParameters(command=args.server, args=["--sdk", args.sdk, "--workspace", args.workspace,
                                                               "--log-level", "ERROR"],
                                   env=dict(os.environ))
    async with stdio_client(params) as (read, write), ClientSession(read, write) as session:
        await session.initialize()
        result = await session.call_tool(args.tool, json.loads(args.arguments))
        if result.is_error:
            raise SystemExit("MCP tool error: " + " ".join(getattr(c, "text", "") for c in result.content))
        data = result.structured_content
        if args.require_ok and not data.get("ok"):
            raise SystemExit("Tool returned ok=false: " + json.dumps(data, ensure_ascii=False))
        if args.fields:
            data = {key: data[key] for key in args.fields.split(",")}
        if args.checks:
            data["checks"] = [{k: c[k] for k in ("name", "ok", "required")} for c in data["checks"]
                              if c["name"] in {"arm-none-eabi-gcc", "cmake", "ninja", "python"}]
        if args.names:
            data["examples"] = [{k: e[k] for k in ("name", "path")} for e in data["examples"]]
        print(json.dumps(data, indent=2, ensure_ascii=False))


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("tool")
    parser.add_argument("arguments", nargs="?", default="{}", help="JSON object of tool arguments")
    parser.add_argument("--server", default=os.environ.get("NEON_MCP_BIN", "neon-mcp"))
    parser.add_argument("--sdk", default=os.environ.get("NEON_MCP_SDK_PATH"), required=not os.environ.get("NEON_MCP_SDK_PATH"))
    parser.add_argument("--workspace", default=os.environ.get("NEON_MCP_WORKSPACE", os.getcwd()))
    parser.add_argument("--fields", help="Comma-separated response fields to display")
    parser.add_argument("--checks", action="store_true", help="Show a short selection of environment checks")
    parser.add_argument("--names", action="store_true", help="Show only example names and paths")
    parser.add_argument("--require-ok", action="store_true", help="Fail if the result does not report ok=true")
    asyncio.run(call(parser.parse_args()))


if __name__ == "__main__":
    main()
