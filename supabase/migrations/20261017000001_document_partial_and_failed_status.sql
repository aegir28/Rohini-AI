-- Finer document states: a document can be read only in part, or its reading can fail outright.
--
-- Before this, the system path could flip a `ready` document to `needs_attention` and nothing else, so a PDF of which
-- only some pages were readable looked the same as a fully read one, and a reader that crashed looked the same as a
-- blurry scan. Now:
--   ready            read in full
--   partially_read   some pages were readable and others were not (the unreadable pages add nothing to the report)
--   needs_attention  nothing usable could be read (blurry, empty, no text engine): the person should add a clearer copy
--   failed           reading broke with an error; nothing was extracted
--   processing / duplicate / pending_upload  as before
-- The system path still changes nothing but the status, the fixed note and the OCR confidence of ONE `ready` document
-- of a case with an active run; no free text is accepted (the note comes from the reason code).

alter table public.documents drop constraint if exists documents_status_check;
alter table public.documents add constraint documents_status_check
  check (status in ('pending_upload', 'processing', 'ready', 'partially_read', 'needs_attention', 'failed', 'duplicate'));

create or replace function public.mark_document_unreadable(
  p_run_id uuid, p_document_id uuid, p_reason text, p_ocr_confidence numeric default null
) returns boolean
language plpgsql security definer set search_path = ''
as $$
declare
  v_note text;
  v_status text;
  v_updated integer;
begin
  select n, s into v_note, v_status from (values
    ('ocr_unavailable', 'We could not read the text in this image. Please add a PDF with selectable text or a clearer copy.', 'needs_attention'),
    ('ocr_low_confidence', 'The text in this image was too unclear to read reliably. Please add a clearer copy.', 'needs_attention'),
    ('ocr_empty', 'No text could be found in this image. Please add a clearer copy.', 'needs_attention'),
    ('unreadable', 'We could not read this document. Please add a clearer copy.', 'needs_attention'),
    ('ocr_failed', 'Reading this document failed, so nothing from it is in your report. Please add it again or add a PDF.', 'failed'),
    ('read_failed', 'Reading this document failed, so nothing from it is in your report. Please add it again or add a PDF.', 'failed'),
    ('partial_read', 'Only some pages of this document could be read. What is on the other pages is not in your report. Please add a clearer copy of those pages.', 'partially_read')
  ) as t(r, n, s) where t.r = p_reason;
  if v_note is null then
    raise exception 'unknown reason' using errcode = '22023';
  end if;
  update public.documents d
     set status = v_status,
         note = v_note,
         ocr_confidence = case when p_ocr_confidence between 0 and 1 then p_ocr_confidence else d.ocr_confidence end
   where d.id = p_document_id
     and d.status = 'ready'
     and exists (select 1 from public.workflow_runs r
                  where r.id = p_run_id and r.case_id = d.case_id and r.owner_user_id = d.owner_user_id
                    and r.status in ('queued', 'running'));
  get diagnostics v_updated = row_count;
  return v_updated = 1;
end $$;

revoke all on function public.mark_document_unreadable(uuid, uuid, text, numeric) from public, anon, authenticated, service_role;
grant execute on function public.mark_document_unreadable(uuid, uuid, text, numeric) to app_system;

do $$
begin
  if not exists (select from pg_proc where proname = 'mark_document_unreadable' and prosecdef) then
    raise exception 'mark_document_unreadable must be SECURITY DEFINER';
  end if;
  if exists (select from information_schema.routine_privileges
              where routine_schema = 'public' and routine_name = 'mark_document_unreadable'
                and grantee in ('anon', 'authenticated', 'service_role', 'public')) then
    raise exception 'mark_document_unreadable must be executable by app_system only';
  end if;
end $$;
