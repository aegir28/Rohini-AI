-- Surface a document that could not be read (OCR unavailable, low confidence, empty, failed) in its own status.
--
-- A document the analysis could not read must not look fine. While a run for that case is active, the backend's system
-- path may flip ONE document of that case from `ready` to `needs_attention` with a FIXED, person-safe note and the OCR
-- confidence it measured. Nothing else about a document is writable by the system path, no free text is accepted (the
-- note comes from the reason code), and a finished run, another case or another owner changes nothing.

create or replace function public.mark_document_unreadable(
  p_run_id uuid, p_document_id uuid, p_reason text, p_ocr_confidence numeric default null
) returns boolean
language plpgsql security definer set search_path = ''
as $$
declare
  v_note text;
  v_updated integer;
begin
  v_note := case p_reason
    when 'ocr_unavailable' then 'We could not read the text in this image. Please add a PDF with selectable text or a clearer copy.'
    when 'ocr_low_confidence' then 'The text in this image was too unclear to read reliably. Please add a clearer copy.'
    when 'ocr_empty' then 'No text could be found in this image. Please add a clearer copy.'
    when 'ocr_failed' then 'Reading this image failed. Please add it again or add a PDF.'
    when 'unreadable' then 'We could not read this document. Please add a clearer copy.'
    else null
  end;
  if v_note is null then
    raise exception 'unknown reason' using errcode = '22023';
  end if;
  update public.documents d
     set status = 'needs_attention',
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
