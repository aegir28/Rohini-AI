import { FileText, ImageIcon } from "lucide-react";
import { canPreview, fileKind, formatLabel, previewFor } from "@/lib/file-kind";
import { cn } from "@/lib/utils";
import { t } from "@/i18n";

/**
 * The leading mark of a file: a document icon for a PDF, and for a photo or scan a picture icon on the photo colour
 * (or a small thumbnail when the browser can draw it). Never colour alone: the picture icon and the "Photo" word differ.
 */
export function FileKindIcon({ name, mimeType, className, withLabel, size = "md" }: { name: string; mimeType?: string; className?: string; withLabel?: boolean; size?: "sm" | "md" }) {
  const box = size === "sm" ? "size-6 rounded-md" : "size-9 rounded-lg";
  const glyph = size === "sm" ? "size-3.5" : "size-5";
  const kind = fileKind(name, mimeType);
  if (kind === "pdf") {
    return <FileText aria-hidden className={cn(size === "sm" ? "size-4" : "size-5", "shrink-0 text-muted-foreground", className)} />;
  }
  const thumb = canPreview(name, mimeType) ? previewFor(name) : undefined;
  const label = formatLabel(name);
  return (
    <span className={cn("inline-flex shrink-0 items-center gap-2", className)}>
      {thumb ? (
        // eslint-disable-next-line @next/next/no-img-element -- a local object URL of the file just chosen; next/image cannot optimise it
        <img src={thumb} alt="" className={cn(box, "border border-photo/30 object-cover")} />
      ) : (
        <span aria-hidden className={cn("grid place-items-center border border-photo/30 bg-photo-soft text-photo", box)}>
          <ImageIcon className={glyph} />
        </span>
      )}
      {withLabel && (
        <span className="text-xs font-medium text-photo">
          {t("composer.photo")}{label && !thumb ? ` · ${label}` : ""}
        </span>
      )}
    </span>
  );
}
