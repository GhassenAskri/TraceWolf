"""Read the conversations saved by tau2-bench, and print them.

    python conversations.py RESULTS.json              list the conversations
    python conversations.py RESULTS.json 12           print conversation 12 of the list
    python conversations.py RESULTS.json 12 --rules   print the agent's rules first
"""

import argparse
import json
from pathlib import Path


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
