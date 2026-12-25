"""Show conversations and results in the notebook."""

import json

from error_analysis.conversations import steps


def success_table(agents):
    """Return a Markdown table: how many conversations of each agent succeeded or failed."""
    rows = ["| Agent | Conversations | Succeeded | Failed |", "|---|---|---|---|"]
    for agent, (_, conversations) in agents.items():
        total = len(conversations)
        succeeded = sum(c["reward_info"]["reward"] == 1 for c in conversations)
        failed = total - succeeded
        rows.append(f"| {agent} | {total} | {succeeded} | {failed} ({failed / total:.0%}) |")
    return "\n".join(rows)


def section(rules, title):
    """Return one section of the agent's rules, for example "Cancel flight"."""
    return rules.split(f"## {title}\n", 1)[1].split("\n## ", 1)[0].strip()


def show(conversation, last=None):
    """Print a conversation step by step. Tool results are shortened, because they are long."""
    for step in steps(conversation)[:last]:
        text = step["text"]
        if step["kind"] == "tool result" and len(text) > 100:
            text = text[:100] + "..."
        print(f"Step {step['step']} [{step['kind']}]\n{text}\n")


def booking_table(conversation, step):
    """Return a Markdown table with the main facts of the booking found at this step."""
    booking = json.loads(steps(conversation)[step]["text"])
    return "\n".join(
        [
            "| Booking | |",
            "|---|---|",
            f"| Created on | {booking['created_at'][:10]} |",
            f"| Class | {booking['cabin'].replace('_', ' ')} |",
            f"| Travel insurance | {booking['insurance']} |",
        ]
    )
