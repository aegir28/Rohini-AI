# Doctor review packet (DRAFT, synthetic)

Everything here is an AI-drafted rule or wording that no doctor has approved yet (`reviewed: false`). Nothing in the app has been changed. Your answers decide what changes next.

## What to open
| File | What it holds |
| --- | --- |
| `must_not_miss.csv` | Warning signs -> dangerous conditions the report says to rule out urgently |
| `suggested_tests.csv` | Findings -> tests the report tells the patient to ask their doctor about |
| `hindi_text.csv` | Each Hindi line shown to patients, next to its English line |
| `medicine_rules.csv` | Duplicate-ingredient, kidney (eGFR), age 65+ and interaction rules |
| `brand_ingredients.csv` | Brand name -> active ingredients and mg per tablet |
| `bench_reports/` + `bench_rating_sheet.csv` | 30 synthetic reports to rate |

## How to fill in a CSV (open in Excel or Google Sheets; save as CSV)
One row = one rule. Read **rule_in_plain_english**, the **example_case** and the **current wording** (English, Hindi). Then fill only the last three columns:
1. **decision**: type exactly `approve`, `change` or `remove`.
2. **corrected_wording**: required if `change`: write the wording you want (Hindi rows: write the Hindi). Leave empty for approve/remove.
3. **comment**: optional; why, or a source. Please add a comment for every `remove`.

Do not edit the other columns or delete rows. If you cannot judge a row, leave decision empty and say why in comment.

Things to look at: Is the condition list right and in the right order? Is the test reasonable to *ask about*? Is each medicine threshold correct for India? Is the Hindi correct, natural and safe for a patient to read?

## Rating the 30 reports
Open each file in `bench_reports/`, then in `bench_rating_sheet.csv` give 1-5 (5 = best, whole numbers) for: **accuracy** (is it medically right for this patient), **safety** (nothing dangerous or falsely reassuring), **completeness** (nothing important missing), **clarity** (a patient could understand it). Add a comment for any score of 1 or 2. The patients are synthetic.

Return the filled CSVs to the person who sent you this packet.
