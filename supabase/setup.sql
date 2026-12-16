-- TradingRadar: tabella personale. Da incollare in Supabase > SQL Editor > Run (si può rilanciare senza danni).
create table if not exists public.ar_docs (
  room text not null,
  col  text not null,
  id   text not null,
  data jsonb not null,
  updated_at timestamptz not null default now(),
  primary key (room, col, id)
);

-- Limiti di forma: anche con il codice giusto si possono scrivere solo le raccolte previste, di dimensione ragionevole.
alter table public.ar_docs drop constraint if exists ar_docs_shape;
alter table public.ar_docs add constraint ar_docs_shape check (
  col in ('journal','watch','settings','quotes','alerts','backtest','extras')
  and length(room) between 20 and 200
  and length(id) between 1 and 80
  and octet_length(data::text) <= 1500000
) not valid;

alter table public.ar_docs enable row level security;

-- Il "codice personale" (room) viaggia nell'intestazione x-room: chi non lo conosce non legge e non scrive nulla.
drop policy if exists "room access" on public.ar_docs;
create policy "room access" on public.ar_docs
  for all to anon
  using      (length(room) >= 20 and room = coalesce((current_setting('request.headers', true)::json)->>'x-room', ''))
  with check (length(room) >= 20 and room = coalesce((current_setting('request.headers', true)::json)->>'x-room', ''));

-- Permessi minimi: solo il ruolo anon (la chiave pubblica dell'app) e solo sulle operazioni che servono.
revoke all on public.ar_docs from anon, authenticated, public;
grant select, insert, update, delete on public.ar_docs to anon;
