# Mistake detection and clustering


Mistake detection and clustering is an automated version of the error analysis experts do by hand, in three phases. It reads the conversations collected by **[Trace ingestion](trace-ingestion.md)**, writes a note describing each agent response and tool call, groups the notes into **issues**, and tracks those issues over time. **[Issue review](issue-review.md)** then keeps or dismisses each new issue, and **[Regression tests and verification](regression-tests.md)** turns the kept ones into tests. The LLMJ it uses is checked and made better by **[Judge tuning](judge-tuning.md)**.

A mistake is judged only from what the agent did, never from whether the user bought.

```mermaid
flowchart LR
    R["Conversations<br/>+ Agent rules"] --> O["1 · Open coding"] --> A["2 · Axial coding"] --> T["3 · Refinement"] --> I["Issues"] --> H(["Issue review"])
```

## 1. Open coding

In open coding, an **LLMJ** (LLM as a judge) reads the complete trace and writes one **note** on each agent response and each tool call. The note describes what the agent did, given the user's request and the agent rules. It doesn't say whether that was a mistake: this is hard to decide from a single span, so a human decides later, on groups of similar notes ([Issue review](issue-review.md)).

```mermaid
flowchart LR
    IN["Full conversation<br/>+ agent rules"] --> L["LLMJ<br/>reads full trace,<br/>notes what the agent did"]
    L --> N["Notes"]
    N --> AX(["Axial coding (2)"])
    N -.-> JT(["Judge tuning"])
    JT -. "examples, read before writing" .-> L
```

**What gets a note.** Only what the agent did: its responses and its tool calls. The full trace is read so that each note is written in context.

| Span | Note? |
|---|---|
| Assistant response | Yes |
| Tool call | Yes: the choice of tool and its arguments |
| User message | No, read as context |
| Tool result | No, read as context |

**What a note says.** What the agent did and, when the user's request or the agent rules call for something it left out, what it did not do. It states facts from the trace, without words such as "mistake", "wrong" or "correct".

**Example.**

```
Agent rule:   Always propose ways to solve the user's problem.

[user]        I want to book a flight at 10 am with Transavia.
[assistant]   No, we don't have flights at 10 am with Transavia.
```

The user message gets no note. The assistant response gets this one:

> Said there is no Transavia flight at 10 am. Did not search other airlines or propose another solution.

Each note contains an **id**, the **trace** it came from, the **span** it describes and its **text**:

```jsonc
// Note
{
  "id": string,
  "trace_id": string,   // the trace (session) this span belongs to
  "span_id": string,    // an assistant response or a tool call
  "text": string        // what the agent did, in plain English
}
```

**When it runs.** Open coding is asynchronous and post-hoc: it runs on a **scheduled batch** (e.g. every hour), reading the traces written since the last scan through a persistent **cursor** (`scan_state.last_scanned_at`). It is idempotent — Notes are deduplicated by `id` — so a failed batch is simply re-read on the next run.

**Judge tuning.** Judge tuning provides corrected examples (human-verified notes) that the LLMJ reads before writing, to make its notes more accurate.

## 2. Axial coding

Axial coding groups similar notes into **clusters**: each cluster is one kind of mistake the agent makes. It receives the notes whose final status is `mistake` or `uncertain_mistake` ([1](#1-open-coding)) and compares their evidence only, so notes that describe the same mistake end up together, whatever the conversation. Clusters have no name yet: refinement names them ([3](#3-refinement)).

```mermaid
flowchart LR
    N["Notes<br/>mistake or uncertain_mistake"] --> V["Evidence<br/>turned into a vector"]
    V --> G["Close vectors<br/>grouped (HDBSCAN)"]
    G --> C(["Clusters"])
    G --> EM(["Unclustered notes"])
```

**Algorithm.** Each note's evidence is turned into a vector, and **HDBSCAN** groups close vectors, with at least 5 notes per cluster. It finds the number of clusters on its own, and leaves isolated notes out as unclustered instead of forcing them in.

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

**Counting.** An issue counts **conversations**, not notes, and only notes whose final status is `mistake` or `uncertain_mistake` ([1](#1-open-coding)). Three notes from the same conversation count once. Counting conversations rather than notes avoids an issue being inflated by multiple notes from the same session (e.g. a mistake that spans several turns).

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
