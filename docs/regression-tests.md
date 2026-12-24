# Regression tests and verification


**Regression tests and verification turn each kept issue into scenarios, execute them on the developer's new agent version without touching production, and show which mistakes are fixed.**

```mermaid
flowchart LR
    IS(["Kept issue<br/>(Issue review)"]) --> TC["Scenarios (1)"]
    TC --> RP["Execution (2)"]
    RP --> CK["Assertion (3)"]
```

## 1. Scenarios

A scenario is the situation just before a mistake: what the agent read at that moment, including the tool answers it had received. An issue's notes are grouped by situation, and one scenario is kept per kind of situation: a fix can work in some situations and not in others.

```
Scenarios = [Scenario]   // one list per issue, one scenario per kind of situation
```

```jsonc
// Scenario
{
  "id": string,
  "issue_id": string,
  "note_id": string,              // the original mistake
  "messages": [Message]           // what the agent read just before the mistake
}
```

TraceWolf writes the scenarios from the issue's notes. The scenario references the note (`note_id`), which carries the `trace_id` and `span_id` needed to rebuild the context: TraceWolf retrieves the trace through `trace_id`, then cuts the `messages` just before the faulty span (`span_id`). The erroneous span itself is not included — the scenario freezes the decision point so that the fixed agent can replay that decision and be judged on it.

**One issue produces N scenarios.** An Issue contains several Notes, each from a different trace. The LLMJ groups them by *kind of situation* and keeps one representative per group; one Scenario is generated per representative. An Issue therefore produces **N Scenarios**, where N is the number of distinct situations (N ≤ number of Notes).

Scenarios are stored in a **long-term store (LTM)** as JSON files (one file per scenario), versioned with the project. Unlike raw traces, scenarios are kept indefinitely: they are the regression assets.

Only issues kept in **[Issue review](issue-review.md)** become scenarios: a scenario built from a wrong issue would push the developer to fix behavior that was correct. A new issue waits until the team has read its typical notes, and a dismissed issue never becomes scenarios. Once an issue is kept, notes that join it later can add scenarios without another review.

## 2. Execution

The developer changes the agent (its prompt, its code or its model) and runs the scenarios, on their computer or in their CI, with one command. The command reads the scenarios from the LTM (not from raw traces). Each scenario is given to the fixed agent, which answers the scenario's last user message; that answer goes to the assertion.

```mermaid
flowchart LR
    SC(["Scenarios (1)"]) --> BL["Old agent<br/>runs on each scenario"]
    BL -- "makes the mistake again" --> RUN["Fixed agent<br/>runs on each scenario"]
    BL -- "never makes it" --> DR(["Scenario not used"])
    RUN --> OUT["Answer<br/>tool calls + reply"]
    OUT --> AS(["Assertion (3)"])
```

**The old agent runs first.** Before the fix is tested, the old agent runs on each scenario. It must make the original mistake again in at least one run. If it never does, the scenario is not used, because it can't show that the fix changed anything.

**Each scenario runs several times.** An LLM can answer differently each time, so one good answer can be luck. The number of runs is a setting: 5 by default, and more for serious mistakes, such as a wrong refund or booking. The old agent and the fixed agent run the same number of times.

## 3. Assertion

The LLMJ (the LLM judge of **[Error analysis](error-analysis.md#1-open-coding)**) compares the fix with the original mistake: *did the new agent make the same mistake?*

```
TestResult = "fixed" | "not_fixed" | "new_behavior"
```

The LLMJ checks each run, then gives one result for the whole scenario:

| Result | Definition |
|---|---|
| **fixed** | No run makes the mistake, and no run does something new that looks wrong |
| **not_fixed** | At least one run makes the same mistake again |
| **new_behavior** | No run makes the same mistake, but at least one does something new that looks wrong, e.g. a different mistake, to be checked by the developer |

Previous: [Issue review](issue-review.md)
