create table if not exists public.farmers (
  id uuid primary key default gen_random_uuid(),
  full_name text not null,
  district text not null,
  phone text not null unique,
  preferred_language text not null default 'kn' check (preferred_language in ('kn','en')),
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

alter table public.farmers enable row level security;
revoke all on table public.farmers from public, anon, authenticated;
grant all on table public.farmers to service_role;

create index if not exists market_records_district_filter
  on public.market_records (district, record_type, commodity, record_date desc);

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
  price_unit text, arrival_qty numeric, auction_time text, title text, content text,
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
revoke all on function public.match_records(vector, integer, text, text, text, text) from public, anon;
grant execute on function public.match_records(vector, integer, text, text, text, text) to authenticated, service_role;

notify pgrst, 'reload schema';
