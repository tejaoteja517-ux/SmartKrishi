"""Offline tests: scheme matching/answers, CSV import, dashboard aggregation."""
from datetime import date

import pytest

from app.services import composer, csv_import, dashboard, llm, nlu, pipeline, schemes, speech

# ------------------------------------------------------------------ schemes
SEED = {s["id"]: s for s in schemes.load_seed()}


def test_seed_is_well_formed_and_honest():
    assert len(SEED) >= 10
    for s in SEED.values():
        assert s["source_name"] and s["last_checked"] and s["name_kn"]
        if s["verified"]:
            # a verified scheme must state at least its benefits or eligibility
            assert s["benefits"] or s["eligibility"], s["id"]
        else:
            assert s["review_notes"], f"draft {s['id']} must say what is missing"
    assert {"central", "state"} == {s["level"] for s in SEED.values()}
    assert any(s["level"] == "state" and s["verified"] for s in SEED.values())
    assert {
        scheme_id for scheme_id, scheme in SEED.items() if scheme["verified"]
    } <= set(schemes.load_kannada())


@pytest.mark.parametrize("text,sid,aspect", [
    ("What is the eligibility for PM-KISAN?", "pm-kisan", "eligibility"),
    ("ಬೆಳೆ ವಿಮೆ ಹೇಗೆ ಅರ್ಜಿ ಹಾಕಬೇಕು", "pmfby", "apply"),
    ("documents needed for kisan credit card", "kcc", "documents"),
    ("subsidy on solar pump", "pm-kusum", "benefits"),
    ("ರೈತ ಸಿರಿ ಯೋಜನೆ", "raita-siri", "general"),
    ("ragi msp", "pm-aasha", "general"),
    ("farm pond subsidy", "ka-krishi-bhagya", "benefits"),
])
def test_named_scheme_questions(text, sid, aspect):
    q = nlu.parse_query(text)
    assert (q.intent, q.scheme_id, q.aspect) == ("scheme", sid, aspect)


def test_price_questions_are_not_hijacked_by_scheme_aliases():
    for t in ["tomato price in davangere", "ರಾಗಿ ಬೆಲೆ ಎಷ್ಟು", "passed price of onion", "ragi price hassan"]:
        assert nlu.parse_query(t).intent == "price", t
    assert nlu.parse_query("any loan scheme for farmers?").intent == "scheme"


def test_template_answer_states_missing_details_instead_of_inventing():
    s = {**SEED["pmfby"], "similarity": 1}
    apply_kn = schemes.template_answer(s, "apply", "kn")
    assert "ಲಭ್ಯವಿಲ್ಲ" not in apply_kn  # uses its own wording
    assert schemes.LABEL["kn"]["missing"] in apply_kn and "pmfby.gov.in" in apply_kn
    ben = schemes.template_answer(s, "benefits", "en")
    assert "2%" in ben and "1.5%" in ben and "5%" in ben


def test_scheme_speech_text_includes_kannada_details():
    text = schemes.speech_text(schemes.localize_scheme(SEED["pm-kisan"]), "kn")
    assert "ಪಿಎಂ-ಕಿಸಾನ್" in text
    assert "ವರ್ಷಕ್ಕೆ ರೂ. 6,000" in text
    assert "ಯಾರು ಅರ್ಜಿ ಸಲ್ಲಿಸಬಹುದು" in text
    assert "https://pmkisan.gov.in/" in text
    assert "ಪರಿಶೀಲಿಸಿದ ದಿನಾಂಕ" in text


def test_context_marks_missing_fields_for_the_llm():
    ctx = schemes.context_text(SEED["smam"], "apply")
    assert "NOT AVAILABLE" in ctx and "60%" not in ctx.split("HOW TO APPLY")[0].replace("SUMMARY", "")


def _flow(monkeypatch, text, llm_text=None, rows=None):
    monkeypatch.setattr(speech, "synthesize", lambda *a: None)
    monkeypatch.setattr(schemes, "retrieve_schemes",
                        lambda sid, t, k=3: rows if rows is not None else [{**SEED[sid], "similarity": 1.0}] if sid else [])
    if llm_text is None:
        def boom(*a): raise RuntimeError("down")
        monkeypatch.setattr(llm, "generate_scheme_answer", boom)
    else:
        monkeypatch.setattr(llm, "generate_scheme_answer", lambda *a: llm_text)
    return pipeline.answer_question(text)


def test_scheme_answer_has_source_and_checked_date(monkeypatch):
    out = _flow(monkeypatch, "PM-KISAN benefits", "Rs 6,000 per year in three instalments.")
    assert out.answered and out.intent == "scheme" and "Source:" in out.answer and "2026-12-12" in out.answer
    assert out.sources[0].source_url == "https://pmkisan.gov.in/"


def test_scheme_llm_failure_uses_template(monkeypatch):
    out = _flow(monkeypatch, "KCC interest rate benefits")
    assert out.answered and "4%" in out.answer


def test_kannada_ui_query_keeps_kannada_for_english_scheme_name(monkeypatch):
    out = _flow(monkeypatch, "PM-KISAN ಅರ್ಹತೆ ಏನು?")
    assert out.answered and "ಭೂಮಿ ಹೊಂದಿರುವ ರೈತ ಕುಟುಂಬಗಳು" in out.answer
    assert "Landholding farmer families" not in out.answer
    assert "ಮೂಲ: ಪಿಎಂ-ಕಿಸಾನ್" in out.answer


def test_scheme_hallucinated_number_is_replaced(monkeypatch):
    out = _flow(monkeypatch, "PM-KISAN benefits", "You get Rs 9,999 every month.")
    assert "9,999" not in out.answer and "6,000" in out.answer


def test_unverified_draft_scheme_is_not_answered(monkeypatch):
    draft = {**SEED["pm-kmy"], "similarity": 1.0}
    out = _flow(monkeypatch, "PM Kisan Maandhan pension eligibility", "Rs 3,000 pension", rows=[draft])
    assert not out.answered and out.reason == "unverified"
    assert "Raitha Samparka Kendra" in out.answer


def test_unnamed_scheme_question_lists_matches(monkeypatch):
    rows = [{**SEED[i], "similarity": .6} for i in ("kcc", "pmfby", "aif")]
    out = _flow(monkeypatch, "is there any loan scheme for farmers", rows=rows)
    assert out.answered and "Kisan Credit Card" in out.answer and "Ask about any one" in out.answer


def test_scheme_text_fallback_does_not_return_unrelated_records(monkeypatch):
    class Query:
        def select(self, *_):
            return self

        def eq(self, *_):
            return self

        def limit(self, *_):
            return self

        def execute(self):
            class Result:
                data = [{**SEED["pm-kisan"]}]
            return Result()

    class Database:
        def table(self, *_):
            return Query()

    def no_embeddings(*_):
        raise RuntimeError("embeddings unavailable")

    monkeypatch.setattr(schemes, "get_supabase", lambda: Database())
    monkeypatch.setattr(schemes, "embed_query", no_embeddings)
    assert schemes.search_schemes("government scheme for mango") == []


# ---------------------------------------------------------------------- CSV
CSV = """State,District,Market,Commodity,Variety,Grade,Arrival_Date,Min_Price,Max_Price,Modal_Price
Karnataka,Davangere,Davanagere,Tomato,Local,FAQ,10/12/2026,1200,2400,1800
Karnataka,Davangere,Davanagere,Tomato,Local,FAQ,11/12/2026,1300,2500,1900
Karnataka,Davangere,Davanagere,Tomato,Local,FAQ,11/12/2026,1300,2500,1900
Karnataka,Hassan,Hassan,Ragi,Ragi,FAQ,11/12/2026,3000,4000,3600
Karnataka,Hassan,Hassan,Ragi,Ragi,FAQ,not-a-date,3000,4000,3600
Karnataka,Hassan,Hassan,Ragi,Ragi,FAQ,11/12/2026,3000,4000,9999
Kerala,Kochi,Kochi,Banana,Nendran,FAQ,11/12/2026,3000,4000,3600
Karnataka,Hassan,Hassan,Onion,Local,FAQ,11/12/2026,0,0,0
"""


def test_csv_import_maps_columns_and_rejects_bad_rows():
    recs, rep = csv_import.parse_csv(CSV.encode(), "Agmarknet")
    assert rep["price_records"] == 3 and len(recs) == 3
    assert rep["skipped_other_state"] == 1 and rep["rejected"] == 4
    assert rep["date_min"] == "2026-12-10" and rep["date_max"] == "2026-12-11"
    assert recs[0].market == "Davangere" and recs[0].district == "Davangere" and recs[0].source_name == "Agmarknet"
    assert any("duplicate" in p for p in rep["problems"]) and any("unreadable date" in p for p in rep["problems"])
    assert any("outside min" in p for p in rep["problems"])


def test_csv_other_headers_delimiters_and_arrivals_in_tonnes():
    text = "Mandi Name;Crop;Date;Min Price;Max Price;Modal Price;Arrivals (Tonnes)\nHubli;Onion;2026-12-11;1000;2000;1500;12\n"
    recs, rep = csv_import.parse_csv(text.encode("utf-8-sig"), only_state=None)
    assert [r.record_type for r in recs] == ["price", "arrival"]
    assert recs[1].arrival_qty == 120  # tonnes -> quintals
    assert recs[0].market == "Hubballi"


def test_csv_missing_required_column_gives_clear_message():
    recs, rep = csv_import.parse_csv(b"foo,bar\n1,2\n")
    assert recs == [] and "Missing required column" in rep["problems"][0]


# ---------------------------------------------------------------- dashboard
def row(d, market, modal, lo=None, hi=None, rtype="price", **kw):
    return dict(record_type=rtype, commodity="Tomato", market=market, district="Davangere", variety="",
                min_price=lo, max_price=hi, modal_price=modal, record_date=d, **kw)


def test_dashboard_aggregate_series_latest_and_markets():
    rows = [
        row("2026-12-10", "Davangere", 1800, 1200, 2400),
        row("2026-12-11", "Davangere", 1900, 1300, 2500),
        row("2026-12-11", "Harihar", 1700, 1100, 2300),
        row("2026-12-12", "Davangere", 2000, 1400, 2600),
        row("2026-12-12", "Davangere", None, rtype="arrival", arrival_qty=840),
        row("2026-12-12", "Davangere", None, rtype="arrival", arrival_qty=840),  # repeat must not double count
        row("2026-11-01", "Davangere", 100),  # outside window
    ]
    out = dashboard.aggregate(rows, date(2026, 12, 12), 7)
    assert out["start_date"] == "2026-12-06" and len(out["series"]) == 7
    by = {s["date"]: s for s in out["series"]}
    assert by["2026-12-11"]["modal"] == 1800.0 and by["2026-12-11"]["markets"] == 2  # average of 1900 and 1700
    assert by["2026-12-12"]["arrival"] == 840.0 and by["2026-12-07"]["modal"] is None
    lt = out["latest"]
    assert lt["date"] == "2026-12-12" and lt["modal"] == 2000.0 and lt["change"] == 200.0 and lt["prev_date"] == "2026-12-11"
    assert lt["change_pct"] == 11.1 and lt["days_old"] == 0
    assert [m["market"] for m in out["markets"]] == ["Davangere", "Harihar"]


def test_dashboard_no_data_and_stale_data():
    assert dashboard.aggregate([], date(2026, 12, 12), 7)["has_data"] is False
    out = dashboard.aggregate([row("2026-12-09", "Davangere", 1800, 1, 2)], date(2026, 12, 12), 7)
    assert out["latest"]["days_old"] == 3 and out["latest"]["change"] is None


def test_dashboard_options_tree():
    rows = [
        dict(district="Davangere", market="Davangere", commodity="Tomato", min_date="2026-12-01", max_date="2026-12-12"),
        dict(district="Davangere", market="Harihar", commodity="Onion", min_date="2026-12-03", max_date="2026-12-10"),
        dict(district="Hassan", market="Hassan", commodity="Tomato", min_date="2026-11-20", max_date="2026-12-11"),
    ]
    o = dashboard.build_options(rows)
    assert [d["name"] for d in o["districts"]] == ["Davangere", "Hassan"]
    assert o["districts"][0]["markets"][1] == {"name": "Harihar", "crops": ["Onion"]}
    assert o["crops"] == ["Onion", "Tomato"] and o["latest_date"] == "2026-12-12"
    assert o["crop_dates"]["Tomato"] == {"min": "2026-11-20", "max": "2026-12-12"}


