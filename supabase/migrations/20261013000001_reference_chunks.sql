-- Curated reference evidence for retrieval (pgvector).
--
-- A reference chunk is a passage of a CURATED SYNTHETIC reference text (registry-side library, never a patient's
-- document and never medical content from a person's case). Patient evidence stays in analysis_artifacts under
-- the owner's RLS; nothing of a person is ever embedded or stored here.
--
-- The table is reachable by nobody directly. The backend's system path reads it through `search_reference_chunks`
-- and loads the library through `upsert_reference_chunk`; both are SECURITY DEFINER with an empty search_path and
-- executable by app_system only. Embeddings are produced by the backend's `Embedder` (deterministic and local
-- today; a provider embedder only after the provider gates pass). The dimension is fixed at 256 for the local
-- embedder; a different embedder needs a new migration, which is what `embedding_model` records.

create extension if not exists vector with schema extensions;

create table public.reference_chunks (
  id               uuid primary key default gen_random_uuid(),
  source_id        text not null check (source_id ~ '^[a-z0-9][a-z0-9_.-]{0,95}$'),
  chunk_index      integer not null check (chunk_index >= 0),
  scope            text not null check (scope ~ '^[a-z0-9_]{1,64}$'),
  title            text not null check (char_length(title) between 1 and 300),
  publisher        text not null check (char_length(publisher) between 1 and 200),
  year             integer not null check (year between 1900 and 2100),
  content          text not null check (char_length(content) between 1 and 4000),
  -- The prototype carries synthetic reference text only; a non-synthetic row is refused by the database.
  synthetic        boolean not null default true check (synthetic),
  library_version  text not null check (char_length(library_version) between 1 and 64),
  embedding_model  text not null check (char_length(embedding_model) between 1 and 64),
  embedding        extensions.vector(256) not null,
  created_at       timestamptz not null default now(),
  constraint reference_chunks_source_chunk_key unique (source_id, chunk_index)
);
create index reference_chunks_scope_idx on public.reference_chunks (scope);
create index reference_chunks_embedding_idx on public.reference_chunks
  using hnsw (embedding extensions.vector_cosine_ops);

alter table public.reference_chunks enable row level security;
alter table public.reference_chunks force row level security;
revoke all on public.reference_chunks from public, anon, authenticated, service_role;

create or replace function public.search_reference_chunks(
  p_query extensions.vector(256), p_k integer, p_scopes text[]
) returns table (
  source_id text, chunk_index integer, scope text, title text, publisher text, year integer,
  content text, library_version text, distance double precision
)
language sql stable security definer set search_path = ''
as $$
  select c.source_id, c.chunk_index, c.scope, c.title, c.publisher, c.year, c.content, c.library_version,
         (c.embedding operator(extensions.<=>) p_query)::double precision as distance
  from public.reference_chunks c
  where (p_scopes is null or c.scope = any (p_scopes))
  order by c.embedding operator(extensions.<=>) p_query, c.source_id, c.chunk_index
  limit least(greatest(p_k, 1), 50)
$$;

create or replace function public.upsert_reference_chunk(
  p_source_id text, p_chunk_index integer, p_scope text, p_title text, p_publisher text, p_year integer,
  p_content text, p_library_version text, p_embedding_model text, p_embedding extensions.vector(256)
) returns void
language sql security definer set search_path = ''
as $$
  insert into public.reference_chunks
    (source_id, chunk_index, scope, title, publisher, year, content, library_version, embedding_model, embedding)
  values
    (p_source_id, p_chunk_index, p_scope, p_title, p_publisher, p_year, p_content, p_library_version,
     p_embedding_model, p_embedding)
  on conflict (source_id, chunk_index) do update set
    scope = excluded.scope, title = excluded.title, publisher = excluded.publisher, year = excluded.year,
    content = excluded.content, library_version = excluded.library_version,
    embedding_model = excluded.embedding_model, embedding = excluded.embedding
$$;

revoke all on function public.search_reference_chunks(extensions.vector, integer, text[]) from public, anon, authenticated, service_role;
revoke all on function public.upsert_reference_chunk(text, integer, text, text, text, integer, text, text, text, extensions.vector) from public, anon, authenticated, service_role;
-- The caller must be able to name the `vector` type (a cast to extensions.vector in the query text).
grant usage on schema extensions to app_system;
grant execute on function public.search_reference_chunks(extensions.vector, integer, text[]) to app_system;
grant execute on function public.upsert_reference_chunk(text, integer, text, text, text, integer, text, text, text, extensions.vector) to app_system;

do $$
begin
  if exists (select from information_schema.role_table_grants
              where table_schema = 'public' and table_name = 'reference_chunks'
                and grantee in ('anon', 'authenticated', 'service_role', 'app_system', 'app_backend')) then
    raise exception 'reference_chunks must not be directly reachable by any application role';
  end if;
  if not (select relrowsecurity and relforcerowsecurity from pg_class where oid = 'public.reference_chunks'::regclass) then
    raise exception 'reference_chunks must have RLS enabled and forced';
  end if;
end $$;
