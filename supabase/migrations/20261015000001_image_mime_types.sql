-- Image uploads: WEBP, HEIC and HEIF join PDF, JPEG and PNG.
--
-- Medical photographs are often taken on a phone (HEIC/HEIF on iPhones, WEBP in some browsers). The backend sniffs the
-- real file type from the bytes and checks the file is not obviously damaged before it accepts an upload; the bucket
-- and the documents table must allow the same set, so a valid photo is not turned away by storage.
-- The bucket stays private and 20 MB per file; nothing else about it changes.

alter table public.documents drop constraint if exists documents_mime_type_check;
alter table public.documents
  add constraint documents_mime_type_check
  check (mime_type in ('application/pdf', 'image/jpeg', 'image/png', 'image/webp', 'image/heic', 'image/heif'));

update storage.buckets
   set allowed_mime_types = array['application/pdf', 'image/jpeg', 'image/png', 'image/webp', 'image/heic', 'image/heif']
 where id = 'case-documents';
