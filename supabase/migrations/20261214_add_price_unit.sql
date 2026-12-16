-- Add selectable price units to existing market records.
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
    select 1 from pg_constraint
    where conname = 'market_records_price_unit_check'
      and conrelid = 'public.market_records'::regclass
  ) then
    alter table public.market_records
      add constraint market_records_price_unit_check
      check (price_unit in ('Quintal', 'Kg'));
  end if;
end $$;

drop function if exists public.match_records(vector, integer, text, text, text);

create or replace function public.match_records(
  query_embedding vector(384),
  match_count int default 5,
  filter_type text default null,
  filter_commodity text default null,
  filter_market text default null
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
  order by r.embedding <=> query_embedding
  limit match_count;
$$;

grant execute on function public.match_records(vector, integer, text, text, text) to anon, authenticated;
