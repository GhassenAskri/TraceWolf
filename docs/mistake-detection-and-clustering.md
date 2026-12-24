# Mistake detection and clustering


Mistake detection and clustering is an automated version of the error analysis experts do by hand, in three phases. It reads the conversations collected by **[Trace ingestion](trace-ingestion.md)**, writes a note on each agent response or tool call that is not correct, groups the notes into **issues**, and tracks those issues over time. **[Issue review](issue-review.md)** then keeps or dismisses each new issue, and **[Regression tests and verification](regression-tests.md)** turns the kept ones into tests. The LLMJ it uses is checked and made better by **[Judge tuning](judge-tuning.md)**.

A mistake is judged only from what the agent did, never from whether the user bought.

```mermaid
flowchart LR
    R["Conversations<br/>+ Agent rules"] --> O["1 · Open coding"] --> A["2 · Axial coding"] --> T["3 · Refinement"] --> I["Issues"] --> H(["Issue review"])
```

## 1. Open coding

In open coding, an **LLMJ** (LLM as a judge) reads the complete trace and writes a **note** on each agent response or tool call that is not correct. The note says what the agent did and what it should have done instead. There is no status to choose: a span either gets a note or it doesn't.

```mermaid
flowchart LR
    IN["Full conversation<br/>+ agent rules"] --> L["LLMJ<br/>reads full trace,<br/>notes what is not correct"]
    L --> N["Notes"]
    N --> AX(["Axial coding (2)"])
    N -.-> JT(["Judge tuning"])
    JT -. "examples, read before writing" .-> L
```

**What is checked.** Only what the agent did: its responses and its tool calls. The full trace is read so that each span is checked in context.

| Span | Checked? |
|---|---|
| Assistant response | Yes |
| Tool call | Yes: the choice of tool and its arguments |
| User message | No, read as context |
| Tool result | No, but the agent's responses are compared with it |

**When a note is written.** The LLMJ compares the span with three things:

| Compared with | Question |
|---|---|
| Agent rules | Did the agent break a rule? |
| User's request | Did the agent do what the user asked? |
| Tool results | Does what the agent said match what its tools returned? |

Then it asks: *what should the agent have done instead?* If it can name something concrete, it writes the note. If it can't, it writes nothing. Correct behavior never gets a note.

**Example: a broken rule.**

```
Agent rule:   Always propose ways to solve the user's problem.

[user]        I want to book a flight at 10 am with Transavia.
[assistant]   No, we don't have flights at 10 am with Transavia.
```

The user message gets no note. The assistant response gets this one:

> Answered directly that there is no Transavia flight at 10 am. It should have searched other flights and proposed them.

**Example: a response that doesn't match the tool result.**

```
[user]         Is there a Transavia flight at 10 am?
[tool call]    search_flights(airline: "Transavia", time: "10:00")
[tool result]  1 flight found: 10:05, €89
[assistant]    Sorry, there are no flights around 10 am.
```

The tool result gets no note, even when its data is wrong: that is a problem with the tool, not with the agent. The assistant response gets this one:

> Said there are no flights around 10 am, but the search returned one at 10:05 for €89. It should have proposed that flight.

Each note contains an **id**, the **trace** it came from, the **span** it is about and its **text**:

```jsonc
// Note
{
  "id": string,
  "trace_id": string,   // the trace (session) this span belongs to
  "span_id": string,    // an assistant response or a tool call
  "text": string        // what the agent did and what it should have done
}
```

**When it runs.** Open coding is asynchronous and post-hoc: it runs on a **scheduled batch** (e.g. every hour), reading the traces written since the last scan through a persistent **cursor** (`scan_state.last_scanned_at`). It is idempotent — Notes are deduplicated by `id` — so a failed batch is simply re-read on the next run.

**Judge tuning.** Judge tuning provides corrected examples (human-verified notes) that the LLMJ reads before writing, to make its notes more accurate.

## 2. Axial coding

Axial coding groups similar notes into **clusters**: each cluster is one kind of mistake the agent makes. It receives every note from open coding ([1](#1-open-coding)), except those a human rejected in [Issue review](issue-review.md) or [Judge tuning](judge-tuning.md). Clusters have no name yet: refinement names them ([3](#3-refinement)).

Notes are grouped by **what the agent should have done**, not by the subject of the conversation. Two notes about different subjects can then describe the same mistake.

```mermaid
flowchart LR
    N["Notes"] --> E["LLM writes the<br/>expected behavior"]
    E --> V["Expected behavior<br/>turned into a vector"]
    V --> G["Close vectors<br/>grouped (HDBSCAN)"]
    G --> C(["Clusters"])
    G --> EM(["Unclustered notes"])
```

**Expected behavior.** An LLM rewrites each note as one short, general sentence that keeps what the agent should have done and drops the details of the conversation (names, dates, products):

| Note | Expected behavior |
|---|---|
| Answered directly that there is no Transavia flight at 10 am. It should have searched other flights and proposed them. | Propose alternatives when the request can't be met |
| Said the hotel is full. It should have proposed another hotel nearby. | Propose alternatives when the request can't be met |
| Searched flights for 12 May when the user asked for 21 May. It should have used the user's date. | Use the values the user gave |

The first two notes end up in the same cluster, although one is about flights and the other about hotels.

**Algorithm.** Each expected behavior is turned into a vector, and **HDBSCAN** groups close vectors, with at least 5 notes per cluster. It finds the number of clusters on its own, and leaves isolated notes out as unclustered instead of forcing them in.

**Periodic run.** Clustering runs again periodically (e.g. weekly, or once a new agent version has enough notes). Refinement then matches the new clusters to the existing issues ([3.1](#31-hungarian-matching)).

**Unclustered notes.**

1. HDBSCAN marks notes with no close neighbours as unclustered.
2. At each clustering run, they're clustered again together with all the other notes.
3. Once 5 similar notes have gathered, they form a new cluster, which is a new kind of mistake.
4. A note still alone after a while (e.g. 4 weeks) leaves the list. It stays in the database; it just stops being shown.

## 3. Refinement

Refinement turns **clusters** into **issues**. An issue is a cluster with an ID, a name, a description and a history: it is what the team reads and fixes.

```jsonc
// Issue
{
  "id": string,
  "name": string,
  "description": string,
  "note_ids": [string],                            // ids of the notes of its cluster
  "named_by_user": boolean,                        // true: the name is never rewritten
  "dismissed": boolean,                            // true: marked not a mistake
  "history": [Event]                               // what happened to the issue, in date order
}
```

```
EventName = "created" | "renamed" | "notes_removed" | "split" | "merged" | "dismissed" | "no_longer_seen"
```

```jsonc
// Event
{
  "date": string,
  "name": EventName,
  "description": string   // e.g. "split from I-1", "renamed by user: Budget filter bug"
}
```

```mermaid
flowchart LR
    C(["Recomputed clusters"]) --> M["Hungarian matching"]
    I(["Existing issues"]) --> M
    M -- "matched" --> K["Same issue"]
    K -- "notes changed" --> RN["LLM renaming"]
    K -- "notes removed" --> NR["notes_removed event"]
    M -- "split" --> SP["split event → new issue"]
    M -- "not matched" --> L["LLM naming"]
    L --> NW["New issue"]
    NW --> R(["Issue review"])
```

**Counting.** An issue counts **conversations**, not notes. Notes a human rejected don't count. Three notes from the same conversation count once. Counting conversations rather than notes avoids an issue being inflated by multiple notes from the same session (e.g. a mistake that spans several turns).

### 3.1 Hungarian matching

Each periodic run of axial coding recomputes the clusters from scratch ([2](#2-axial-coding)): these **recomputed clusters** have no identity yet. Hungarian matching pairs each recomputed cluster with the existing issue it shares the most notes with, at most one cluster per issue. A matched cluster keeps the issue's ID and history; a cluster with no match becomes a new issue. An issue that splits or merges is renamed ([3.2](#32-llm-naming-and-renaming)).

More on the algorithm: [Hungarian algorithm](https://en.wikipedia.org/wiki/Hungarian_algorithm) (Wikipedia), and its SciPy implementation, [`linear_sum_assignment`](https://docs.scipy.org/doc/scipy/reference/generated/scipy.optimize.linear_sum_assignment.html).

### 3.2 LLM naming and renaming

An LLM reads up to 15 notes of an issue and writes its name and description.

- **Naming:** a new issue gets its name when it is created.
- **Renaming:** an existing issue is renamed when its notes change:
  - **split:** it lost part of its notes to a new issue, so its name may be too broad;
  - **merge:** it absorbed another issue, so its name must cover both;
  - **periodic** (e.g. every two weeks): even without a split or a merge, new notes join and old ones leave, so the name can drift away from what the notes now say.

A name a user wrote is never rewritten.

**From notes to scenarios.** The kept issues and their notes are what **[Regression tests and verification](regression-tests.md)** turns into scenarios: for each note, the trace is retrieved through `trace_id`, and the messages are cut just before the faulty span (`span_id`).


Previous: [Trace ingestion](trace-ingestion.md). Next: [Issue review](issue-review.md).
