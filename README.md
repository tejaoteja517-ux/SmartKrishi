# Smart Krishi Access

AI-powered, voice-enabled, multilingual (Kannada / English) agricultural market information for Karnataka farmers.
Answers questions on **prices, arrivals, auction timings and government notices** using
Retrieval-Augmented Generation (RAG) over verified data, so every answer carries a **source and update date**
and the system says "not available" instead of guessing.

## System architecture (from the project presentation)

```
 Presentation Layer    React + Vite + Tailwind  ── Farmer UI (voice/text, Kannada/English) · Admin Dashboard
                              │  REST + JWT
 Application Layer     FastAPI
   ├─ Authentication Service   routers/auth.py        Supabase Auth, roles (farmer/admin)
   ├─ Query Processing         routers/query.py       text + voice endpoints
   │     STT  (Whisper via Groq)            services/speech.py
   │     Language ID + NER (crop/market/date/intent)  services/language.py, nlu.py, gazetteer.py
   ├─ RAG Engine               services/retrieval.py  HF multilingual embeddings + pgvector cosine top-k
   │     Verification Check    services/verification.py  verified · sourced · fresh · similar enough
   │     ├─ no verified record → Fallback message (kn/en)          services/composer.py
   │     └─ verified → LLM answer generation (Groq, LangChain)     services/llm.py
   │           + number-grounding guard (rejects invented figures)
   ├─ Schemes knowledge base   services/schemes.py    alias + semantic match, aspect-aware answers
   ├─ Dashboard + CSV import   services/dashboard.py, csv_import.py
   ├─ Response Composer        services/composer.py   adds Source + Updated date
   │     TTS (gTTS, Kannada/English)        services/speech.py
   └─ Admin API + Data Ingestion  routers/admin.py, services/ingestion.py
                              │
 Data Layer            Supabase PostgreSQL + pgvector   supabase/schema.sql
                       profiles · data_sources · market_records(+embedding) · query_logs
                              ▲
 External sources      Agmarknet 2.0 · e-NAM · Karnataka APMC · Govt notices (admin-entered)
```

## Methodology → code

| Step | Methodology | Where |
|---|---|---|
| 1 | Data collection (Agmarknet, e-NAM, APMC, notices) | `services/ingestion.py`, admin "Add record" |
| 2 | Preprocess & normalise (names, dates, units, validity) | `ingestion.normalise`, `gazetteer.py` |
| 3 | Embed & store in vector DB | `records.upsert_records`, `embeddings.py`, `schema.sql` |
| 4 | Voice/text input → speech-to-text | `VoiceButton.jsx`, `speech.transcribe` |
| 5 | Understand query (language, intent, entities) | `nlu.parse_query` |
| 6 | Semantic retrieval (top-k, metadata filters, relaxed fallback) | `retrieval.retrieve` |
| 7 | Verify → generate (or fallback) | `verification.verify`, `llm.generate_answer`, `pipeline.py` |
| 8 | Compose with source/date, text + speech output | `composer.compose`, `speech.synthesize`, `Message.jsx` |

## Setup

### 1. Supabase
1. Create a project, run `supabase/schema.sql` in the SQL editor.
   If `market_records` already exists, run `supabase/migrations/20261214_add_price_unit.sql` first.
2. Copy URL, anon key and **service-role key** (Project settings → API). For quick testing, disable "Confirm email" under Auth.
3. Set `ADMIN_REGISTRATION_SECRET` in `backend/.env` to a private code. The dedicated `/admin/login` page uses this code for administrator registration.
4. Set `FARMER_SESSION_SECRET` to a random secret of at least 32 characters. Farmer phone access is an unverified academic-demo flow, not identity verification; keep administrator access on Supabase Auth.
5. If the database was created from an earlier schema, run `supabase/migrations/20261216_farmer_district_access.sql` in the SQL editor before using the farmer demo login. Fresh databases get the same changes from `supabase/schema.sql`.

### 2. Backend
```bash
cd backend
python -m venv .venv 
pip install -r requirements.txt
copy .env.example .env          # fill Supabase + Groq keys
python seed_demo_data.py      # optional: demo records dated today
uvicorn app.main:app --reload --port 8000
python load_schemes.py        # load the researched government schemes (central + Karnataka)
python import_csv.py your_prices.csv --dry-run   # check your CSV, then run again without --dry-run
pytest                        # offline tests
```
- Groq key: console.groq.com (LLM + Whisper). The admin Agmarknet sync uses the official Agmarknet 2.0 last-week report and does not require a data.gov.in key.
- First embedding call downloads the multilingual MiniLM model (~470 MB).
- Kannada voice input uses browser speech recognition when available; MediaRecorder + the existing Groq Whisper endpoint is the fallback. Recognized text is placed in the input for editing before sending.

### 3. Frontend
```bash
cd frontend
npm install
npm run dev                   # http://localhost:5173 (proxies /api → :8000)
```

### 4. Make yourself an admin
Register in the app, then in Supabase SQL editor:
```sql
update public.profiles set role = 'admin' where id = (select id from auth.users where email = 'you@example.com');
```
Admin dashboard → Sources → **Sync Agmarknet now**, or add records manually.
The sync imports real reported prices for the latest week available for five supported Karnataka markets and six common crops. It preserves Agmarknet's dates and skips missing prices; it does not fill unavailable days with sample values.


## Farmer dashboard, government schemes and CSV import

**Dashboard** (`/dashboard`, API `/api/dashboard/*`): the farmer picks **district, APMC, crop, date and number of days** (3 / 7 / 14 / 30). It shows the latest modal / min / max price with change from the previous day, a price trend with the min-max band, daily arrivals, a comparison of APMCs, and a table of daily prices. Days with no data show as gaps instead of being filled in. Data older than the selected date is clearly marked ("3 days old").

**Government schemes** (`/schemes`, and the chatbot): 15 schemes in `backend/data/schemes_seed.json`, each with benefits, who can apply, how to apply, documents, official website and the source it was taken from.
- *Approved* (10): PM-KISAN, PMFBY crop insurance, Kisan Credit Card, Agriculture Infrastructure Fund, e-NAM, SMAM farm machinery, PM-KUSUM solar pumps, PM-AASHA / MSP procurement, Raitha Vidya Nidhi, Raita Siri.
- *Drafts* (5, not shown or answered until an admin completes and approves them): PM Kisan Maandhan pension, Karnataka zero-interest crop loans, Krishi Bhagya, Krishi Yantra Dhare, Surya Raitha.
- Every record only contains facts read from an official page (PIB, PM-KISAN, AIF, e-NAM, PM-KUSUM, myScheme, Karnataka Department of Agriculture). A field that could not be confirmed is left empty, the app says "not in our verified data yet" and links to the official website, and the admin sees what to confirm under **Admin > Schemes**.
- Questions such as "PM-KISAN eligibility", "ಬೆಳೆ ವಿಮೆ ಹೇಗೆ ಅರ್ಜಿ ಹಾಕಬೇಕು" or "documents for kisan credit card" are matched by scheme name and aspect (benefits / eligibility / apply / documents). Unnamed questions ("any loan scheme?") list the closest schemes.

**CSV import** (Admin > Import CSV, or `python import_csv.py file.csv`): columns are matched by name (Agmarknet / data.gov.in exports work unchanged). Required: market, commodity, date, modal price. Optional: state, district, variety, min, max, arrivals. Prices are Rs per quintal; an arrivals column is read as quintals (tonnes if the header says so). Non-Karnataka rows are skipped; unreadable dates, zero prices, modal outside min-max and duplicates are rejected and listed. "Check only" validates without storing. Only the latest 14 days are embedded for the chatbot; all rows feed the dashboard.

**Admin crop-price records**: add, edit, filter and delete price records. Price unit can be Quintal or Kg. Duplicate crop/market/date/variety records are rejected; invalid ranges and non-positive prices are rejected by the API.

Run the new SQL at the end of `supabase/schema.sql` (schemes table, `match_schemes`, `dashboard_options`) if you already ran the first version.

## Design decisions
- **No verified record → no answer.** Records must be verified, sourced, dated, similar enough, and (for prices/arrivals) at most `MAX_PRICE_AGE_DAYS` old.
- **Hallucination guard.** Any number in the LLM output not present in the retrieved records causes a deterministic templated answer to be used instead. The same template is used if Groq is down.
- **Cross-lingual retrieval.** Stored text contains English and Kannada crop/market names, so Kannada questions match English feeds.
- **Audio failures degrade gracefully:** if TTS is unavailable the text answer is still returned.

## Limitations
- Whisper Kannada accuracy varies with dialect and noise; users can always type.
- Gazetteer covers 19 crops and 18 APMC yards; extend `services/gazetteer.py`.
- gTTS needs internet; swap `speech.synthesize` for an offline engine if required.
- Embedding/LLM/STT/TTS and Supabase calls were not exercised end-to-end here (they need your keys); the pipeline logic is covered by offline tests with those services stubbed.
