# Prove the loop

A small experiment that checks whether the method in the [design paper](../../docs/trace-wolf-design-paper.md) works. The plan is in [epic #13](https://github.com/GhassenAskri/TraceWolf/issues/13).

## The test agent

We use the airline agent of [tau2-bench](https://github.com/sierra-research/tau2-bench) (MIT license). It has rules, tools and a fake database, and another LLM plays the customer. Nothing real is booked.

| | Used here |
|---|---|
| tau2-bench version | commit `9daa383b5fe51615248e320759c86a9e100ba5fa` (18 Dec 2026) |
| LLM of the agent | `gpt-4.1-2025-04-14` |
| LLM of the customer | `gpt-4.1-2025-04-14` |

Both LLMs are the defaults of tau2-bench.

## Install

You need Python 3.12 or 3.13 and [uv](https://docs.astral.sh/uv/). Install tau2-bench **next to** this repository, not inside it. It takes about 1 GB.

```bash
git clone https://github.com/sierra-research/tau2-bench
cd tau2-bench
git checkout 9daa383b5fe51615248e320759c86a9e100ba5fa
uv sync
```

## Read a conversation

tau2-bench comes with 800 saved airline conversations, so you can start without an API key. From this folder:

```bash
RESULTS=../../../tau2-bench/data/tau2/results/final/gpt-4.1-2025-04-14_airline_default_gpt-4.1-2025-04-14_4trials.json

python3 conversations.py $RESULTS             # list the conversations
python3 conversations.py $RESULTS 3           # print conversation 3
python3 conversations.py $RESULTS 3 --rules   # print the agent's rules first
```

Each line is a numbered step: `user`, `assistant`, `tool call` or `tool result`.

## Create new conversations

This calls the LLMs, so it needs an API key and costs money. In the tau2-bench folder, copy `.env.example` to `.env` and write your key in it. Never commit this file.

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
