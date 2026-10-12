"""Medical images as evidence: upload checks, the observation-first record, the cross-check against the person's
words, the Gemini request shape, the privacy rules and the final quality gate. Fictional bytes only."""

import base64
import hashlib
import json
from typing import Any

import pytest
from pydantic import SecretStr

from app.ai.gateway import AIGateway, GatewayConfig, GatewayRequest, PromptSegment
from app.ai.providers.fake import FakeProvider
from app.ai.providers.gemini import GeminiProvider
from app.ai.registry import ModelRegistry
from app.ai.types import ChatMessage, GatewayError, ImagePart, ModelRequest
from app.docintel.validate import MAX_BYTES, sniff_mime, validate_upload
from app.orchestration import image_crosscheck as xc
from app.orchestration import image_evidence as ie
from tests.ai_support import REGISTRY_FILE, Summary
from tests.image_support import analysis, heic, jpeg, png, webp

pytestmark = pytest.mark.anyio


def out(**kw: Any) -> ie.ImageAnalysisOutput:
    return ie.ImageAnalysisOutput.model_validate(analysis(**kw))


def checked(**kw: Any) -> ie.ImageEvidence:
    return ie.validate(out(**kw), image_id="IMG-001", doc_id="d1", mime_type="image/png")


# ── upload: the formats that are really accepted ────────────────────────────────────────────────────
@pytest.mark.parametrize(
    ("data", "mime"),
    [
        (jpeg(), "image/jpeg"),
        (png(), "image/png"),
        (webp(), "image/webp"),
        (heic(), "image/heic"),
        (heic(brand=b"mif1"), "image/heif"),
    ],
)
async def test_every_supported_image_type_is_recognised_from_its_bytes_and_accepted(
    data: bytes, mime: str
) -> None:
    assert sniff_mime(data[:1024]) == mime
    result = await validate_upload(data, mime)
    assert result.verdict == "ok" and result.mime_type == mime and result.note is None


async def test_an_unsupported_type_is_refused_with_a_plain_note() -> None:
    result = await validate_upload(b"GIF89a" + b"x" * 200, "image/gif")
    assert result.verdict == "rejected" and "JPG, PNG, WEBP, HEIC or HEIF" in (result.note or "")


@pytest.mark.parametrize(
    ("data", "mime"),
    [
        (png()[:-12], "image/png"),  # cut short: no end marker
        (png()[:20], "image/png"),
        (jpeg()[:-2], "image/jpeg"),  # no end of image
        (webp()[:-25], "image/webp"),  # the container says it is longer than the file
        (heic()[:30], "image/heic"),
    ],
)
async def test_a_damaged_image_is_refused_before_any_analysis(data: bytes, mime: str) -> None:
    result = await validate_upload(data, mime)
    assert result.verdict == "rejected" and "may be damaged" in (result.note or "")


async def test_an_oversized_or_mislabelled_image_is_refused() -> None:
    big = await validate_upload(jpeg() + b"0" * MAX_BYTES, "image/jpeg")
    assert big.verdict == "rejected" and "20 MB" in (big.note or "")
    wrong = await validate_upload(png(), "image/jpeg")
    assert wrong.verdict == "rejected" and "does not match" in (wrong.note or "")


# ── the observation record ──────────────────────────────────────────────────────────────────────────
def test_supported_observations_are_kept_as_observations_with_their_limits() -> None:
    ev = checked(
        observations=(
            ("The photograph appears to show redness around the wound.", "moderate"),
            ("A dressing appears to be visible.", "high"),
        ),
        limitations=("The exact size cannot be judged from a photograph.",),
    )
    assert ev.status == "ok" and ev.image_type == "wound" and ev.quality.rating == "adequate"
    assert [o.id for o in ev.observations] == ["obs1", "obs2"]
    assert all(o.kind == "observation" for o in ev.observations)
    assert ev.limitations == ["The exact size cannot be judged from a photograph."]
    assert ev.dropped == {}


@pytest.mark.parametrize(
    ("text", "code"),
    [
        ("This confirms cellulitis of the leg.", "diagnosis"),
        ("The image shows pneumonia.", "diagnosis"),
        ("The diagnosis is a fracture.", "diagnosis"),
        ("The wound is approximately 3 cm wide.", "measurement"),
        ("It is definitely infected.", "certainty"),
        ("You should start antibiotics for this wound.", "advice"),
        ("Stop taking the tablets.", "unsafe_wording"),
        ("The wound heals well.", "not_observational"),
        ("The name on the label is clear.", "identifying_detail"),
    ],
)
def test_a_sentence_that_is_not_a_safe_observation_is_dropped_and_counted_by_code(
    text: str, code: str
) -> None:
    ev = checked(observations=((text, "high"), ("Redness appears visible near the edge.", "low")))
    assert [o.text for o in ev.observations] == ["Redness appears visible near the edge."]
    assert ev.dropped == {code: 1}
    assert text not in json.dumps(ev.model_dump(mode="json")), (
        "a refused sentence is never kept, not even as text"
    )


def test_an_uncertain_hedged_description_is_kept() -> None:
    text = "The photograph may show a small area of swelling, but the angle makes this hard to judge."
    assert ie.claim_problem(text) is None


def test_insufficient_quality_keeps_no_observation_and_says_so() -> None:
    ev = checked(
        quality="insufficient",
        observations=(("The photograph appears to show a large red area.", "low"),),
        quality_limits=("The image is very blurry.",),
    )
    assert ev.observations == [] and ev.dropped == {"insufficient_quality": 1}
    assert ev.limitations[0] == "The image quality is insufficient for reliable assessment."


def test_an_uncertain_classification_is_never_guessed() -> None:
    ev = checked(image_type="xray", classification="low", observations=())
    assert ev.image_type == "unknown" and ev.classification_confidence == "low"
    assert any("type of image" in x for x in ev.limitations)


def test_observations_are_capped_and_deduplicated() -> None:
    many = tuple(
        (f"Redness appears visible in area number {i}.", "low") for i in range(ie.MAX_OBSERVATIONS + 3)
    )
    ev = checked(observations=(*many, many[0]))
    assert (
        len(ev.observations) == ie.MAX_OBSERVATIONS
        and ev.dropped["over_limit"] == 3
        and ev.dropped["duplicate"] == 1
    )


def test_only_a_confident_photo_of_a_report_is_transcribed() -> None:
    good = out(image_type="report_photo", observations=(), transcribed_text="HbA1c 8.2 %")
    assert ie.transcript_of(good) == "HbA1c 8.2 %"
    assert ie.validate(good, image_id="IMG-001", doc_id="d", mime_type="image/png").transcribed
    assert ie.transcript_of(out(image_type="wound", transcribed_text="HbA1c 8.2 %")) == ""
    assert (
        ie.transcript_of(out(image_type="report_photo", quality="insufficient", transcribed_text="x")) == ""
    )


def test_the_observation_page_and_facts_quote_each_other() -> None:
    ev = checked(observations=(("Redness appears visible near the edge.", "moderate"),))
    page = ie.render_page(ev)
    (fact,) = ie.observation_facts(ev, "d1", "d1")
    assert fact.source.snippet in page and fact.category == "imaging_finding" and fact.source.page == 1
    assert fact.text.startswith("IMG-001 (wound photograph):")


def test_a_failed_image_is_recorded_with_a_fixed_code_and_no_observation() -> None:
    ev = ie.failed(image_id="IMG-002", doc_id="d", mime_type="image/png", code="schema_validation_failed")
    assert ev.status == "failed" and ev.observations == [] and ev.reason_code == "schema_validation_failed"
    assert ev.limitations == ["Image analysis could not be completed for IMG-002."]
    assert (
        ie.failed(image_id="i", doc_id="d", mime_type="m", code="Bad code!").reason_code
        == "image_analysis_failed"
    )


async def test_a_vision_failure_becomes_a_failed_record_never_an_exception() -> None:
    from app.ai.types import CallContext
    from tests.ai_support import make_gateway

    gw, _, _, _ = make_gateway(FakeProvider(responder=lambda _: "not json at all"))
    ev, transcript = await ie.analyze(
        gw, data=png(), mime_type="image/png", image_id="IMG-001", doc_id="d", context=CallContext()
    )
    assert ev.status == "failed" and ev.reason_code == "schema_validation_failed" and transcript == ""
    unsupported, _ = await ie.analyze(
        gw, data=b"x", mime_type="image/gif", image_id="IMG-002", doc_id="d", context=CallContext()
    )
    assert unsupported.reason_code == "unsupported_image_type"


# ── what the person wrote against what an image appears to show ─────────────────────────────────────
def test_negation_and_appearance_are_read_separately() -> None:
    assert set(xc.negated_in("There is no discharge. I have no swelling or bleeding.")) == {
        "discharge",
        "swelling",
        "bleeding",
    }
    assert xc.shown_in("Some material near the wound appears visible and may be discharge.") == {"discharge"}
    assert xc.shown_in("No visible discharge is seen.") == set(), (
        "an observation that says it is absent does not count"
    )


def test_a_contradiction_is_surfaced_not_resolved() -> None:
    found = xc.crosscheck(
        "The wound looks fine. There is no discharge.",
        [xc.Observation("f1", "IMG-001", "Some material appears visible and may be discharge.")],
    )
    assert [(f.kind, f.sign) for f in found] == [("contradiction", "discharge")]
    assert found[0].patient_sentence == "There is no discharge."


def test_two_sources_pointing_the_same_way_is_a_reinforcement() -> None:
    found = xc.crosscheck(
        "The wound is getting worse.",
        [xc.Observation("f1", "IMG-001", "Redness appears visible at the edge.")],
    )
    assert [(f.kind, f.sign) for f in found] == [("reinforcement", "redness")]


def test_nothing_is_claimed_when_either_side_is_silent() -> None:
    assert xc.crosscheck("", [xc.Observation("f", "IMG-001", "Redness appears visible.")]) == []
    assert xc.crosscheck("There is no discharge.", []) == []
    assert (
        xc.crosscheck(
            "There is no discharge.", [xc.Observation("f", "IMG-001", "A dressing appears visible.")]
        )
        == []
    )


# ── the Gemini request, privacy and the gateway ─────────────────────────────────────────────────────
def test_images_ride_on_the_last_user_turn_as_inline_data_and_never_show_in_a_repr() -> None:
    data = png()
    provider = GeminiProvider(SecretStr("test-key"), expected_model="gemini-3.1-flash-lite")
    request = ModelRequest(
        model="gemini-3.1-flash-lite",
        messages=(ChatMessage("system", "Describe."), ChatMessage("user", "Look.")),
        images=(ImagePart("image/png", data),),
    )
    payload = provider.build_payload(request)
    parts = payload["contents"][-1]["parts"]
    assert parts[0] == {"text": "Look."}
    assert parts[1]["inlineData"]["mimeType"] == "image/png"
    assert base64.b64decode(parts[1]["inlineData"]["data"]) == data
    assert provider.supports_images is True
    assert base64.b64encode(data).decode() not in repr(request) and "images" in repr(request)
    assert str(data) not in repr(ImagePart("image/png", data))


def test_a_text_only_request_is_unchanged() -> None:
    provider = GeminiProvider(SecretStr("test-key"))
    payload = provider.build_payload(ModelRequest(model="m", messages=(ChatMessage("user", "Hello"),)))
    assert payload["contents"] == [{"role": "user", "parts": [{"text": "Hello"}]}]


async def test_an_image_is_only_ever_sent_while_the_deployment_is_synthetic_only() -> None:
    registry = ModelRegistry.from_file(REGISTRY_FILE)
    request = GatewayRequest(
        schema=Summary,
        system="s",
        segments=[PromptSegment("look", "template")],
        task="image_analysis",
        images=(ImagePart("image/png", png()),),
    )
    real = AIGateway(FakeProvider(), registry, config=GatewayConfig(data_mode="real_data"))
    with pytest.raises(GatewayError) as err:
        await real.invoke(request)
    assert err.value.code == "images_need_synthetic_data"


async def test_a_provider_that_cannot_take_images_is_never_given_one() -> None:
    class TextOnly(FakeProvider):
        supports_images = False

    registry = ModelRegistry.from_file(REGISTRY_FILE)
    gw = AIGateway(TextOnly(), registry, config=GatewayConfig())
    request = GatewayRequest(
        schema=Summary,
        system="s",
        segments=[PromptSegment("look", "template")],
        task="image_analysis",
        images=(ImagePart("image/png", png()),),
    )
    with pytest.raises(GatewayError) as err:
        await gw.invoke(request)
    assert err.value.code == "model_not_configured"


async def test_the_image_bytes_reach_the_adapter_but_not_the_ledger_or_logs(
    caplog: pytest.LogCaptureFixture,
) -> None:
    from tests.ai_support import GOOD, make_gateway

    data = png(9)
    provider = FakeProvider(responder=lambda _: GOOD)
    gw, provider, sink, _ = make_gateway(provider)
    with caplog.at_level("DEBUG"):
        await gw.invoke(
            GatewayRequest(
                schema=Summary,
                system="s",
                segments=[PromptSegment("look", "template")],
                task="image_analysis",
                images=(ImagePart("image/png", data),),
            )
        )
    assert provider.requests[0].images[0].data == data
    everything = caplog.text + repr(sink.records) + repr(sink.__dict__)
    assert (
        hashlib.sha256(data).hexdigest() not in everything
        and base64.b64encode(data).decode() not in everything
    )


def test_the_specialist_registry_is_still_exactly_51() -> None:
    from app.agents.registry import SpecialtyRegistry

    assert len(SpecialtyRegistry.from_file().enabled_ids()) == 51


# ── classification and quality, one by one ──────────────────────────────────────────────────────────
# a photographed prescription is kept only with a readable medicine (see test_prescription_photo.py)
@pytest.mark.parametrize("kind", [k for k in ie.TYPE_LABEL if k != "prescription_photo"])
def test_every_image_type_is_kept_with_its_plain_label_and_asks_a_fitting_question(kind: str) -> None:
    from app.orchestration.journey_questions import _IMAGE_ASK

    ev = checked(image_type=kind, observations=(("Something appears visible in the image.", "low"),))
    assert ev.image_type == kind and ev.label == ie.TYPE_LABEL[kind]
    page = ie.render_page(ev)
    assert f"IMG-001 ({ie.TYPE_LABEL[kind]}) observation 1:" in page
    assert _IMAGE_ASK.get(kind, _IMAGE_ASK["unknown"]).endswith("?")


@pytest.mark.parametrize(
    ("rating", "limit"),
    [
        ("adequate", ()),
        ("limited", ("The image is blurry.",)),
        ("limited", ("The lighting is poor and part of the image is dark.",)),
        ("limited", ("The area is cropped, so the surrounding skin is not visible.",)),
        ("insufficient", ("The image is too small to see the area.",)),
    ],
)
def test_image_quality_and_what_limits_it_are_recorded_exactly_as_rated(
    rating: str, limit: tuple[str, ...]
) -> None:
    ev = checked(
        quality=rating,
        quality_limits=limit,
        observations=(("Redness appears visible near the edge.", "low"),),
        limitations=(),
    )
    assert ev.quality.rating == rating
    assert ev.quality.limitations == [x for x in limit]
    if rating == "insufficient":
        assert ev.observations == [] and ev.limitations[0].startswith("The image quality is insufficient")
    else:
        assert len(ev.observations) == 1


# ── printed marks (case report): a bad or partial mark never fails the stage ─────────────────────────────────────
def _marks_response(**marks: object) -> dict[str, object]:
    return {
        "image_type": "xray",
        "classification_confidence": "high",
        "quality": {"rating": "adequate", "limitations": []},
        "observations": [{"text": "The image appears to show two views of a hand.", "confidence": "high"}],
        "limitations": [],
        "marks": marks,
    }


def _validated(payload: dict[str, object]):  # type: ignore[no-untyped-def]
    from app.orchestration import image_evidence as ie

    out = ie.ImageAnalysisOutput.model_validate(payload)  # the shape a provider returns, nulls included
    return ie.validate(out, image_id="IMG-001", doc_id="d1", mime_type="image/png")


def test_marks_with_null_fields_from_a_strict_json_provider_are_kept_without_the_nulls() -> None:
    ev = _validated(
        _marks_response(
            name_present=False,
            name_initials=None,
            date_text="14-Sep-2026",
            side_marker="right",
            views_visible=None,
        )
    )
    assert ev.marks is not None
    assert (
        ev.marks.date_text == "14-Sep-2026"
        and ev.marks.name_initials is None
        and ev.marks.views_visible is None
    )


def test_a_bad_mark_is_dropped_and_the_image_evidence_still_validates() -> None:
    # an unreadable date, a long "name", and a view count are all cleaned; nothing raises
    ev = _validated(
        _marks_response(
            name_present=True,
            name_initials="123456",
            date_text="not a date",
            side_marker="unclear",
            views_visible=2,
        )
    )
    assert ev.status == "ok" and ev.marks is not None
    assert ev.marks.name_initials is None and ev.marks.date_text is None and ev.marks.views_visible == 2


def test_marks_that_say_nothing_are_not_stored() -> None:
    ev = _validated(_marks_response(name_present=False, side_marker="unclear"))
    assert ev.status == "ok" and ev.marks is None


def test_an_invalid_marks_object_is_dropped_by_the_builder_not_the_stage(monkeypatch, caplog) -> None:  # type: ignore[no-untyped-def]
    from app.orchestration import image_evidence as ie

    def boom(**_: object) -> None:
        raise ValueError("bad")

    monkeypatch.setattr(ie, "ImageMarks", boom)
    with caplog.at_level("WARNING"):
        ev = _validated(_marks_response(name_present=True, name_initials="AB", side_marker="left"))
    assert ev.status == "ok" and ev.marks is None
    assert "image_marks_invalid" in caplog.text
