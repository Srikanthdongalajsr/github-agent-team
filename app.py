"""A simple chat page for our agent.

Run:  uv run streamlit run app.py
"""
import asyncio

import streamlit as st
from langchain.agents import create_agent
from langchain_mcp_adapters.client import MultiServerMCPClient

from agents.config import github_repo, llm
from agents.connections import github_connection, our_server

GITHUB_TOOLS = ["search_repositories", "list_issues", "issue_write", "get_file_contents",
                "create_branch", "create_or_update_file", "create_pull_request"]  # no merge tool

CHOICES = {
    "Just the LLM": [],
    "Our MCP server": ["ours"],
    "GitHub's MCP server": ["github"],
    "GitHub's + our extra tools": ["github", "extra"],
}


def connection(name: str) -> dict:
    if name == "ours":
        return our_server("mcp_server.py")   # runs on this laptop
    if name == "extra":
        return our_server("team_tools.py")   # runs on this laptop
    return github_connection(tools=GITHUB_TOOLS, readonly=False)  # runs at GitHub


def text_of(content) -> str:
    """A tool result can be plain text or a list of parts."""
    return content if isinstance(content, str) else "\n".join(p.get("text", "") for p in content if isinstance(p, dict))


async def ask(chat: list, servers: list, status) -> tuple[str, list]:
    owner, repo = github_repo()
    tools = await MultiServerMCPClient({name: connection(name) for name in servers}).get_tools() if servers else []
    agent = create_agent(llm(), tools, system_prompt=(
        f"You help maintain the GitHub repo {owner}/{repo}. The main branch is called main. "
        "Do exactly what is asked, once. To change a file, read it first and send back the whole file. "
        "If you have no tool for something, say so. Never guess. Keep answers short."))

    answer, steps = "", []
    async for step in agent.astream({"messages": chat}, stream_mode="updates"):
        for update in step.values():
            for message in update["messages"]:
                for call in getattr(message, "tool_calls", []):
                    steps.append(f"**{call['name']}** `{str(call['args'])[:300]}`")
                    status.markdown(steps[-1])
                if message.type == "tool":
                    steps.append(f"```\n{text_of(message.content)[:500]}\n```")
                    status.markdown(steps[-1])
                answer = text_of(message.content) or answer
    return answer, steps


st.set_page_config(page_title="My GitHub agent", page_icon="🤖")
st.title("My GitHub agent")

with st.sidebar:
    choice = st.radio("What can the agent use?", list(CHOICES))
    st.caption(f"Repo: {'/'.join(github_repo())}")
    if st.button("New chat"):
        st.session_state.chat = []

chat = st.session_state.setdefault("chat", [])
for message in chat:
    with st.chat_message(message["role"]):
        if message.get("steps"):
            with st.expander("Tools used"):
                for line in message["steps"]:
                    st.markdown(line)
        st.markdown(message["content"])

if question := st.chat_input("Ask your agent, for example: show my repos"):
    st.chat_message("user").markdown(question)
    history = [{"role": m["role"], "content": m["content"]} for m in chat[-6:]]  # the last few messages are enough
    with st.chat_message("assistant"):
        try:
            with st.status("Working...", expanded=True) as status:
                answer, steps = asyncio.run(ask(history + [{"role": "user", "content": question}], CHOICES[choice], status))
                status.update(label="Done", expanded=bool(steps))
            st.markdown(answer)
            chat += [{"role": "user", "content": question}, {"role": "assistant", "content": answer, "steps": steps}]
        except (Exception, SystemExit) as error:
            while getattr(error, "exceptions", None):  # show the real reason, not the wrapper
                error = error.exceptions[0]
            st.error(f"Something went wrong: {error}")
