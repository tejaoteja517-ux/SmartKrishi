-- Smart Krishi Access: Data Layer (Supabase PostgreSQL + pgvector)
-- Run this in the Supabase SQL editor.

create extension if not exists vector;

-- ---------------------------------------------------------------- profiles
create table if not exists public.profiles (
  id uuid primary key references auth.users(id) on delete cascade,
  full_name text,
  district text,
  preferred_language text not null default 'kn' check (preferred_language in ('kn','en')),
  role text not null default 'farmer' check (role in ('farmer','admin')),
  created_at timestamptz not null default now()
);

-- Demo farmer access is intentionally not phone-verified. Keep these records
-- separate from Supabase Auth identities and never expose phone numbers in APIs.
create table if not exists public.farmers (
  id uuid primary key default gen_random_uuid(),
  full_name text not null,
  district text not null,
  phone text not null unique,
  preferred_language text not null default 'kn' check (preferred_language in ('kn','en')),
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create or replace function public.handle_new_user() returns trigger
language plpgsql security definer set search_path = public as $$
begin
  insert into public.profiles (id, full_name, district, preferred_language)
  values (
    new.id,
    new.raw_user_meta_data->>'full_name',
    new.raw_user_meta_data->>'district',
    coalesce(new.raw_user_meta_data->>'preferred_language', 'kn')
  );
  return new;
end $$;

drop trigger if exists on_auth_user_created on auth.users;
create trigger on_auth_user_created after insert on auth.users
  for each row execute function public.handle_new_user();

-- ------------------------------------------------------------ data sources
create table if not exists public.data_sources (
  id bigint generated always as identity primary key,
  name text not null unique,              -- e.g. Agmarknet
  url text,
  kind text not null default 'portal' check (kind in ('portal','api','notice','manual')),
  active boolean not null default true,
  last_synced_at timestamptz,
  created_at timestamptz not null default now()
);

insert into public.data_sources (name, url, kind) values
  ('Agmarknet', 'https://agmarknet.gov.in', 'api'),
  ('e-NAM', 'https://enam.gov.in', 'portal'),
  ('Karnataka APMC', 'https://krama.karnataka.gov.in', 'portal'),
  ('Government Notices', null, 'notice')
on conflict (name) do nothing;

-- ---------------------------------------------------------- market records
-- One table holds every retrievable fact; "content" is the text that gets
-- embedded and later handed to the LLM as grounded context.
create table if not exists public.market_records (
  id bigint generated always as identity primary key,
  record_type text not null check (record_type in ('price','arrival','auction','notice')),
  commodity text not null default '',  -- canonical English name, e.g. 'Tomato'
  market text not null default '',      -- canonical English APMC name
  district text,
  state text default 'Karnataka',
  variety text not null default '',
  min_price numeric,              -- Rs / quintal
  max_price numeric,
  modal_price numeric,
  price_unit text not null default 'Quintal' check (price_unit in ('Quintal','Kg')),
  arrival_qty numeric,            -- quintals
  auction_time text,              -- e.g. '09:00 - 13:00'
  title text not null default '', -- for notices
  content text not null,          -- grounded text (English + Kannada names)
  record_date date not null,
  source_id bigint references public.data_sources(id),
  source_name text not null,
  source_url text,
  verified boolean not null default false,
  embedding vector(384),
  updated_at timestamptz not null default now()
);

-- `create table if not exists` does not add columns to an existing table.
-- Keep reruns safe for databases created before price_unit was introduced.
alter table public.market_records
  add column if not exists price_unit text;

update public.market_records
set price_unit = 'Quintal'
where price_unit is null;

alter table public.market_records
  alter column price_unit set default 'Quintal',
  alter column price_unit set not null;

do $$
begin
  if not exists (
    select 1
    from pg_constraint
    where conname = 'market_records_price_unit_check'
      and conrelid = 'public.market_records'::regclass
  ) then
    alter table public.market_records
      add constraint market_records_price_unit_check
      check (price_unit in ('Quintal', 'Kg'));
  end if;
end $$;

-- plain columns (not expressions) so PostgREST upsert can use on_conflict
create unique index if not exists market_records_uniq
  on public.market_records (record_type, market, commodity, variety, record_date, title);
create index if not exists market_records_filter
  on public.market_records (record_type, commodity, market, record_date desc);
create index if not exists market_records_district_filter
  on public.market_records (district, record_type, commodity, record_date desc);
create index if not exists market_records_embedding
  on public.market_records using hnsw (embedding vector_cosine_ops);

-- ------------------------------------------------------------- query logs
create table if not exists public.query_logs (
  id bigint generated always as identity primary key,
  user_id uuid references auth.users(id) on delete set null,
  question text not null,
  language text,
  intent text,
  answered boolean not null,
  reason text,
  created_at timestamptz not null default now()
);

-- ------------------------------------------------- semantic retrieval (RPC)
drop function if exists public.match_records(vector, integer, text, text, text);

create or replace function public.match_records(
  query_embedding vector(384),
  match_count int default 5,
  filter_type text default null,
  filter_commodity text default null,
  filter_market text default null,
  filter_district text default null
) returns table (
  id bigint, record_type text, commodity text, market text, district text,
  variety text, min_price numeric, max_price numeric, modal_price numeric,
  price_unit text,
  arrival_qty numeric, auction_time text, title text, content text,
  record_date date, source_name text, source_url text, verified boolean,
  updated_at timestamptz, similarity float
) language sql stable as $$
  select r.id, r.record_type, r.commodity, r.market, r.district, r.variety,
         r.min_price, r.max_price, r.modal_price, r.price_unit, r.arrival_qty, r.auction_time,
         r.title, r.content, r.record_date, r.source_name, r.source_url,
         r.verified, r.updated_at,
         1 - (r.embedding <=> query_embedding) as similarity
  from public.market_records r
  where r.embedding is not null
    and (filter_type is null or r.record_type = filter_type)
    and (filter_commodity is null or lower(r.commodity) = lower(filter_commodity))
    and (filter_market is null or lower(r.market) = lower(filter_market))
    and (filter_district is null or lower(r.district) = lower(filter_district))
  order by r.embedding <=> query_embedding
  limit match_count;
$$;

-- The FastAPI backend uses the service-role key (bypasses RLS). Lock the
-- tables down so the public anon key cannot read or write them directly.
alter table public.profiles enable row level security;
alter table public.farmers enable row level security;
revoke all on table public.farmers from public, anon, authenticated;
grant all on table public.farmers to service_role;
alter table public.data_sources enable row level security;
alter table public.market_records enable row level security;
alter table public.query_logs enable row level security;

-- Supabase/PostgREST requires table privileges before RLS policies are evaluated.
grant select on public.profiles to authenticated;
grant select on public.market_records to anon, authenticated;
grant select on public.data_sources to authenticated;
grant insert on public.query_logs to authenticated;

revoke all on function public.match_records(vector, integer, text, text, text, text) from public, anon;
grant execute on function public.match_records(vector, integer, text, text, text, text) to authenticated, service_role;

drop policy if exists "own profile" on public.profiles;
create policy "own profile" on public.profiles
  for select using (auth.uid() = id);

drop policy if exists "public verified records" on public.market_records;
create policy "public verified records" on public.market_records
  for select using (verified = true);

-- =====================================================================
-- Government schemes (central + Karnataka) and farmer dashboard support
-- =====================================================================
create table if not exists public.schemes (
  id text primary key,                       -- e.g. 'pm-kisan'
  level text not null check (level in ('central','state')),
  state text,
  category text,
  name_en text not null,
  name_kn text,
  aliases text[] not null default '{}',
  department text,
  summary text,
  benefits text,
  eligibility text,
  how_to_apply text,
  documents text,
  helpline text,
  official_url text,
  source_name text not null,
  source_url text,
  last_checked date not null,
  verified boolean not null default false,   -- only verified schemes are shown / answered
  review_notes jsonb not null default '[]',  -- admin-only: what still needs confirming
  content text not null,                     -- embedded text
  embedding vector(384),
  updated_at timestamptz not null default now()
);
create index if not exists schemes_embedding on public.schemes using hnsw (embedding vector_cosine_ops);
alter table public.schemes enable row level security;
grant select on public.schemes to anon, authenticated;
drop policy if exists "public verified schemes" on public.schemes;
create policy "public verified schemes" on public.schemes
  for select using (verified = true);

create or replace function public.match_schemes(
  query_embedding vector(384),
  match_count int default 3
) returns table (
  id text, level text, state text, category text, name_en text, name_kn text,
  department text, summary text, benefits text, eligibility text, how_to_apply text,
  documents text, helpline text, official_url text, source_name text, source_url text,
  last_checked date, verified boolean, similarity float
) language sql stable as $$
  select s.id, s.level, s.state, s.category, s.name_en, s.name_kn, s.department, s.summary,
         s.benefits, s.eligibility, s.how_to_apply, s.documents, s.helpline, s.official_url,
         s.source_name, s.source_url, s.last_checked, s.verified,
         1 - (s.embedding <=> query_embedding) as similarity
  from public.schemes s
  where s.embedding is not null and s.verified
  order by s.embedding <=> query_embedding
  limit match_count;
$$;
grant execute on function public.match_schemes(vector, integer) to anon, authenticated;

-- Distinct district / APMC / crop combinations (+ available date range) for the dashboard filters
drop function if exists public.dashboard_options();
create or replace function public.dashboard_options(filter_district text default null)
returns table (district text, market text, commodity text, min_date date, max_date date)
language sql stable as $$
  select r.district, r.market, r.commodity, min(r.record_date), max(r.record_date)
  from public.market_records r
  where r.record_type in ('price','arrival') and r.verified and r.commodity <> '' and r.market <> ''
    and (filter_district is null or r.district = filter_district)
  group by r.district, r.market, r.commodity;
$$;
revoke all on function public.dashboard_options(text) from public, anon;
grant execute on function public.dashboard_options(text) to authenticated, service_role;
