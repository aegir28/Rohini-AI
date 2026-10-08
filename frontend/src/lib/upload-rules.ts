// What can be uploaded: PDF reports and medical photos. Pure rules, shared by the pickers and tested on their own.

export const MAX_FILE_MB = 20;
export const MAX_FILES_AT_ONCE = 10;
const ALLOWED = ["application/pdf", "image/jpeg", "image/png", "image/webp", "image/heic", "image/heif"];
const ALLOWED_EXT = /\.(pdf|jpe?g|png|webp|heic|heif)$/i;
export const ACCEPT_ATTR = ".pdf,.jpg,.jpeg,.png,.webp,.heic,.heif,application/pdf,image/jpeg,image/png,image/webp,image/heic,image/heif";
export const ACCEPT_HINT = "Reports (PDF) and photos or scans (JPG, PNG, WEBP, HEIC or HEIF)";

export interface FileCheck {
  valid: File[];
  errors: string[];
}

/** The upload limits: PDF reports and JPG, PNG, WEBP, HEIC or HEIF photos, 20 MB per file, a few files at a time. */
export function validateFiles(files: File[]): FileCheck {
  const valid: File[] = [];
  const errors: string[] = [];
  for (const f of files) {
    if (!(ALLOWED.includes(f.type) || ALLOWED_EXT.test(f.name))) errors.push(`“${f.name}” isn’t a PDF report or a JPG, PNG, WEBP, HEIC or HEIF photo, so it was skipped.`);
    else if (f.size === 0) errors.push(`“${f.name}” is empty, so it was skipped.`);
    else if (f.size > MAX_FILE_MB * 1024 * 1024) errors.push(`“${f.name}” is larger than ${MAX_FILE_MB} MB, so it was skipped.`);
    else if (valid.length >= MAX_FILES_AT_ONCE) errors.push(`“${f.name}” was skipped: please add up to ${MAX_FILES_AT_ONCE} files at a time.`);
    else valid.push(f);
  }
  return { valid, errors };
}

