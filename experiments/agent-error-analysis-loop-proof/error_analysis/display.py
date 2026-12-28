"""Show conversations and results in the notebook."""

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


def show(conversation, first=0, last=None):
    """Print the steps of a conversation, from `first` to `last`. Tool results are shortened, because they are long."""
    for step in steps(conversation)[first:None if last is None else last + 1]:
        text = step["text"]
        if step["kind"] == "tool result" and len(text) > 100:
            text = text[:100] + "..."
        print(f"Step {step['step']} [{step['kind']}]\n{text}\n")
