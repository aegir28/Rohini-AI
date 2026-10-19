-- "Ask about your case": the append-only history of a person's questions about one case and the answers they got.
-- Additive only. RLS on, owner-only: a person reads and appends their own messages; nobody updates or deletes
-- (no privilege, no policy, and a trigger); the rows go away only when their case is deleted (cascade).
--   * kind says what a row is: a person's `question`, or the reply kind (`answer`, `not_in_case` when the case does
--     not say, `declined` for a request for a diagnosis or a medicine change, `urgent` for the urgent-help message
--     shown for a red-flag message, `limit` when the case's question allowance is used up, `unavailable`).
--   * counted marks the `question` rows that used one of the case's questions; red-flag messages are never counted.
--   * sources lists the report section and knowledge-base sources an answer rests on (ids and titles only).

create table public.case_chat_messages (
  id            uuid primary key default gen_random_uuid(),
  -- The order of the conversation (a question and its replies are written in one transaction, so created_at ties).
  seq           bigint generated always as identity,
  owner_user_id uuid not null default auth.uid(),
  case_id       uuid not null,
  role          text not null check (role in ('user', 'assistant')),
  kind          text not null check (kind in
                  ('question', 'answer', 'not_in_case', 'declined', 'urgent', 'limit', 'unavailable')),
  content       text not null check (char_length(content) between 1 and 2000),
  language      text not null default 'en' check (language in ('en', 'hi', 'hinglish')),
  section       text check (section is null or section ~ '^[a-z][a-z0-9_]{0,39}$'),
  sources       jsonb not null default '[]'::jsonb
                  check (jsonb_typeof(sources) = 'array' and pg_column_size(sources) < 4000),
  counted       boolean not null default false,
  reply_to      uuid,
  -- The client's idempotency key: the same key never writes a second question.
  request_key   text check (request_key is null or request_key ~ '^[A-Za-z0-9_.:-]{8,128}$'),
  created_at    timestamptz not null default now(),
  constraint case_chat_messages_case_owner_fk foreign key (case_id, owner_user_id)
    references public.cases (id, owner_user_id) on delete cascade,
  constraint case_chat_messages_request_key_key unique (owner_user_id, request_key),
  constraint case_chat_messages_role_kind check ((role = 'user') = (kind = 'question')),
  constraint case_chat_messages_counted_user check (not counted or role = 'user')
);
create index case_chat_messages_case_idx on public.case_chat_messages (case_id, seq);

create or replace function app_private.case_chat_messages_append_only() returns trigger
language plpgsql set search_path = '' as $$
begin
  raise exception 'case_chat_messages is append-only' using errcode = '42501';
end $$;
revoke all on function app_private.case_chat_messages_append_only() from public;
create trigger case_chat_messages_no_update before update on public.case_chat_messages
  for each row execute function app_private.case_chat_messages_append_only();

alter table public.case_chat_messages enable row level security;
alter table public.case_chat_messages force row level security;
revoke all on public.case_chat_messages from public, anon, authenticated, service_role;
grant select, insert on public.case_chat_messages to authenticated;
create policy case_chat_messages_select_own on public.case_chat_messages for select to authenticated
  using (owner_user_id = (select auth.uid()));
create policy case_chat_messages_insert_own on public.case_chat_messages for insert to authenticated
  with check (owner_user_id = (select auth.uid()));
