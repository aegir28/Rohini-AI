// Is an uploaded file a photo or scan, or a PDF report? Decided from the file name and type only (no bytes read), so the
// document rows, the chips in the message box and the upload list all show the same, different treatment for photos.

export type FileKind = "photo" | "pdf";

const PHOTO_EXT = /\.(jpe?g|png|webp|heic|heif)$/i;
// Browsers can draw these; HEIC/HEIF usually cannot, so they get the photo icon with a format label instead of a thumbnail.
const DRAWABLE_EXT = /\.(jpe?g|png|webp)$/i;

export function fileKind(name: string, mimeType?: string): FileKind {
  if (mimeType?.startsWith("image/")) return "photo";
  return PHOTO_EXT.test(name) ? "photo" : "pdf";
}

/** `HEIC`, `JPG`… for a small label on a photo that cannot be previewed. Empty for a PDF or an unknown extension. */
export function formatLabel(name: string): string {
  const m = /\.([a-z0-9]+)$/i.exec(name);
  return m && PHOTO_EXT.test(name) ? m[1].toUpperCase().replace("JPEG", "JPG") : "";
}

export const canPreview = (name: string, mimeType?: string): boolean =>
  fileKind(name, mimeType) === "photo" && (DRAWABLE_EXT.test(name) || /^image\/(jpeg|png|webp)$/.test(mimeType ?? ""));

/** The name as shown to the person: no extension. */
export const displayName = (name: string): string => name.replace(/\.(pdf|jpe?g|png|webp|heic|heif)$/i, "");

// Thumbnails made from the files the person just chose. Kept in memory for this page session only (object URLs); a
// reloaded page simply shows the photo icon. Keyed by file name.
const previews = new Map<string, string>();

export function rememberPreview(file: File): void {
  if (typeof URL === "undefined" || !canPreview(file.name, file.type)) return;
  const old = previews.get(file.name);
  if (old) URL.revokeObjectURL(old);
  previews.set(file.name, URL.createObjectURL(file));
}

export const previewFor = (name: string): string | undefined => previews.get(name);
