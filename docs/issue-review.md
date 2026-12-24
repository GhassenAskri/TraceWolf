# Issue review

Issue review checks the whole issues that **[Mistake detection and clustering](mistake-detection-and-clustering.md)** produces, and only the issues it keeps become scenarios in **[Regression tests and verification](regression-tests.md#1-scenarios)**. Single notes are checked separately, in **[Judge tuning](judge-tuning.md#2-judge-review)**.

A new issue can be made of wrong notes: for example, 40 notes say "the agent searched before asking the shoe size", but the rules don't require asking first. So after each run, the team reads the 5 most typical notes of each new issue. Like any human answer, modified and rejected notes become examples for the LLMJ ([Judge tuning](judge-tuning.md#3-examples)).

**Actions.** While reviewing an issue, the team can:

| Action | When | Result |
|---|---|---|
| **Keep** the issue | Its notes describe a real mistake | It becomes scenarios |
| **Dismiss** the issue | None of its notes is a real mistake | It never becomes scenarios |
| **Rename** the issue | Its name is unclear | The LLM never rewrites the new name |
| **Modify** a note | The mistake is real, but the note describes it badly | The note keeps its place, with the new text |
| **Reject** a note | The agent's behavior was correct | The note leaves the issue |

```mermaid
flowchart LR
    A["Issue review<br/>5 typical notes"] --> Q{"Are they real<br/>mistakes?"}
    Q -- "all" --> K(["Issue kept"])
    K -. "name unclear" .-> RN(["Renamed by the team"])
    Q -- "yes, but a note<br/>is badly written" --> M(["Note modified"])
    M --> K
    Q -- "only some" --> S(["Wrong notes are rejected<br/>and leave the issue"])
    S --> K
    Q -- "none" --> D(["Issue dismissed"])
    K --> SC(["Scenarios"])
```

**Modifying a note.** The team rewrites the note's text: what the agent did, or what it should have done. For example, "It should have apologized" becomes "It should have searched other flights and proposed them". The note keeps its `id` and stays in its issue for now; the next clustering run groups it by its new text, so it can move to another issue. The old and new texts become a `corrected` example for the LLMJ ([Judge tuning](judge-tuning.md#3-examples)).

**Renaming.** If the notes are right but the LLM's name is unclear, the team renames the issue. This sets `named_by_user` to true, so LLM renaming ([Mistake detection and clustering](mistake-detection-and-clustering.md#32-llm-naming-and-renaming)) never rewrites it, and adds a `renamed` event to its history. The team can also rename any issue at any time.

**Dismissed issues.** The team can dismiss any issue as *not a mistake*. Its conversations leave the counts, its notes are rejected and become examples for the LLMJ, and new notes that join it are hidden. It keeps its ID, so the next matching recognises it instead of creating it again.

Previous: [Mistake detection and clustering](mistake-detection-and-clustering.md) Next: [Regression tests and verification](regression-tests.md)
