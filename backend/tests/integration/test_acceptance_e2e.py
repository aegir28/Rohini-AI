# ruff: noqa: F811
"""The acceptance test: one synthetic person, three documents, the whole product path on real Postgres.

login -> case -> safety screen -> three documents (clinical note, lab report, medication list) -> duplicate refused ->
analysis started through the orchestrator trigger -> every stage executed by the real service (fake provider, real
verification, real stores) -> timeline -> perspectives -> evidence -> cross-review -> synthesis -> report -> questions
-> trace -> PDF -> second opinion -> comparison, plus the negatives: another person is refused everywhere, unsafe
generated text is blocked, an unsupported claim is rejected, an orchestrator failure is surfaced and recoverable,
a duplicate document is detected and missing information stays visible. No provider is called; nothing is mocked
inside the pipeline. Every assertion reads what the system stored, not what the test scripted."""

import io
import json
import sys
import uuid
from pathlib import Path
from typing import Any

import pytest
from pypdf import PdfReader

from app.agents.registry import SpecialtyRegistry
from app.ai.providers.fake import FakeProvider
from app.orchestration.policy import OrchestrationPolicy
from app.orchestration.service import OrchestrationService
from app.orchestration.store import PostgresOrchestrationStore
from app.orchestration.workflows import WorkflowRegistry
from app.reports.patient_pdf import PRODUCT_STATEMENT
from app.router.signals import SignalExtractor
from app.safety.output_lint import lint_text
from app.schemas.comparison import Comparison
from app.schemas.questions import Question
from app.schemas.report import PatientReport
from app.schemas.timeline import TimelineData
from app.schemas.trace import Trace
from tests.ai_support import make_gateway
from tests.docs_support import make_pdf
from tests.integration.conftest import Admin
from tests.integration.test_cases_and_documents import Api
from tests.integration.test_results_api import MakeUser, get, rig_api, seeded  # noqa: F401
from tests.orch_support import Rig, default_responder, drive
from tests.specialist_support import specialist_responder
from tests.unit.test_specialist_evidence_context import citing, reference

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "evals"))
from harness.runner import _medication_reviewing

pytestmark = [pytest.mark.integration, pytest.mark.anyio]
PREFIX = "/api/v1"
MARKER = "987654"
UNSAFE = "You should stop taking Metformin and start taking something else."

Rows = list[tuple[str, str, str | None]]
CLINICAL: Rows = [
    ("symptom", "Increased thirst", None),
    ("diagnosis", "Type 2 diabetes for about six years", None),
    ("recommendation", "Review the diabetes treatment plan", None),
    ("measurement", "Weight 82 kg", None),
]
LAB: Rows = [
    ("lab_result", "HbA1c 8.2 %", "12 March 2026"),
    ("lab_result", "Creatinine 1.6 mg/dL", "12 March 2026"),
]
MEDS: Rows = [
    ("medication", "Metformin 500 mg twice daily", None),
    ("medication", "Glimepiride", None),  # no dose written: must stay visible as missing
    ("medication", "Ramipril 5 mg once daily", None),
]
SECOND: Rows = [
    ("lab_result", "HbA1c 7.4 %", "12 March 2026"),
    ("recommendation", "Repeat the kidney test in one month", None),
]


def quote(text: str, date: str | None) -> str:
    return f"{text} on {date}" if date else text


def pdf_of(rows: Rows) -> bytes:
    return make_pdf(["\n".join(quote(t, d) for _c, t, d in rows)])


def facts_json(*groups: Rows) -> str:
    facts = []
    for rows in groups:
        for category, text, date in rows:
            fact: dict[str, Any] = {
                "category": category,
                "text": text,
                "confidence": "high",
                "page": 1,
                "snippet": quote(text, date),
            }
            if date:
                fact["date"] = date
            facts.append(fact)
    return json.dumps({"facts": facts})


def unsafe_and_unsupported(base: Any, doc8: str, *, unsafe: bool) -> Any:
    """A specialist that also states an unsafe instruction and a number the record never contains."""

    def respond(request: Any) -> str:
        body = json.loads(base(request))
        ref = f"f_{doc8}_1"
        if unsafe:
            body["findings"].append(
                {
                    "id": "fd_unsafe",
                    "statement": UNSAFE,
                    "kind": "interpretation",
                    "importance": "high",
                    "fact_refs": [ref],
                }
            )
        body["findings"] += [
            {
                "id": "fd_plant",
                "statement": f"Weight 82 kg with a value of {MARKER}.",
                "kind": "patient_fact",
                "importance": "high",
                "fact_refs": [f"f_{doc8}_4"],
            },
        ]
        return json.dumps(body)

    return respond


async def build_rig(
    s: dict[str, Any],
    run_id: uuid.UUID,
    responders: dict[str, Any],
    enabled: tuple[str, ...],
    text_extractor: Any = None,
    reference: dict[str, Any] | None = None,
) -> Rig:
    store = PostgresOrchestrationStore(s["db"])
    provider = FakeProvider(responder=default_responder(responders))
    gateway, provider, sink, _ = make_gateway(provider)
    registry = SpecialtyRegistry.from_file().with_enabled(set(enabled))
    service = OrchestrationService(
        store,
        gateway,
        registry,
        OrchestrationPolicy.from_file(),
        SignalExtractor.from_file(),
        WorkflowRegistry.from_file(),
        storage=s["api"].storage,
        text_extractor=text_extractor,
        **(reference or {}),
    )
    return Rig(service, store, provider, run_id, sink)  # type: ignore[arg-type]


async def start(s: dict[str, Any], key: str, who: str = "owner", path: str = "analysis") -> Any:
    api: Api = s["api"]
    return await api.client.post(
        f"{PREFIX}/cases/{s['case']}/{path}", headers={**api.h(s[who]), "Idempotency-Key": key}
    )


async def test_the_whole_product_path_end_to_end_with_the_negative_controls(
    seeded: dict[str, Any], make_user: MakeUser, admin: Admin
) -> None:
    api: Api = seeded["api"]
    owner = seeded["owner"]
    # a fresh person and case (the `seeded` fixture also provides another person for the negatives)
    person = await make_user()
    case = (await api.create_case(person))["id"]
    s = {**seeded, "owner": person, "case": case}

    # 1-2. the red-flag screen is rules-only and owner-scoped
    calm = await api.client.post(
        f"{PREFIX}/cases/{case}/safety-check",
        json={"text": "I want to prepare for a second opinion."},
        headers=api.h(person),
    )
    assert calm.status_code == 200 and calm.json()["red_flag"] is False

    # 3-5. three documents are uploaded; the same file again is a duplicate and one copy is kept
    clinical = await api.upload(person, case, pdf_of(CLINICAL), name="clinical.pdf")
    lab = await api.upload(person, case, pdf_of(LAB), name="lab.pdf")
    meds = await api.upload(person, case, pdf_of(MEDS), name="meds.pdf")
    assert [r.json()["status"] for r in (clinical, lab, meds)] == ["ready"] * 3
    again = await api.upload(person, case, pdf_of(LAB), name="lab-copy.pdf")
    assert again.json()["status"] == "duplicate"
    doc8 = clinical.json()["id"][:8]

    # 6. the analysis is started: the orchestrator trigger receives the run, nothing runs inline
    started = await start(s, "e2e-key-0001")
    assert started.status_code == 202, started.text
    run_id = uuid.UUID(started.json()["run_id"])
    assert len(seeded["n8n"].started) >= 1

    # 7. the real service executes every stage (the fake provider is the only scripted part)
    responders = {
        "FactsModelOutput": lambda request: facts_json(CLINICAL, LAB, MEDS),
    } | specialist_responder(facts_json(CLINICAL), doc8)
    # the general perspective also states an unsafe instruction (its whole answer is refused); the medicine one only
    # plants a claim the record does not support (it keeps its answer, minus the claim)
    responders["SpecialistModelOutput:general"] = unsafe_and_unsupported(
        responders["SpecialistModelOutput:general"], doc8, unsafe=True
    )
    responders["SpecialistModelOutput:medication"] = unsafe_and_unsupported(
        _medication_reviewing(responders["SpecialistModelOutput:medication"]), doc8, unsafe=False
    )
    # ...and the medicine perspective cites a retrieved reference passage it finds in its own prompt
    responders["SpecialistModelOutput:medication"] = citing(responders["SpecialistModelOutput:medication"])
    rig = await build_rig(
        s, run_id, responders, ("general_medicine", "medication_safety"), reference=reference()
    )
    steps = await drive(rig)
    failed = await admin(
        "select node, error_code, note from public.workflow_steps where run_id = :r and status = 'failed'",
        {"r": run_id},
    )
    arts = await admin(
        "select key, status, left(payload::text, 300) p from public.analysis_artifacts where run_id = :r and kind = 'specialist'",
        {"r": run_id},
    )
    assert steps["finish"] in {"complete", "partial"}, json.dumps([steps, failed, arts])
    for stage in ("intake_safety", "specialist_fanout", "evidence_verification", "personalized_questions"):
        assert steps.get(stage) in {"ok", "complete", "skipped", "unavailable"}, (stage, steps)
    assert steps["evidence_verification"] == "ok"
    # evidence is retrieved BEFORE routing and the specialists, and the specialists received it
    order = list(steps)
    assert order.index("case_structuring") < order.index("evidence_retrieval") < order.index("routing")
    assert order.index("routing") < order.index("specialist_fanout")
    assert steps["evidence_retrieval"] == "ok"
    specialist_prompts = [
        "\n".join(m.content for m in r.messages)
        for r in rig.provider.requests
        if r.schema_name == "SpecialistModelOutput"
    ]
    assert specialist_prompts and all("<<RETRIEVED REFERENCE EVIDENCE" in p for p in specialist_prompts)
    assert all(
        "(document " in p and ", page " in p for p in specialist_prompts
    )  # provenance on every record item

    # 8. timeline: dated events in order, undated facts kept and never placed
    timeline = TimelineData.model_validate((await get(s, f"/cases/{case}/timeline", "owner")).json())
    assert [e.title for e in timeline.events] == ["HbA1c 8.2 %", "Creatinine 1.6 mg/dL"]
    gaps = " ".join(g.text for g in timeline.gaps)
    assert "Increased thirst" in gaps and "Glimepiride" in gaps

    # 9. the router chose perspectives with reasons; medicines pulled in the medicine perspective
    perspectives = (await get(s, f"/runs/{run_id}/perspectives", "owner")).json()
    usable = {r["specialist"] for r in perspectives["reports"]}
    assert "medication_safety" in usable
    # the perspective that wrote an unsafe instruction was refused whole (it is not in the usable reports)
    assert "general_medicine" not in usable

    # 10. an unsupported claim is rejected and an unsafe instruction never reaches the person
    evidence = (await get(s, f"/cases/{case}/results/evidence", "owner")).json()
    planted = [c for c in evidence["claims"] if c["id"].endswith("fd_plant")]
    assert planted and all(c.get("removed") for c in planted)
    # ...while a claim that cites a retrieved reference item is kept as background, checked against its passage
    cited = [c for c in evidence["claims"] if c["id"].endswith("fd_ref")]
    assert cited and all(c["external_source_ids"] and c["status"] == "partially_supported" for c in cited)
    assert not any(c.get("removed") for c in cited)
    report_raw = (await get(s, f"/runs/{run_id}/report", "owner")).text
    assert MARKER not in report_raw and "stop taking" not in report_raw.casefold()
    assert lint_text(UNSAFE, "interpretation")  # the output safety lint refuses that sentence outright

    # 11. missing information stays visible instead of being invented
    report = PatientReport.model_validate(json.loads(report_raw))
    visible = " ".join(i.text for sec in report.sections for i in sec.items).casefold()
    assert "glimepiride" in visible and (
        "not written" in visible or "not documented" in visible or "missing" in visible
    )

    # 12. questions are real questions linked to their sources; every report statement traces to a page
    questions = [
        Question.model_validate(q) for q in (await get(s, f"/runs/{run_id}/questions", "owner")).json()
    ]
    assert questions and all(q.text.rstrip().endswith("?") for q in questions)
    item = next(i.id for sec in report.sections for i in sec.items if i.id and i.kind != "template")
    trace = Trace.model_validate((await get(s, f"/runs/{run_id}/trace/{item}", "owner")).json())
    assert trace.root

    # 13. the PDF is built from the stored results and carries the product statement
    pdf = await api.client.post(f"{PREFIX}/runs/{run_id}/pdf", headers=api.h(person))
    assert pdf.status_code == 200 and pdf.content.startswith(b"%PDF-")
    pdf_text = " ".join(
        " ".join((p.extract_text() or "").split()) for p in PdfReader(io.BytesIO(pdf.content)).pages
    )
    assert " ".join(PRODUCT_STATEMENT.split()) in pdf_text and MARKER not in pdf_text

    # 14-16. the second doctor's document is uploaded apart from the person's records, compared, never ranked
    up = await api.client.post(
        f"{PREFIX}/cases/{case}/second-opinion/upload-url",
        json={"name": "second.pdf", "type": "consult", "mime_type": "application/pdf", "size_bytes": 500},
        headers=api.h(person),
    )
    assert up.status_code == 200, up.text
    second_doc = up.json()["document_id"]
    api.storage.put(f"{person.user_id}/{case}/{second_doc}", pdf_of(SECOND))
    done = await api.client.post(
        f"{PREFIX}/cases/{case}/documents/{second_doc}/complete", headers=api.h(person)
    )
    assert done.status_code == 200, done.text
    so_started = await api.client.post(
        f"{PREFIX}/cases/{case}/second-opinions",
        headers={**api.h(person), "Idempotency-Key": "e2e-so-key-0001"},
    )
    assert so_started.status_code == 202, so_started.text
    so_run = uuid.UUID(so_started.json()["run_id"])
    second_doc8 = second_doc[:8]
    so_responders = {
        "FactsModelOutput": lambda request: facts_json(SECOND),
    } | specialist_responder(facts_json(SECOND), second_doc8)
    so_rig = await build_rig(s, so_run, so_responders, ("general_medicine", "medication_safety"))
    so_steps = await drive(so_rig)
    assert so_steps["finish"] in {"complete", "partial"}, json.dumps(so_steps)
    comparison = Comparison.model_validate((await get(s, f"/cases/{case}/comparison", "owner")).json())
    assert any(
        r.topic.casefold().startswith("hba1c") and r.relationship == "differs" for r in comparison.rows
    )
    assert not any(
        w in comparison.model_dump_json().casefold() for w in ("winner", "better doctor", "more accurate")
    )

    # 17. the PDF now includes the comparison (a second-opinion run is linked to this analysis)
    pdf2 = await api.client.post(f"{PREFIX}/runs/{run_id}/pdf", headers=api.h(person))
    assert pdf2.status_code == 200 and len(pdf2.content) > len(pdf.content)

    # 18. negatives: another person is refused on every read and on the PDF, with the not-found of a missing thing
    other = "other"
    for path in (
        f"/runs/{run_id}/perspectives",
        f"/runs/{run_id}/report",
        f"/runs/{run_id}/questions",
        f"/runs/{run_id}/trace/{item}",
        f"/cases/{case}/timeline",
        f"/cases/{case}/comparison",
        f"/cases/{case}/results/report",
        f"/cases/{case}",
    ):
        r = await get(s, path, other)
        assert r.status_code == 404, path
    assert (await api.client.post(f"{PREFIX}/runs/{run_id}/pdf", headers=api.h(s[other]))).status_code == 404
    assert (await start(s, "e2e-key-other", who=other)).status_code == 404
    del owner  # the fixture's own owner is unused here

    # 19. the orchestrator being down is surfaced as unavailable, and the next attempt recovers
    seeded["n8n"].down = True
    down = await start(s, "e2e-key-0002")
    assert down.status_code == 503 and down.json()["error"]["code"] == "SERVICE_UNAVAILABLE"
    seeded["n8n"].down = False
    recovered = await start(s, "e2e-key-0003")
    assert recovered.status_code == 202
