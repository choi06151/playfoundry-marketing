"""Start the MCP server over stdio with a real client, list the tools and call three of them."""
import asyncio
import json
import sys
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

ROOT = Path(__file__).resolve().parents[1]


async def main() -> dict:
    params = StdioServerParameters(command=sys.executable, args=["-X", "utf8", "-m", "marketingstudio.mcp_server"], cwd=str(ROOT))
    async with stdio_client(params) as (read, write), ClientSession(read, write) as session:
        await session.initialize()
        tools = [t.name for t in (await session.list_tools()).tools]

        async def call(name, **args):
            reply = await session.call_tool(name, args)
            return json.loads(reply.content[0].text)

        spec = str(ROOT / "examples/modular_laser_idle/marketing_spec.json")
        bad = await call("verify_marketing_claims", spec_path=spec, text="Melt endless hordes!", feature_ids=["auto_fire"])
        specs = await call("list_platform_requirements", platform="google_play")
        missing = await call("validate_platform_requirements", file_path="nope.png", spec_id="steam.header_capsule")
        return {"tools": tools, "claim_state": bad["state"], "google_play_specs": len(specs["specs"]), "missing_file_code": missing["error"]["code"]}


if __name__ == "__main__":
    print(json.dumps(asyncio.run(main()), indent=1))
