# Judge tuning

Runs beside the loop and serves [Mistake detection and clustering](mistake-detection-and-clustering.md) and [Regression tests and verification](regression-tests.md).

Judge tuning checks the LLMJ and makes it better. The same LLMJ writes the notes in **[Mistake detection and clustering](mistake-detection-and-clustering.md)** and decides the test results in **[Regression tests and verification](regression-tests.md#3-assertion)**, so both depend on it. It runs beside the loop and never blocks it: a note no human checked is kept as the LLMJ wrote it.

```mermaid
flowchart LR
    N(["Notes<br/>(Mistake detection<br/>and clustering)"]) --> S["Sampling (1)"]
    S --> H["Judge review (2)"]
    H -- "rejected or<br/>added notes" --> AX(["Axial coding<br/>(Mistake detection<br/>and clustering)"])
    H -- "corrections" --> EX(["Examples (3)"])
    H --> SC(["Scores (4)"])
    EX -. "read before writing" .-> L(["LLMJ<br/>(Mistake detection<br/>and clustering)"])
```

## 1. Sampling

The LLMJ writes too many notes for humans to check them all, so we prepare two samples:

```
AccuracySample = [Note]          // random notes
RecallSample   = [Conversation]  // random conversations where the LLMJ wrote no note
```

Each sample has its own purpose: the Accuracy sample measures how often the LLMJ's notes are right, and the Recall sample looks for incorrect behavior it missed.

## 2. Judge review

A human reviews each item in a sample. The answer is then sent to up to three destinations: axial coding, where a rejected note leaves its cluster and an added note joins one, examples ([3](#3-examples)) and scores ([4](#4-scores)). Sections [2.1](#21-accuracy-sample-review) and [2.2](#22-recall-sample-review) show this routing for each sample. Whole issues are reviewed in **[Issue review](issue-review.md)**.

### 2.1 Accuracy sample review

Random notes. The human decides whether the behavior is really incorrect and, if so, whether the note's text is right: what the agent did, and what it should have done.

```mermaid
flowchart LR
    AS["Accuracy sample"] --> A1["Note accepted<br/>text right"]
    AS --> A2["Note accepted<br/>text corrected by the human"]
    AS --> A3["Note rejected<br/>the behavior was correct"]
    AX(["Axial coding"])
    EX(["Examples"])
    SC(["Scores"])
    A1 --> SC
    A2 -- "grouped again with<br/>its new text" --> AX
    A2 --> EX & SC
    A3 -- "leaves its cluster" --> AX
    A3 --> EX & SC
```

### 2.2 Recall sample review

Random conversations where the LLMJ wrote no note. The human looks for incorrect behavior it missed; if there is some, they write the missing note on that span.

```mermaid
flowchart LR
    RS["Recall sample"] --> R1["Note added<br/>written by the human"]
    RS --> R2["Nothing to add"]
    AX(["Axial coding"])
    EX(["Examples"])
    SC(["Scores"])
    R1 -- "joins a cluster" --> AX
    R1 --> EX & SC
    R2 --> SC
```

## 3. Examples

Human corrections the LLMJ reads before writing new notes. An example is created when a human rejects a note, corrects its text, or adds a missing one. Notes modified or rejected in [Issue review](issue-review.md) become examples too:

```
ExampleType = "rejected" | "corrected" | "added"
```

```
Examples = [Example]
```

```jsonc
// Example
{
  "note_id": string,            // the note the human rejected, corrected or added
  "type": ExampleType,
  "llmj_text": string | null,   // null when added
  "human_text": string | null   // null when rejected
}
```

## 4. Scores

Reliability measures of the LLMJ, computed from the Accuracy and Recall samples. Each score counts right and wrong answers; its value is right ÷ (right + wrong):

| Score | Sample | Right | Wrong |
|---|---|---|---|
| `precision_score` | Accuracy | Note accepted | Note rejected |
| `text_score` | Accuracy, accepted notes only | Text right | Text corrected |
| `miss_score` | Recall | Conversation with nothing to add | Conversation with a missed note |

```
ScoreType = "precision_score" | "text_score" | "miss_score"
```

```
Scores = [Score]
```

```jsonc
// Score
{
  "type": ScoreType,
  "right": int,
  "wrong": int
}
```
