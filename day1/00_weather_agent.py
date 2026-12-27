"""Step 0: the smallest useful agent. Two tools, and the second one needs the first one's answer.

Run:  uv run day1/00_weather_agent.py
      uv run day1/00_weather_agent.py Hyderabad
"""
import json
import sys
import urllib.parse
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from langchain.agents import create_agent

from agents.config import llm


def read_json(url: str, **params) -> dict:
    with urllib.request.urlopen(f"{url}?{urllib.parse.urlencode(params)}", timeout=20) as response:
        return json.load(response)


def get_weather(city: str) -> str:
    """Get the weather in a city right now."""
    # Open-Meteo is free and needs no key. It wants a map position, so we look up the city first.
    places = read_json("https://geocoding-api.open-meteo.com/v1/search", name=city, count=1).get("results")
    if not places:
        return f"No city called {city}. Check the spelling."
    now = read_json("https://api.open-meteo.com/v1/forecast", latitude=places[0]["latitude"],
                    longitude=places[0]["longitude"], current="temperature_2m,precipitation,wind_speed_10m")["current"]
    return f"{city}: {now['temperature_2m']} C, rain {now['precipitation']} mm, wind {now['wind_speed_10m']} km/h"


def save_report(text: str) -> str:
    """Save a finished weather report to a file. Get the weather first."""
    Path("weather_report.md").write_text(text, encoding="utf-8")
    return "Saved to weather_report.md"


city = sys.argv[1] if len(sys.argv) > 1 else "Pune"
agent = create_agent(llm(), [get_weather, save_report], system_prompt="You write short weather reports.")
result = agent.invoke({"messages": [{"role": "user", "content": f"Create a weather report for {city} and save it."}]})

# Create a report with \"this is just some text\" and save it.

# Every step the agent took, in order
for message in result["messages"]:
    for call in getattr(message, "tool_calls", []):
        print("Act:   ", call["name"], call["args"])
    if message.type == "tool":
        print("Look:  ", message.content)
print("Answer:", result["messages"][-1].content)


# ------------------------------------------------------------------
# THE FINAL REQUEST: what create_agent sends to Groq
# The LLM reads only the messages and tools, turned into one long text. That text is the prompt.
# Copied from a real run. Settings like temperature are left out.
# ------------------------------------------------------------------
#
# CALL 1
# {
#   "model": "openai/gpt-oss-120b",   <- tells Groq which LLM to run, not part of the prompt
#   "messages": [
#     {"role": "system", "content": "You write short weather reports."},             <- system_prompt
#     {"role": "user", "content": "Create a weather report for Pune and save it."}   <- our question
#   ],
#   "tools": [
#     {
#       "type": "function",
#       "function": {
#         "name": "get_weather",                                  <- function name
#         "description": "Get the weather in a city right now.",  <- docstring
#         "parameters": {                                         <- type hints (city: str)
#           "type": "object",
#           "properties": {"city": {"type": "string"}},
#           "required": ["city"]
#         }
#       }
#     },
#     {
#       "type": "function",
#       "function": {
#         "name": "save_report",
#         "description": "Save a finished weather report to a file. Get the weather first.",
#         "parameters": {
#           "type": "object",
#           "properties": {"text": {"type": "string"}},
#           "required": ["text"]
#         }
#       }
#     }
#   ]
# }
# The code inside our functions is never sent. The LLM only sees the name, description and parameters.
# The LLM replies: call get_weather with {"city": "Pune"}
#
# CALL 2: everything from call 1 again, plus these two messages
#     {"role": "assistant", "content": null, "tool_calls": [{"id": "call_1", "type": "function",
#         "function": {"name": "get_weather", "arguments": "{\"city\": \"Pune\"}"}}]}
#     {"role": "tool", "tool_call_id": "call_1", "content": "Pune: 27.9 C, rain 0.0 mm, wind 5.2 km/h"}
# The LLM replies: call save_report with the report text
#
# CALL 3: everything from call 2 again, plus these two messages
#     {"role": "assistant", "content": null, "tool_calls": [{"id": "call_2", "type": "function",
#         "function": {"name": "save_report", "arguments": "{\"text\": \"Current weather in Pune: ...\"}"}}]}
#     {"role": "tool", "tool_call_id": "call_2", "content": "Saved to weather_report.md"}
# The LLM replies with the final answer and no tool call, so the loop stops.
#
# The LLM remembers nothing between calls, so the prompt grows: 170 -> 219 -> 274 tokens in this run.
