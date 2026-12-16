"""End-to-end pipeline flow with retrieval, LLM and TTS stubbed out."""
from datetime import date, timedelta

import pytest

from app.services import llm, pipeline, retrieval, speech

REC = dict(id=1, record_type="price", commodity="Tomato", market="Davangere", verified=True,
           district="Davangere",
           source_name="Agmarknet", source_url="https://agmarknet.gov.in", record_date=date.today(),
           min_price=1200, max_price=2400, modal_price=1800, similarity=0.8,
           content="Price of Tomato at Davangere APMC: modal Rs 1800 per quintal")


@pytest.fixture(autouse=True)
def stub(monkeypatch):
    monkeypatch.setattr(speech, "synthesize", lambda text, lang: None)


def test_answered_with_source(monkeypatch):
    monkeypatch.setattr(retrieval, "retrieve", lambda q: [REC])
    monkeypatch.setattr(llm, "generate_answer", lambda *a: "Tomato modal price at Davangere is Rs 1800 per quintal.")
    out = pipeline.answer_question("tomato price in davangere")
    assert out.answered and "Agmarknet" in out.answer and out.sources[0].source_name == "Agmarknet"


def test_no_records_gives_fallback_not_guess(monkeypatch):
    monkeypatch.setattr(retrieval, "retrieve", lambda q: [])
    called = []
    monkeypatch.setattr(llm, "generate_answer", lambda *a: called.append(1) or "Rs 999")
    out = pipeline.answer_question("ಟೊಮೆಟೊ ಬೆಲೆ ಎಷ್ಟು?")
    assert not out.answered and out.reason == "no_records" and out.language == "kn" and not called


def test_unknown_crop_does_not_use_an_unrelated_record(monkeypatch):
    def unexpected_retrieval(q):
        raise AssertionError("retrieval must not run when the crop is unknown")

    monkeypatch.setattr(retrieval, "retrieve", unexpected_retrieval)
    out = pipeline.answer_question("mango price in davangere", want_audio=False)
    assert not out.answered and out.reason == "no_records"


def test_hallucinated_number_is_replaced_by_template(monkeypatch):
    monkeypatch.setattr(retrieval, "retrieve", lambda q: [REC])
    monkeypatch.setattr(llm, "generate_answer", lambda *a: "Tomato price is Rs 5000 per quintal.")
    out = pipeline.answer_question("tomato price in davangere")
    assert out.answered and "5000" not in out.answer and "1800" in out.answer


def test_llm_failure_uses_template(monkeypatch):
    monkeypatch.setattr(retrieval, "retrieve", lambda q: [REC])
    def boom(*a): raise RuntimeError("groq down")
    monkeypatch.setattr(llm, "generate_answer", boom)
    out = pipeline.answer_question("tomato price in davangere")
    assert out.answered and "1800" in out.answer


def test_reported_price_without_range_uses_grounded_template(monkeypatch):
    record = {**REC, "min_price": None, "max_price": None}
    monkeypatch.setattr(retrieval, "retrieve", lambda q: [record])
    monkeypatch.setattr(
        llm,
        "generate_answer",
        lambda *a: (_ for _ in ()).throw(AssertionError("reported prices must use the template")),
    )
    out = pipeline.answer_question("tomato price in davangere", want_audio=False)
    assert out.answered and "reported price Rs 1800" in out.answer
    assert "min Rs" not in out.answer and "max Rs" not in out.answer


def test_kannada_answer_uses_grounded_template_without_llm(monkeypatch):
    monkeypatch.setattr(retrieval, "retrieve", lambda q: [REC])
    monkeypatch.setattr(llm, "generate_answer", lambda *a: (_ for _ in ()).throw(AssertionError("LLM should not run")))
    out = pipeline.answer_question("tomato price in davangere", ui_language="kn")

    assert out.answered and "ಟೊಮೆಟೊ" in out.answer and "ದಾವಣಗೆರೆ" in out.answer
    assert "ಮೂಲ: ಅಗ್ಮಾರ್ಕ್‌ನೆಟ್" in out.answer


def test_today_missing_returns_latest_database_price(monkeypatch):
    yesterday = {**REC, "record_date": date.today() - timedelta(days=1)}
    monkeypatch.setattr(retrieval, "retrieve", lambda q: [yesterday])
    monkeypatch.setattr(llm, "generate_answer", lambda *a: (_ for _ in ()).throw(AssertionError("no LLM")))
    out = pipeline.answer_question("today tomato price in davangere", want_audio=False)
    assert out.answered and out.reason == "today_not_updated"
    assert "Today's price update is not available" in out.answer
    assert str(yesterday["record_date"]) in out.answer


def test_my_apmc_uses_user_district(monkeypatch):
    seen = []

    def retrieve(q):
        seen.append(q.market)
        return [REC]

    monkeypatch.setattr(retrieval, "retrieve", retrieve)
    monkeypatch.setattr(llm, "generate_answer", lambda *a: "Tomato price is Rs 1800 per quintal.")
    out = pipeline.answer_question(
        "today tomato price in my APMC", district="Davangere", want_audio=False
    )
    assert out.answered and seen == ["Davangere"]


def test_explicit_cross_district_query_does_not_change_default_session_district(monkeypatch):
    mysuru_record = {**REC, "market": "Mysuru", "district": "Mysuru"}
    seen = []

    def retrieve(q):
        seen.append((q.market, q.district))
        return [mysuru_record]

    monkeypatch.setattr(retrieval, "retrieve", retrieve)
    monkeypatch.setattr(llm, "generate_answer", lambda *a: "Tomato price is Rs 1800 per quintal.")
    out = pipeline.answer_question(
        "tomato price in Mysuru", district="Mandya", want_audio=False
    )

    assert out.answered
    assert seen == [("Mysuru", "Mysuru")]


def test_query_without_explicit_district_uses_farmer_session_district(monkeypatch):
    mandya_record = {**REC, "market": "Mandya", "district": "Mandya"}
    seen = []

    def retrieve(q):
        seen.append(q.district)
        return [mandya_record]

    monkeypatch.setattr(retrieval, "retrieve", retrieve)
    monkeypatch.setattr(llm, "generate_answer", lambda *a: "Tomato price is Rs 1800 per quintal.")
    out = pipeline.answer_question("tomato price", district="Mandya", want_audio=False)

    assert out.answered
    assert seen == ["Mandya"]


def test_llm_no_answer_token(monkeypatch):
    monkeypatch.setattr(retrieval, "retrieve", lambda q: [REC])
    monkeypatch.setattr(llm, "generate_answer", lambda *a: "NO_ANSWER")
    assert not pipeline.answer_question("tomato price in davangere").answered
