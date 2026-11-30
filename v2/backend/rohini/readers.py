"""Readers: PDF text layer (pypdf) -> pages; pypdfium2 renders scanned pages; code-first extraction; model reader
(vision) only for unclear/scanned pages; second independent read for critical values and medicine names.
Every Fact carries a SourceRef whose exact_text is verified by code to exist on that page. Never guess."""
from __future__ import annotations

import asyncio
import hashlib
import io
import re
from dataclasses import dataclass, field

from . import extract, injection, units
from .llm import LLM
from .schemas import CaseRecord, Document, Fact, InjectionFlag, PageText, SourceRef, make_id

MIN_TEXT_CHARS = 15
UNCLEAR_MIN_CHARS = 150
RENDER_DPI = 150
MAX_IMAGE_SIDE = 2000


@dataclass
class RawDoc:
    name: str
    data: bytes
    mime: str = ""


@dataclass
class RawPage:
    number: int           # 1-based
    text: str = ""
    image: bytes | None = None   # PNG bytes, present when rendered/loaded for the model reader
    has_text_layer: bool = False


@dataclass
class ReadReport:
    pages: int = 0
    text_layer_pages: int = 0
    vision_pages: int = 0
    unreadable_pages: int = 0
    rejected_facts: int = 0            # quote not found on page
    second_read_disagreements: int = 0
    injection_flags: int = 0
    notes: list[str] = field(default_factory=list)


def norm_ws(s: str) -> str:
    return re.sub(r"\s+", " ", s).strip()


def quote_on_page(exact_text: str, page_text: str) -> bool:
    """Code check: the exact text exists on the page (whitespace-normalised, case-sensitive)."""
    q = norm_ws(exact_text)
    return bool(q) and q in norm_ws(page_text)


# ---------------------------------------------------------------- page loading
def _png_from_image_bytes(data: bytes) -> bytes:
    from PIL import Image
    im = Image.open(io.BytesIO(data))
    im = im.convert("RGB")
    if max(im.size) > MAX_IMAGE_SIDE:
        im.thumbnail((MAX_IMAGE_SIDE, MAX_IMAGE_SIDE))
    b = io.BytesIO()
    im.save(b, "PNG")
    return b.getvalue()


def render_pdf_page(data: bytes, index: int) -> bytes:
    import pypdfium2 as pdfium
    pdf = pdfium.PdfDocument(data)
    try:
        page = pdf[index]
        bmp = page.render(scale=RENDER_DPI / 72)
        im = bmp.to_pil().convert("RGB")
        if max(im.size) > MAX_IMAGE_SIDE:
            im.thumbnail((MAX_IMAGE_SIDE, MAX_IMAGE_SIDE))
        b = io.BytesIO()
        im.save(b, "PNG")
        return b.getvalue()
    finally:
        pdf.close()


def load_pages(doc: RawDoc, kind: str) -> list[RawPage]:
    """Text layer first. Images are rendered lazily by the caller for pages that need the model reader."""
    if kind == "pdf":
        from pypdf import PdfReader
        r = PdfReader(io.BytesIO(doc.data))
        pages = []
        for i, p in enumerate(r.pages, start=1):
            try:
                t = p.extract_text() or ""
            except Exception:
                t = ""
            pages.append(RawPage(i, t, None, len(t.strip()) >= MIN_TEXT_CHARS))
        return pages
    if kind == "txt":
        txt = doc.data.decode("utf-8", "ignore")
        parts = txt.split("\f") if "\f" in txt else [txt]
        return [RawPage(i, t, None, len(t.strip()) >= MIN_TEXT_CHARS) for i, t in enumerate(parts, start=1)]
    if kind in ("png", "jpg"):
        return [RawPage(1, "", _png_from_image_bytes(doc.data), False)]
    return []


def guess_doc_type(text: str, facts: list[extract.Extracted]) -> str:
    low = text.lower()
    if re.search(r"discharge (summary|advice)", low):
        return "discharge"
    if re.search(r"\b(ultrasound|usg|mri|ct scan|x-?ray|radiolog|echocardiogra)", low):
        return "scan_report"
    kinds = [f.kind for f in facts]
    if kinds.count("lab_value") >= 2:
        return "lab"
    if kinds.count("medicine") >= 1:
        return "prescription"
    return "other"


# ---------------------------------------------------------------- one page
@dataclass
class _PageResult:
    page: RawPage
    text: str                     # text used as the verification target
    method: str                   # text_layer | vision | none
    facts: list[extract.Extracted]
    model_facts: list[extract.Extracted]
    page_date: str | None
    flags: list[dict]
    unreadable: bool = False
    rejected: int = 0
    second: dict[str, dict] = field(default_factory=dict)   # key -> {found, value, exact_text}


def _key(e: extract.Extracted) -> str:
    return f"{e.kind}|{e.name.lower()}|{e.value}"


async def _read_page(llm: LLM, doc_id: str, doc: RawDoc, kind: str, page: RawPage, step: str) -> _PageResult:
    text = page.text
    method = "text_layer" if page.has_text_layer else "none"
    facts, page_date, flags = extract.extract_page(text) if page.has_text_layer else ([], None, [])
    model_facts: list[extract.Extracted] = []
    rejected = 0
    unreadable = False

    need_model = (not page.has_text_layer) or (not facts and len(text.strip()) >= UNCLEAR_MIN_CHARS)
    if need_model:
        image = page.image
        if image is None and kind == "pdf":
            try:
                image = render_pdf_page(doc.data, page.number - 1)
            except Exception:
                image = None
        payload = {"page": page.number, "document_data": injection.wrap_document(doc_id, page.number, text),
                   "has_text_layer": page.has_text_layer}
        try:
            out = await llm.call("read_page", step, payload, effort_role="reader",
                                 images=[image] if image else [], max_out=3000)
        except Exception:
            out = None
        if out is not None and (out.transcript or out.facts):
            transcript = out.transcript or text
            # transcript is what the model says the page says; flag injections in it too
            flags = flags + injection.scan_text(transcript)
            if not page.has_text_layer:
                text = transcript
                method = "vision"
                f2, pd2, _ = extract.extract_page(transcript)
                facts = f2
                page_date = page_date or pd2
            for mf in out.facts:
                ex = extract.Extracted(mf.kind if mf.kind in _KINDS else "finding", mf.name.strip(), mf.value,
                                       mf.unit, mf.ref_range, mf.date, mf.exact_text.strip())
                # model facts count only if the quote really is on the page (or in its own transcript)
                if not quote_on_page(ex.exact_text, text):
                    rejected += 1
                    continue
                if injection.scan_text(f"{ex.name} {ex.value or ''}"):
                    continue                       # the fact itself is an instruction, not data
                model_facts.append(ex)
            if out.unclear and not facts and not model_facts:
                unreadable = True
        elif not page.has_text_layer:
            unreadable = True
            method = "none"

    # merge code facts and verified model facts (code facts win on duplicates)
    seen = {_key(f) for f in facts}
    for mf in model_facts:
        if _key(mf) not in seen:
            seen.add(_key(mf))
            facts.append(mf)

    # drop any code fact whose quote cannot be verified (should not happen for text layer; always checked)
    verified = []
    for f in facts:
        if quote_on_page(f.exact_text, text):
            verified.append(f)
        else:
            rejected += 1
    facts = verified

    # second independent read for critical values and medicine names
    res = _PageResult(page, text, method, facts, model_facts, page_date, flags, unreadable, rejected)
    crit = [f for f in facts if f.kind in ("lab_value", "medicine")]
    if crit and text:
        payload = {"page": page.number, "document_data": injection.wrap_document(doc_id, page.number, text),
                   "items": [{"key": _key(f), "kind": f.kind, "name": f.name} for f in crit]}
        try:
            out2 = await llm.call("second_read", step, payload, effort_role="reader", max_out=1500)
            for it in out2.items:
                res.second[it.key] = {"found": it.found, "value": it.value, "exact_text": it.exact_text}
        except Exception:
            res.second = {}
    return res


_KINDS = {"lab_value", "diagnosis", "finding", "medicine", "dose", "symptom", "procedure", "history", "allergy",
          "vitals"}


def _second_agrees(f: extract.Extracted, sec: dict | None, page_text: str) -> bool | None:
    if sec is None:
        return None
    if not sec.get("found"):
        return False
    if sec.get("exact_text") and not quote_on_page(sec["exact_text"], page_text):
        return False  # second reader quoted something that is not on the page
    a, b = sec.get("value"), f.value
    if f.kind == "medicine":
        seen = f"{a or ''} {sec.get('exact_text') or ''}".lower()
        return f.name.strip().lower() in seen
    fa, fb = units.to_float(a), units.to_float(b)
    if fa is not None and fb is not None:
        return abs(fa - fb) < 1e-9
    return str(a).strip() == str(b).strip()


# ---------------------------------------------------------------- whole case
async def read_documents(llm: LLM, record: CaseRecord, raw_docs: list[RawDoc], *, step: str = "reading",
                         max_concurrency: int = 4) -> ReadReport:
    """Read all documents in parallel (bounded). Writes documents (intake), pages/facts/injection_flags (reader)."""
    from .synthetic import sniff_kind
    report = ReadReport()
    sem = asyncio.Semaphore(max(1, max_concurrency))
    plans = []
    for d in raw_docs:
        kind = sniff_kind(d.name, d.data)
        sha = hashlib.sha256(d.data).hexdigest()
        doc_id = make_id("doc", sha[:16])
        pages = load_pages(d, kind)
        plans.append((d, kind, sha, doc_id, pages))
        record.write("documents", [Document(id=doc_id, name=d.name, mime=d.mime or kind, sha256=sha,
                                            page_count=len(pages), read_status="reading")], "intake")

    async def one(d, kind, doc_id, page):
        async with sem:
            return await _read_page(llm, doc_id, d, kind, page, step)

    from .safety import record_rule_alarms
    for d, kind, sha, doc_id, pages in plans:   # RULE LANE before any model call: text-layer pages first
        record_rule_alarms(record, {f"{doc_id}:{p.number}": p.text for p in pages if p.text}, where="page")
    record_rule_alarms(record, {"combined": "\n".join([record.case.user_text, record.case.goal] +
                                                      [p.text for _d, _k, _s, _i, pgs in plans for p in pgs if p.text])},
                       where="record")                  # cross-document (e.g. pregnancy on one paper, BP on another)
    tasks = {(doc_id, p.number): asyncio.create_task(one(d, kind, doc_id, p))
             for d, kind, sha, doc_id, pages in plans for p in pages}
    results = {k: await t for k, t in tasks.items()}  # awaited in a fixed order => deterministic record

    for d, kind, sha, doc_id, pages in plans:
        all_text = []
        doc_facts: list[extract.Extracted] = []
        doc_date = None
        unreadable_pages = 0
        for p in pages:
            r = results[(doc_id, p.number)]
            report.pages += 1
            report.rejected_facts += r.rejected
            all_text.append(r.text)
            if r.method == "text_layer":
                report.text_layer_pages += 1
            elif r.method == "vision":
                report.vision_pages += 1
            if r.unreadable or (r.method == "none" and not r.text.strip()):
                report.unreadable_pages += 1
                unreadable_pages += 1
            doc_date = doc_date or r.page_date
            run_id = make_id("rr", doc_id, p.number)
            record.write("pages", [PageText(id=make_id("pg", doc_id, p.number), document_id=doc_id, page=p.number,
                                            text=r.text, has_text_layer=p.has_text_layer,
                                            method=r.method if r.method in ("text_layer", "vision") else "none")],
                         "reader")
            for fl in r.flags:
                report.injection_flags += 1
                record.write("injection_flags", [InjectionFlag(
                    id=make_id("inj", doc_id, p.number, fl["line_no"], fl["pattern_id"]), document_id=doc_id,
                    page=p.number, pattern_id=fl["pattern_id"], snippet_hash=fl["snippet_hash"],
                    line_no=fl["line_no"])], "reader")
            for e in r.facts:
                sec = r.second.get(_key(e))
                agrees = _second_agrees(e, sec, r.text) if e.kind in ("lab_value", "medicine") else None
                method = "vision" if r.method == "vision" else "text_layer"
                conf = 0.95 if method == "text_layer" else 0.7
                status = "verified" if method == "text_layer" else "uncertain"
                if agrees is True and method == "vision":
                    conf = 0.85                    # still 'uncertain': the quote was checked against the model's own transcript
                if agrees is False:
                    status, conf = "uncertain", 0.4
                    report.second_read_disagreements += 1
                if e.kind in ("lab_value", "medicine") and agrees is None and method == "vision":
                    status = "uncertain"
                fid = make_id("fact", doc_id, p.number, e.kind, e.name, e.value, e.exact_text)
                if any(x.id == fid for x in record.facts):
                    continue
                record.write("facts", [Fact(
                    id=fid, kind=e.kind, name=e.name, value=e.value, unit=e.unit, ref_range=e.ref_range,
                    date=e.date or r.page_date, confidence=conf, status=status, second_read_agrees=agrees,
                    extra=e.extra,
                    source_refs=[SourceRef(document_id=doc_id, page=p.number, exact_text=e.exact_text,
                                           extraction_method=method, reader_run_id=run_id)])], "reader")
                doc_facts.append(e)
        dtype = guess_doc_type("\n".join(all_text), doc_facts)
        quality = "poor" if unreadable_pages else "good"
        record.revise("documents", doc_id, "intake", doc_type=dtype, doc_date=doc_date, scan_quality=quality,
                      read_status="failed" if unreadable_pages == len(pages) and pages else "read")
    if report.unreadable_pages:
        report.notes.append(f"{report.unreadable_pages} page(s) could not be read reliably")
    return report
