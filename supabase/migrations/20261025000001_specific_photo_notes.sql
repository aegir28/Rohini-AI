-- A photo that cannot be read says WHY in plain words (too dark, blurry, cut off, photo of a screen) instead of one
-- generic line. Same function and rules (active run, own case, one status change, fixed notes); four more reasons.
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
    ('image_dark', 'This photo is too dark to read. Please add another one with more light.', 'needs_attention'),
    ('image_blurry', 'This photo is blurry. Please hold the phone steady, let it focus, and add it again.', 'needs_attention'),
    ('image_cut_off', 'The edge of the page is cut off in this photo. Please keep all four edges in the picture and add it again.', 'needs_attention'),
    ('image_screen', 'This looks like a photo of a screen. Please upload the original file instead.', 'needs_attention'),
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
