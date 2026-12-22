# Trace ingestion

The customer adds the **TraceWolf SDK** to their agent app. 
Trace ingestion collects the **conversations**, as traces and spans: everything the agent did, turn by turn, with every LLM call and every tool call in full.

```mermaid
flowchart LR
    A["Agent app<br/>+ TraceWolf SDK"] -- "conversations<br/>(traces and spans)" --> API["TraceWolf backend"]
```

Every turn of the agent is traced as it happens. A **turn** is one
question response with the agent: it reads its accumulated context and produces
either a text reply or a tool call (possibly both). A **trace** is the
complete record of one session, it contains all the turns of that
session.

Traces are written continuously to a **short-term store (STM)**. The
STM is a queryable database with a time-to-live (TTL). Raw traces are not kept forever

Each trace carries a `trace_id`, a `timestamp`, a `session_id`, and
the ordered list of `messages` (system, user, assistant, tool_call, tool_result) that make up the session.

```jsonc
Trace {
  "trace_id":  string,
  "timestamp": datetime,
  "session_id": string,
  "messages":  [Message]
}
```

Ingestion never stops while the agent is running. It is decoupled from
analysis: if the mistake detection and clustering worker is slow or down, traces keep accumulating in
the STM and are picked up by the next execution of the worker.

Next: [Mistake Detection and clustering](https://github.com/GhassenAskri/TraceWolf/blob/main/docs/mistake-detection-and-clustering.md)
