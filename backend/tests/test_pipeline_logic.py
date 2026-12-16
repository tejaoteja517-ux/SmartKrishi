"""Offline unit tests for the pure-logic parts of the pipeline (no network, no DB)."""

from datetime import date, timedelta
from types import SimpleNamespace

from app.models import RecordIn
from app.services import composer, ingestion, knowledge, nlu, records, retrieval, verification
from app.services.language import detect_language

TODAY = date(2026, 12, 11)


def rec(**kw):
    base = dict(
        id=1, record_type="price", commodity="Tomato", market="Davangere", verified=True,
        district="Davangere",
        source_name="Agmarknet", source_url="https://agmarknet.gov.in",
        record_date=TODAY, min_price=1200, max_price=2400, modal_price=1800,
        content="Price of Tomato at Davangere APMC", similarity=0.8,
    )
    base.update(kw)
    return base


# ---------------------------------------------------------------- language
def test_language_detection():
    assert detect_language("ದಾವಣಗೆರೆಯಲ್ಲಿ ಟೊಮೆಟೊ ಬೆಲೆ ಎಷ್ಟು?") == "kn"
    assert detect_language("tomato price in davangere") == "en"
    assert detect_language("tomato price in davangere", default="kn") == "kn"
    assert detect_language("123 ???", default="kn") == "kn"


# --------------------------------------------------------------------- nlu
def test_parse_kannada_price_query():
    q = nlu.parse_query("ಇಂದು ದಾವಣಗೆರೆಯಲ್ಲಿ ಟೊಮೆಟೊ ಬೆಲೆ ಎಷ್ಟು?", today=TODAY)
    assert (q.language, q.intent, q.commodity, q.market) == ("kn", "price", "Tomato", "Davangere")
    assert q.target_date == TODAY


def test_parse_english_variants():
    q = nlu.parse_query("When does the auction start in Davanagere?")
    assert q.intent == "auction" and q.market == "Davangere"
    assert nlu.parse_query("arecanut arrival in Shimoga yesterday", today=TODAY).target_date == TODAY - timedelta(days=1)
    assert nlu.parse_query("any government scheme for ragi?").intent == "scheme"
    assert nlu.parse_query("new circular from APMC").intent == "notice"
    assert nlu.parse_query("tomato price in Mysuru").district == "Mysuru"


def test_agricultural_guidance_intents():
    q = nlu.parse_query("ಟೊಮೆಟೊಗೆ ಗೊಬ್ಬರ ಎಷ್ಟು?")
    assert (q.intent, q.commodity) == ("fertilizer", "Tomato")
    assert nlu.parse_query("tomato pest control").intent == "pest"
    assert nlu.parse_query("how to grow paddy").intent == "cultivation"


# ------------------------------------------------------------ verification
def test_verify_accepts_fresh_verified_record():
    q = nlu.parse_query("tomato price davangere")
    v = verification.verify([rec()], q, 0.35, 7, TODAY)
    assert v.ok and len(v.records) == 1


def test_verify_rejects_unverified_stale_lowsim_wrong_crop_empty():
    q = nlu.parse_query("tomato price davangere")
    assert verification.verify([], q, 0.35, 7, TODAY).reason == "no_records"
    assert verification.verify([rec(verified=False)], q, 0.35, 7, TODAY).reason == "unverified"
    assert verification.verify([rec(record_date=TODAY - timedelta(days=30))], q, 0.35, 7, TODAY).reason == "stale"
    assert verification.verify([rec(similarity=0.1)], q, 0.35, 7, TODAY).reason == "low_similarity"
    assert verification.verify([rec(commodity="Onion")], q, 0.35, 7, TODAY).reason == "wrong_entity"
    assert verification.verify([rec(source_name="")], q, 0.35, 7, TODAY).reason == "unverified"


def test_verify_rejects_wrong_market_and_requested_date():
    q = nlu.parse_query("tomato price in Hassan yesterday", today=TODAY)
    assert verification.verify([rec()], q, 0.35, 7, TODAY).reason == "wrong_entity"
    q = nlu.parse_query("tomato price in Davangere yesterday", today=TODAY)
    assert verification.verify([rec()], q, 0.35, 7, TODAY).reason == "wrong_date"
    q = nlu.parse_query("tomato price in Mysuru", today=TODAY)
    assert verification.verify([rec()], q, 0.35, 7, TODAY).reason == "wrong_entity"


def test_retrieve_uses_exact_fallback_when_vector_search_has_no_embedded_records(monkeypatch):
    q = nlu.parse_query("tomato price in Davangere")
    direct = [rec(similarity=1.0)]
    monkeypatch.setattr(retrieval, "get_settings", lambda: SimpleNamespace(top_k=3))
    monkeypatch.setattr(retrieval, "embed_query", lambda _text: [0.0])
    monkeypatch.setattr(retrieval, "_search", lambda *_args: [])
    monkeypatch.setattr(retrieval, "_direct_retrieve", lambda *_args: direct)
    assert retrieval.retrieve(q) is direct


def test_price_retrieval_prefers_district_filtered_database_records(monkeypatch):
    seen = []

    class Query:
        def select(self, *_args):
            return self

        def eq(self, key, value):
            seen.append((key, value))
            return self

        def order(self, *_args, **_kwargs):
            return self

        def limit(self, _count):
            return self

        def execute(self):
            return SimpleNamespace(data=[rec(district="Mandya", market="Mandya")])

    class Database:
        def table(self, _name):
            return Query()

    monkeypatch.setattr(retrieval, "get_supabase", lambda: Database())
    monkeypatch.setattr(retrieval, "get_settings", lambda: SimpleNamespace(top_k=3))
    monkeypatch.setattr(retrieval, "embed_query", lambda *_args: (_ for _ in ()).throw(AssertionError("embedding should not run")))
    q = nlu.parse_query("tomato price")
    q.district = "Mandya"

    rows = retrieval.retrieve(q)

    assert rows[0]["district"] == "Mandya"
    assert ("district", "Mandya") in seen


def test_record_upsert_clears_outdated_embedding_when_reembedding_fails():
    record = RecordIn(
        record_type="price",
        commodity="Tomato",
        market="Davangere",
        record_date=TODAY,
        modal_price=1800,
        source_name="Agmarknet",
    )
    assert records.to_row(record)["embedding"] is None


def test_old_notices_are_not_considered_stale():
    q = nlu.parse_query("ragi notice")
    r = rec(record_type="notice", commodity="Ragi", record_date=TODAY - timedelta(days=60))
    assert verification.verify([r], q, 0.35, 7, TODAY).ok


# ---------------------------------------------------------------- composer
def test_numbers_grounded_guard():
    r = [rec()]
    assert composer.numbers_grounded("Tomato at Davangere on 2026-12-11: Rs 1,800 per quintal.", r)
    assert not composer.numbers_grounded("Tomato will fetch Rs 2,500 per quintal.", r)


def test_template_answers_and_footer():
    en = composer.template_answer([rec()], "price", "en")
    assert "1800" in en and "Davangere" in en
    kn = composer.template_answer([rec()], "price", "kn")
    assert "ಟೊಮೆಟೊ" in kn and "ದಾವಣಗೆರೆ" in kn
    full = composer.compose(kn, [rec()], "kn")
    assert "ಮೂಲ: ಅಗ್ಮಾರ್ಕ್‌ನೆಟ್" in full and "2026-12-11" in full
    assert composer.numbers_grounded(kn, [rec()])


def test_kg_price_unit_is_preserved():
    record = rec(price_unit="Kg")
    answer = composer.template_answer([record], "price", "en")
    assert "per kg" in answer
    assert "per quintal" not in answer
    assert "per kg" in records.build_content(
        RecordIn(
            record_type="price",
            commodity="Tomato",
            market="Davangere",
            modal_price=18,
            price_unit="Kg",
            record_date=TODAY,
            source_name="Agmarknet",
        )
    )


def test_reported_price_without_minimum_or_maximum_is_answered_without_inventing_range():
    record = rec(min_price=None, max_price=None)
    answer = composer.template_answer([record], "price", "en")
    assert "reported price Rs 1800" in answer
    assert "min Rs" not in answer and "max Rs" not in answer
    assert "reported price Rs 1800" in records.build_content(
        RecordIn(
            record_type="price",
            commodity="Tomato",
            market="Davangere",
            modal_price=1800,
            record_date=TODAY,
            source_name="Agmarknet",
        )
    )


def test_fallback_texts_exist_for_both_languages():
    assert "not available" in composer.fallback_text("en")
    assert "ಲಭ್ಯವಿಲ್ಲ" in composer.fallback_text("kn")


# --------------------------------------------------------------- ingestion
def test_ingestion_normalise_valid_and_invalid_rows():
    good = {"state": "Karnataka", "district": "Davangere", "market": "Davanagere", "commodity": "Tomato",
            "variety": "Local", "arrival_date": "10/12/2026", "min_price": "1200", "max_price": "2400", "modal_price": "1800"}
    r = ingestion.normalise(good)
    assert r and r.market == "Davangere" and r.record_date == date(2026, 12, 10) and r.modal_price == 1800
    assert ingestion.normalise({**good, "modal_price": "NA"}) is None
    assert ingestion.normalise({**good, "min_price": "3000"}) is None  # modal outside min/max
    assert ingestion.normalise({**good, "arrival_date": "bad"}) is None


def test_normalise_agmarknet_lastweek_skips_missing_days_and_keeps_source_dates():
    parsed = ingestion.normalise_agmarknet_lastweek(
        {
            "variety": "Davangere APMC - Tomato",
            "2026-12-11": 1400,
            "2026-12-10": "NR",
            "unitOfPrice": "Rs./Quintal",
        },
        "Davangere",
        "Tomato",
        "Davangere",
        "https://agmarknet.gov.in/report",
    )
    assert len(parsed) == 1
    assert parsed[0].record_date == date(2026, 12, 11)
    assert parsed[0].modal_price == 1400
    assert parsed[0].min_price is None and parsed[0].max_price is None
    assert parsed[0].verified and parsed[0].source_name == "Agmarknet"


def test_record_content_includes_kannada_names_for_cross_lingual_match():
    r = RecordIn(record_type="price", commodity="Tomato", market="Davangere", min_price=1, max_price=3,
                 modal_price=2, record_date=TODAY, source_name="Agmarknet")
    text = records.build_content(r)
    assert "ಟೊಮೆಟೊ" in text and "ದಾವಣಗೆರೆ" in text


def test_knowledge_retrieval_has_kannada_and_english_guidance():
    row = knowledge.retrieve("Tomato", "fertilizer")
    assert row and "NPK" in row["fertilizer_en"] and "ನೈಟ್ರೋಜನ್" in row["fertilizer_kn"]
