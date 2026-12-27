"""See the real messages between the MCP client and our MCP server. No LLM is used.

Run:  uv run day1/extra_handshake.py
"""
import asyncio
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from langchain_mcp_adapters.client import MultiServerMCPClient
from mcp.types import JSONRPCMessage

from agents.connections import our_server

# Every message passes through these two functions. We print it, then let it continue as usual.
write_message = JSONRPCMessage.model_dump_json
read_message = JSONRPCMessage.model_validate_json


def show(who: str, text: str):
    message = json.loads(text)
    for tool in message.get("result", {}).get("tools", []):
        tool.pop("outputSchema", None)  # hidden here to keep the output short
    print(f"\n{who}\n{json.dumps(message, indent=2)}", flush=True)


def client_says(message, **options):
    text = write_message(message, **options)
    show("CLIENT SAYS:", text)
    return text


def server_says(text, **options):
    show("SERVER SAYS:", text)
    return read_message(text, **options)


JSONRPCMessage.model_dump_json = client_says
JSONRPCMessage.model_validate_json = server_says


async def main():
    client = MultiServerMCPClient({"ours": our_server("mcp_server.py")})
    tools = await client.get_tools()  # the handshake happens here
    print(f"\n{len(tools)} tools loaded:", ", ".join(tool.name for tool in tools))


asyncio.run(main())
