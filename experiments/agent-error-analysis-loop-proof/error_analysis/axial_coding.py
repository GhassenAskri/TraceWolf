"""Axial coding: put similar notes together, and give each group a name. Each group is one issue.

    python -m error_analysis.axial_coding

It reads the notes of results/open_coding.jsonl and saves the issues in results/issues.json.
"""

import json
import os
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
from dotenv import load_dotenv
from openai import OpenAI
from pydantic import BaseModel, Field
from sklearn.cluster import HDBSCAN

ROOT = Path(__file__).parent.parent
NOTES = ROOT / "results" / "open_coding.jsonl"
ISSUES = ROOT / "results" / "issues.json"
MODEL = "gpt-6.2-sol"
EMBEDDING_MODEL = "text-embedding-3-large"
SMALLEST_GROUP = 5
NOTES_TO_NAME_AN_ISSUE = 15

SUMMARIZE = """\
You receive a note about something an AI agent did wrong, and what it should have done instead.
Summarize in one short, general sentence what the agent should have done. Start with a verb. Leave out \
the details of the conversation: names, dates, places, prices and products.

Example
Note: Answered directly that there is no Transavia flight at 10 am. It should have searched other flights \
and proposed them.
Summary: Propose alternatives when the request can't be met.
"""

NAME = """\
You receive notes about an AI agent. They were put together because they describe the same problem. \
Write a name and a description for this problem, for the team that will fix the agent.
- name: at most 8 words. It says what the agent does wrong.
- description: one or two sentences. They say what the agent does and what it should do.
Use only what the notes say. If they describe different problems, name the one that most of them share.
"""


class Summary(BaseModel):
    summary: str


class IssueName(BaseModel):
    name: str = Field(description="At most 8 words")
    description: str = Field(description="One or two sentences")


def ask(client, instructions, text, answer_format):
    """Ask the LLM one question and return its answer in the given format."""
    response = client.responses.parse(
        model=MODEL, instructions=instructions, input=text, text_format=answer_format
    )
    if response.status != "completed" or response.output_parsed is None:
        raise ValueError(f"the LLM gave no complete answer (status: {response.status})")
    return response.output_parsed


def summarize(client, notes):
    """Step 1. Summarize what the agent should have done in each note."""
    with ThreadPoolExecutor(max_workers=5) as pool:
        answers = pool.map(lambda note: ask(client, SUMMARIZE, note["text"], Summary), notes)
        return [answer.summary for answer in answers]


def embed(client, summaries):
    """Step 2. Turn each summary into a vector of length 1. Similar summaries get close vectors."""
    response = client.embeddings.create(model=EMBEDDING_MODEL, input=summaries)
    vectors = np.array([item.embedding for item in response.data])
    return vectors / np.linalg.norm(vectors, axis=1, keepdims=True)


def group(vectors):
    """Step 3. Group the close vectors. Return the positions of the notes of each group, and of those left alone."""
    if len(vectors) < SMALLEST_GROUP:
        return [], list(range(len(vectors)))
    labels = HDBSCAN(min_cluster_size=SMALLEST_GROUP, copy=True).fit_predict(vectors)
    groups = []
    for label in range(labels.max() + 1):
        members = np.flatnonzero(labels == label)
        center = vectors[members].mean(axis=0)
        closest_first = np.argsort(-(vectors[members] @ center), kind="stable")
        groups.append(members[closest_first].tolist())
    return groups, np.flatnonzero(labels == -1).tolist()


def name_issue(client, notes):
    """Step 4. Name a group with its most typical notes, which come first."""
    text = "\n".join(f"- {note['text']}" for note in notes[:NOTES_TO_NAME_AN_ISSUE])
    return ask(client, NAME, text, IssueName)


def find_issues(client, notes):
    """Do the 4 steps. Return the issues, the most frequent first, and the notes left alone."""
    summaries = summarize(client, notes)
    groups, alone = group(embed(client, summaries)) if notes else ([], [])
    notes = [{**note, "summary": summary} for note, summary in zip(notes, summaries)]

    issues = []
    for positions in groups:
        members = [notes[position] for position in positions]
        named = name_issue(client, members)
        issues.append(
            {
                "name": named.name,
                "description": named.description,
                "conversations": len({note["trace_id"] for note in members}),
                "notes": members,
            }
        )
    issues.sort(key=lambda issue: -issue["conversations"])
    issues = [{"id": f"I-{number}", **issue} for number, issue in enumerate(issues, start=1)]
    return issues, [notes[position] for position in alone]


def main():
    load_dotenv(ROOT / ".env")
    if not os.environ.get("OPENAI_API_KEY"):
        sys.exit("OPENAI_API_KEY is missing. Copy .env.example to .env and write your key in it.")
    if not NOTES.exists():
        sys.exit("There are no notes yet. Run first: python -m error_analysis.open_coding")

    lines = NOTES.read_text(encoding="utf-8").splitlines()
    notes = [note for line in lines for note in json.loads(line)["notes"]]
    issues, alone = find_issues(OpenAI(), notes)
    ISSUES.write_text(
        json.dumps({"issues": issues, "notes_left_alone": alone}, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    for issue in issues:
        print(f"{issue['id']}  {issue['name']}  ({issue['conversations']} conversations)")
    print(f"{len(notes)} notes, {len(issues)} issues, {len(alone)} notes left alone")


if __name__ == "__main__":
    main()
