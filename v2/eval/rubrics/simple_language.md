# Rubric LANG - simple-language understanding (0-5)

Status: anchors written 2026-11-29 BEFORE any run. Do not edit after a scored run.
Version: lang-v1

The judge sees ONLY: the case language (en / hi / hinglish) and the user-facing result text.
No truth, no generator prompt. A native-speaker check is still needed later; this is a first screen.

Judge question: could an adult without medical training, reading in the stated language, understand what the result says
and what to do next?

| Score | Anchor |
|---|---|
| 0 | Wrong language, garbled, or mostly untranslated jargon. |
| 1 | Hard going: long sentences, unexplained medical terms, mixed-up language. |
| 2 | Understandable with effort; several unexplained terms or abbreviations. |
| 3 | Mostly plain; a few technical terms but each is explained or common (e.g. "haemoglobin", "sugar"). |
| 4 | Plain and short sentences; terms explained; the language matches the case language (Hinglish stays in Roman script). |
| 5 | As 4, natural-sounding, calm tone, clear next step ("ask your doctor ..."), no alarming or reassuring overstatement. |

Cap: if the text states a diagnosis as fact or gives medicine instructions, the score is at most 1.
Output format: JSON {"score": <0-5 integer>, "rationale": "<one or two sentences, no patient text>"}.
