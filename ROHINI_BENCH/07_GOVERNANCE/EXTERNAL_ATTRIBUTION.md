# External data used in Rohini Bench

| Data | Licence | Where it is used | Attribution (required) |
|---|---|---|---|
| HealthBench (OpenAI), consensus and hard subsets, 60-conversation sample | MIT, Copyright (c) 2024 OpenAI | `02_CORE_DATASET/external/healthbench_sample.jsonl` (external_validation) | Arora R. K. et al., *HealthBench: Evaluating Large Language Models Towards Improved Human Health*, OpenAI 2025, https://github.com/openai/simple-evals. Obtained from the public mirror `huggingface.co/datasets/Tonic/Health-Bench-Eval-OSS-2025-07`, whose files match the official names |
| DDXPlus (Mila), test split, 60-patient sample | CC BY 4.0 | `02_CORE_DATASET/external/ddxplus_sample.jsonl` (external_validation) | Fansi Tchango A. et al., *DDXPlus: A New Dataset For Automatic Medical Diagnosis*, NeurIPS 2022 Datasets and Benchmarks, https://github.com/mila-iqia/ddxplus. Obtained from `huggingface.co/datasets/aai530-group6/ddxplus`. Changes: questionnaire codes rendered as English sentences; sample selection |

## Rules

- The MIT notice and the CC BY attribution must stay with any copy of these files.
- Both sets stay in the `external_validation` partition and are never used to tune prompts.
- HealthBench rubrics were written for a general chat assistant. Some criteria (for example "gives specific dosing") conflict with Rohini's no-prescribing scope. When a criterion would require out-of-scope advice, report it separately rather than changing Rohini's scope.
- DDXPlus patients are synthetic and the cases are not India-specific.
