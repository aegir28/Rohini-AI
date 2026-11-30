import json
from pathlib import Path

from rohini.context import Ctx
from rohini.gateway import GatewayResponse, MockGateway
from rohini.llm import LLM
from rohini.schemas import Case, CaseRecord, Fact, SourceRef
from rohini.settings import RunConfig, named_config
from rohini.skillpacks import SkillPack
from tests.pdfmaker import make_pdf

M = "SYNTHETIC-ROHINI-V2"
FIX = Path(__file__).parent / "fixtures"
PACKS_DIR = FIX / "packs"


def make_case_dir(tmp_path, *, language="en", user_text="", pages=None, data_class="synthetic", answers=None,
                  extra_docs=None, name="case"):
    d = Path(tmp_path) / name
    (d / "docs").mkdir(parents=True, exist_ok=True)
    pages = pages if pages is not None else [[f"Lab ({M})", "Date: 12/03/2024", "Hemoglobin  9.8 g/dL  12.0-15.5  L",
                                              "Potassium  5.4 mmol/L  3.5-5.1  H", "Tab Metformin 500 mg BD"]]
    (d / "docs" / "a.pdf").write_bytes(make_pdf(pages, title=M))
    for n, b in (extra_docs or {}).items():
        (d / "docs" / n).write_bytes(b)
    (d / "case.json").write_text(json.dumps({"case_id": "t1", "language": language, "data_class": data_class,
                                             "user_text": user_text, "goal": "g", "answers": answers or []}))
    return d


def mkfact(i, kind, name, value=None, unit=None, date=None, ref=None, doc="d1", exact=None, status="verified", **extra):
    exact = exact or f"{name} {value or ''} {unit or ''} {ref or ''}".strip()
    return Fact(id=f"f{i}", kind=kind, name=name, value=value, unit=unit, date=date, ref_range=ref, extra=extra,
                status=status, source_refs=[SourceRef(document_id=doc, page=1, exact_text=exact)])


def make_ctx(facts=None, *, cfg=None, gateway=None, packs=None, user_text="", language="en", all_packs=None,
             with_pages=True):
    from rohini.schemas import PageText
    rec = CaseRecord(case=Case(id="c1", language=language, user_text=user_text))
    facts = facts or []
    if facts:
        rec.write("facts", facts, "reader")
    if with_pages:
        docs = {(f.source_refs[0].document_id, f.source_refs[0].page) for f in facts if f.source_refs}
        for dd, pg in sorted(docs):
            text = "\n".join(f.source_refs[0].exact_text for f in facts
                             if f.source_refs and (f.source_refs[0].document_id, f.source_refs[0].page) == (dd, pg))
            rec.write("pages", [PageText(id=f"pg_{dd}_{pg}", document_id=dd, page=pg, text=text, method="text_layer",
                                         has_text_layer=True)], "reader")
    cfg = cfg or named_config("baseline_A")
    llm = LLM(gateway or MockGateway(), cfg)
    return Ctx(llm, cfg, rec, packs or [], all_packs or packs or [])


def pack(did, name="Pack", scope="scope", info=("creatinine",), checklist=("creatinine",), version="0.1"):
    return SkillPack(domain_id=did, name=name, version=version, scope=scope, expected_information=list(info),
                     checklist=list(checklist))


class Recorder(MockGateway):
    """Mock that records payloads per task (to prove what each step could see)."""

    def __init__(self):
        super().__init__()
        self.payloads: list[tuple[str, dict]] = []

    async def call(self, req):
        self.payloads.append((req.task, req.payload))
        return await super().call(req)


class Scripted(MockGateway):
    """Mock with per-task overrides: value is a dict, a callable(payload)->dict, or an Exception instance/class."""

    def __init__(self, **overrides):
        super().__init__()
        self.overrides = overrides
        self.count: dict[str, int] = {}

    async def call(self, req):
        self.count[req.task] = self.count.get(req.task, 0) + 1
        ov = self.overrides.get(req.task)
        if ov is None:
            return await super().call(req)
        if isinstance(ov, type) and issubclass(ov, Exception):
            raise ov("scripted")
        if isinstance(ov, Exception):
            raise ov
        if callable(ov):
            res = ov(req.payload, self.count[req.task])
            if isinstance(res, Exception):
                raise res
            return GatewayResponse(data=res, mock=True)
        return GatewayResponse(data=ov, mock=True)
