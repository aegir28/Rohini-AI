-- Pin the search_path of the four app_private trigger/helper functions.
--
-- Supabase's security advisor (lint 0011 function_search_path_mutable) flags them: a function without a fixed
-- search_path resolves unqualified names through whatever path the CALLER set. None of the four reads a table or calls
-- a project function (they use only `now()`, `to_jsonb`, `raise` and the jsonb `?|` operator, all in pg_catalog, which
-- is always searched), so an empty search_path changes nothing about what they do and closes the lint.
--
-- Idempotent; touches no data.

alter function app_private.set_updated_at() set search_path = '';
alter function app_private.enforce_immutable_column() set search_path = '';
alter function app_private.case_json_has_identity(jsonb) set search_path = '';
alter function app_private.audit_logs_are_append_only() set search_path = '';
