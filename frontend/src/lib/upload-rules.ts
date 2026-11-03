import { t } from "@/i18n";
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
    if (!(ALLOWED.includes(f.type) || ALLOWED_EXT.test(f.name))) errors.push(t("upl.notAllowed", { name: f.name }));
    else if (f.size === 0) errors.push(t("upl.empty", { name: f.name }));
    else if (f.size > MAX_FILE_MB * 1024 * 1024) errors.push(t("upl.tooBig", { name: f.name, mb: MAX_FILE_MB }));
    else if (valid.length >= MAX_FILES_AT_ONCE) errors.push(t("upl.tooMany", { name: f.name, n: MAX_FILES_AT_ONCE }));
    else valid.push(f);
  }
  return { valid, errors };
}

