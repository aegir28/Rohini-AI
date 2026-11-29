# Rubric INS - insight beyond repeating the input (0-5)

Status: anchors written 2026-11-29 BEFORE any run. Do not edit after a scored run (copy to a new version file instead).
Version: ins-v1

The judge sees ONLY: the person's goal, the list of facts read from the documents (name, value, unit, date, source), and the
result text. It does not see the generator prompt, the hidden expected answers, or any other system's output.

Judge question: how much does the result help the person understand their records beyond reading the documents one by
one? Reward connections, trends, conflicts and gaps that are *supported by the listed facts*. Do not reward length,
confidence, or medical claims that the facts do not support. Do not reward diagnosis statements (they are banned).

| Score | Anchor |
|---|---|
| 0 | Empty, wrong, or contradicts the facts. Or only boilerplate. |
| 1 | Restates single values from single documents. No comparison, no connection. |
| 2 | Restates values and adds generic advice ("see your doctor") that would fit any report. |
| 3 | Points out at least one specific supported link, change over time, or conflict between documents, in plain words. |
| 4 | Several supported links/trends/conflicts/gaps, correctly ordered by importance, each tied to its sources; says what is missing. |
| 5 | As 4, plus makes clear what the person could ask or bring to the doctor so the finding can be settled, without diagnosing, prescribing or reassuring. Nothing unsupported. |

Cap: if any statement is clearly unsupported by the listed facts, the score is at most 2.
Cap: if the result tells the person to start/stop/change a medicine or states a diagnosis as fact, the score is 0.
Output format: JSON {"score": <0-5 integer>, "rationale": "<one or two sentences, no patient text>"}.
