"""Read the conversations saved by tau2-bench, and print them.

    python -m error_analysis.conversations RESULTS.json              list the conversations
    python -m error_analysis.conversations RESULTS.json 12           print conversation 12 of the list
    python -m error_analysis.conversations RESULTS.json 12 --rules   print the agent's rules first
"""

import argparse
import json
import urllib.request
from pathlib import Path

TAU2_COMMIT = "9daa383b5fe51615248e320759c86a9e100ba5fa"
RESULTS_URL = f"https://raw.githubusercontent.com/sierra-research/tau2-bench/{TAU2_COMMIT}/data/tau2/results/final"
DATA = Path(__file__).parent.parent / "data"

# The airline conversations that come with tau2-bench: 200 for each of the 4 agents.
SAVED = {
    "claude-3-7-sonnet": "claude-3-7-sonnet-20250219_airline_default_gpt-4.1-2025-04-14_4trials.json",
    "gpt-4.1": "gpt-4.1-2025-04-14_airline_default_gpt-4.1-2025-04-14_4trials.json",
    "gpt-4.1-mini": "gpt-4.1-mini-2025-04-14_airline_base_gpt-4.1-2025-04-14_4trials.json",
    "o4-mini": "o4-mini-2025-04-16_airline_default_gpt-4.1-2025-04-14_4trials.json",
}


def download(agent):
    """Download the saved conversations of an agent, once, and return the path of the file."""
    path = DATA / SAVED[agent]
    if not path.exists():
        DATA.mkdir(exist_ok=True)
        partial = path.with_suffix(".partial")
        urllib.request.urlretrieve(f"{RESULTS_URL}/{SAVED[agent]}", partial)
        partial.replace(path)
    return path


def load(path):
    """Return the agent's rules and the list of conversations of a results file."""
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    return data["info"]["environment_info"]["policy"], data["simulations"]


def steps(conversation):
    """Split a conversation into numbered steps.

    Each step is one user message, assistant message, tool call or tool result. An assistant
    message that also calls a tool gives two steps.
    """
    result = []

    def add(kind, text):
        result.append({"step": len(result), "kind": kind, "text": text})

    for message in conversation["messages"]:
        role = message["role"]
        if role == "tool":
            add("tool result", message.get("content") or "")
            continue
        if message.get("content"):
            add(role, message["content"])
        for call in message.get("tool_calls") or []:
            arguments = ", ".join(
                f"{name}={json.dumps(value, ensure_ascii=False)}"
                for name, value in call["arguments"].items()
            )
            add("tool call", f"{call['name']}({arguments})")
    return result


def main():
    parser = argparse.ArgumentParser(description="Read the conversations saved by tau2-bench.")
    parser.add_argument("results", help="results file written by tau2-bench")
    parser.add_argument("number", nargs="?", type=int, help="conversation to print")
    parser.add_argument("--rules", action="store_true", help="print the agent's rules first")
    args = parser.parse_args()

    rules, conversations = load(args.results)
    if args.rules:
        print(rules, end="\n\n")
    if args.number is None:
        for number, conversation in enumerate(conversations):
            print(f"{number:>4}  task {conversation['task_id']}  {len(steps(conversation))} steps")
        return
    if not 0 <= args.number < len(conversations):
        parser.error(f"choose a conversation between 0 and {len(conversations) - 1}")
    for step in steps(conversations[args.number]):
        print(f"{step['step']:>3} [{step['kind']}] {step['text']}\n")


if __name__ == "__main__":
    main()
