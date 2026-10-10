# 5. Clinical validation and accuracy programme

**Current state: no clinical validation has been done.** Tests in the repository use scripted model answers and
fictional documents; they check that the pipeline keeps, drops and labels things correctly. They are not accuracy
measurements and must not be quoted as such. The 98–99% target is aspirational and is not claimed anywhere.

## Metrics to define before any evaluation (acceptance thresholds set by the clinical lead beforehand)
extraction accuracy (per field, per document class); citation correctness (quote on the cited page); medication
extraction recall/precision and unreadable-prescription abstention; report factual correctness (clinician-graded);
unsupported-claim rate; false-reassurance rate; missed-important-finding rate; question relevance; abstention /
escalation rate. Critical errors are reported separately from averages, with denominators and confidence intervals.

## Programme
1. Intended use and exclusions frozen (01). 2. Qualified reviewers named (registered practitioners; none engaged yet).
3. Authorised synthetic or de-identified cases with independent reference assessments, including poor scans, multiple
languages, contradictory and incomplete records, unreadable handwriting. 4. Thresholds agreed first. 5. Blinded
grading. 6. Supervised pilot with consent/ethics review where applicable; no real data until gates in README pass.
7. Revalidate after any model, prompt, provider, specialist or workflow change. 8. High-risk cases kept as regression
tests. 9. Complaint and safety-incident handling (06). 10. Stop-use conditions: any critical error class above its
threshold, unresolved privacy incident, provider terms change.

AI findings stay labelled as AI output; agreement among AI reviewers is not clinical truth; the product is not an
emergency service.
