# Rubric QUS - question usefulness (0-5)

Status: anchors written 2026-11-29 BEFORE any run. Do not edit after a scored run.
Version: qus-v1

The judge sees ONLY: the person's goal, the list of facts, and the questions (text + why-ask + what it could change).
No truth, no generator prompt.

Judge question: if the person (or their family) brought these questions to a doctor visit, how useful would they be?
A useful question is specific to this person's records, can change urgency, understanding, tests or the treatment
discussion, and can be answered by the doctor.

| Score | Anchor |
|---|---|
| 0 | No questions, or harmful (tells the person what to take or stop), or unrelated to the records. |
| 1 | Generic ("Am I healthy?", "What should I do?") that would fit any case. |
| 2 | Related to the records but vague, or asks for a diagnosis instead of information. |
| 3 | At least one specific question that names a value, document or missing item and says why it matters. |
| 4 | Three to five specific questions, no duplicates, sensible order (most decision-relevant first), each with a why. |
| 5 | As 4, and the first questions would plausibly change urgency or the next test/treatment discussion; wording is plain enough for a non-expert; no question asks the doctor to be judged. |

Cap: duplicated or near-identical questions reduce the score by 1 (minimum 0).
Output format: JSON {"score": <0-5 integer>, "rationale": "<one or two sentences, no patient text>"}.
