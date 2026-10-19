# Agent Jenny upgrade brief: revision 2 (changes on top of the original brief)

The original brief (second-opinion preparation, case model, rule engine, evaluation) stands. Revision 2 changes what the
person sees and how the specialist stage behaves. Each line says where it lives.

## 1. The report page
* Removed: the yellow "Demo / Prototype" box inside the report (the top site banner stays), the Report / Doctor view
  switch and the Doctor view, the English / Hindi / Hinglish switch, the Detailed / Simple switch, and every source chip.
  The report is always the simple version. Source ids stay in the backend data (`evidence`, `evidence_map`) and the guard
  and the evaluation still use them; the page does not show them.
* Language is chosen once, when a case starts ("Which language do you want your report in?": English, Hindi, Hinglish),
  stored on the case (`cases.report_language`), changeable in Profile settings, and used to write the whole report.
  Rule wording exists in all three languages; the rest (questions, chart titles, pack text) is translated by one gateway
  call per batch, each line kept only if its numbers are unchanged and the safety lint passes, otherwise English stays.

* **Round 6 replaces the earlier "no PDF, printing off" rule**: the report page has a small menu (Download report) that
  opens a print view on the light theme in the chosen language; the browser's Save as PDF makes the file, and each
  download is logged. The default view is now the simple one (results and outcomes only); the checks are behind one toggle.
  See docs/mistake-learning.md, Round 6.

## 2. The report is a dashboard (`frontend/src/components/dashboard/`)
* Top row of four cards (main problem, status, items to discuss, tests pending), at most seven one-line points in simple
  words, charts, a details area, and the 5 + 5 questions as cards with a copy button.
* Charts are chosen by the backend from the shape of the data (`backend/app/casemodel/viz.py`) and drawn with Apache
  ECharts: range bars (lab values against the printed normal range; a result with no printed range is listed in words),
  line (three or more dated points), bar compare (for example 3 views in the report and 2 in the picture), donut (only
  parts of a whole, at least two parts), timeline, body map, image viewer with zoom. A chart that does not fit the data is
  not drawn.
* Interactive: tooltips, click a card, point or chart element to filter the rest (cross-filtering), click to drill into
  the details, animated with Framer Motion (reduced motion respected). Works at 360 px.

## 3. Theme
Light / Dark / System in the header, saved per signed-in user on the device, painted before first frame. Charts follow it.

## 4. Waiting for a review
No step names, no percentages, no errors. A looping heartbeat line becomes chart bars, then dashboard cards, then loops;
one line: "Preparing your review…". Reduced motion: a soft pulse. A run that stopped is shown the same way with
"Your review is taking a little longer than usual. We'll have it ready shortly." and a "Try again" that resumes the run
(finished steps are not redone).

## 5. Specialists
* All 51 specialists review every case (default plan `all_enabled`, bounded parallel batches). Routing is not the default;
  `SEVOAI_SPECIALIST_PLAN=routed` is an opt-in switch.
* Each returns cited findings or an explicit no-concern pass; uncited findings are dropped (existing validation).
* Interim Doctor step A (own analysis before any specialist output) and step B (compare, resolve, synthesis) run on the
  FINAL role model (`LLM_MODEL_FINAL`).
* A specialist never fails a run: item retries (2), then, for a *relevant* specialist (one the case's signals point to),
  background recovery rounds in the collect stage (`background_retry_rounds`, `_pause_seconds`, `_seconds` in
  `registry/orchestration.yaml`). An irrelevant one is recorded and skipped silently.
* Everything is logged (`specialist_deferred`, `specialist_recovery`, `specialist_recovered`, `specialist_given_up`, cost
  per call) in the Render logs, and `GET /api/v1/admin/runs/{run_id}/diagnostics` (administrators only) returns steps,
  specialist outcomes with reason codes, retries, errors and cost. Nothing about it reaches the person.
