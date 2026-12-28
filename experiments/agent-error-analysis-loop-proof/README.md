# Agent Error Analysis Loop Proof

A small experiment that checks whether the method in the [design paper](../../docs/trace-wolf-design-paper.md) works. The plan is in [epic #13](https://github.com/GhassenAskri/TraceWolf/issues/13).

**To read the experiment, open [agent_error_analysis_loop_proof.ipynb](agent_error_analysis_loop_proof.ipynb).** GitHub shows it with its results. The Python files in `error_analysis/` do the work, and the notebook calls them.

## Run the notebook

You need Python 3.12 or 3.13. No API key is needed: the notebook downloads the saved conversations the first time (about 37 MB).

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
jupyter notebook agent_error_analysis_loop_proof.ipynb
```

## The test agent

We use the airline agent of [tau2-bench](https://github.com/sierra-research/tau2-bench) (MIT license). It has rules, tools and a fake database, and another LLM plays the customer. Nothing real is booked.

| | Used here |
|---|---|
| tau2-bench version | commit `9daa383b5fe51615248e320759c86a9e100ba5fa` (18 Dec 2026) |
| LLM of the agent | `gpt-4.1-2025-04-14` |
| LLM of the customer | `gpt-4.1-2025-04-14` |

Both LLMs are the defaults of tau2-bench.

## Read a conversation in the terminal

After running the notebook once, the conversations are in `data/`:

```bash
RESULTS=data/gpt-4.1-2025-04-14_airline_default_gpt-4.1-2025-04-14_4trials.json

python3 -m error_analysis.conversations $RESULTS             # list the conversations
python3 -m error_analysis.conversations $RESULTS 3           # print conversation 3
python3 -m error_analysis.conversations $RESULTS 3 --rules   # print the agent's rules first
```

## Write notes with the judge (open coding)

The judge is an LLM that reads a conversation with the agent's rules, and writes a note on each agent step that is not correct. It never sees the score of the conversation. It uses `gpt-6.2-sol` from OpenAI, so it needs an API key and costs money.

```bash
cp .env.example .env                                # then write your key in .env
python3 -m error_analysis.open_coding --limit 1     # try it on one conversation
python3 -m error_analysis.open_coding               # judge the 20 conversations of the first check
```

The notes are saved in `results/open_coding.jsonl`. If a conversation fails, run the same command again: only that one is retried.

## Group the notes into issues (axial coding)

```bash
python3 -m error_analysis.axial_coding
```

It needs the notes of the step above, and the same API key. It works in 4 steps:

1. An LLM summarizes what the agent should have done in each note.
2. An embedding model turns each summary into a vector, so similar summaries are close.
3. HDBSCAN groups the close vectors, with at least 5 notes per group. A note that is like no other is left alone.
4. An LLM gives each group a name. Each group is one issue.

The issues are saved in `results/issues.json`, the most frequent first. In each issue, the most typical notes come first.

## Create new conversations

Only this part needs tau2-bench itself. You need [uv](https://docs.astral.sh/uv/) and about 1 GB of disk. Install it **next to** this repository, not inside it:

```bash
git clone https://github.com/sierra-research/tau2-bench
cd tau2-bench
git checkout 9daa383b5fe51615248e320759c86a9e100ba5fa
uv sync
```

Creating conversations calls the LLMs, so it needs an API key and costs money. Copy `.env.example` to `.env` and write your key in it. Never commit this file.

```bash
uv run tau2 run --domain airline \
  --agent-llm gpt-4.1-2025-04-14 --user-llm gpt-4.1-2025-04-14 \
  --num-trials 1 --num-tasks 3 --save-to first-run
```

The conversations are saved in `data/simulations/first-run/results.json`. Read them with `conversations.py`, as above.

## Test

```bash
python3 -m unittest
```
