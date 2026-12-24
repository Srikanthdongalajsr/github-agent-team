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

# Every step the agent took, in order
for message in result["messages"]:
    for call in getattr(message, "tool_calls", []):
        print("Act:   ", call["name"], call["args"])
    if message.type == "tool":
        print("Look:  ", message.content)
print("Answer:", result["messages"][-1].content)
