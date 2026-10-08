import type { FC } from "react";
import { CircleCheck, CircleHelp, Eye, ImageIcon, ImageOff, Info, Split, TriangleAlert } from "lucide-react";
import type { ReportItem } from "@/domain/types";
import {
  IMAGE_LIMIT_NOTE,
  QUALITY_TEXT,
  imageQuality,
  imageTypeLabel,
  splitImageIds,
  type ImageQuality,
} from "@/lib/image-evidence";
import { cn } from "@/lib/utils";
import { EvidenceChip } from "./evidence-chip";
import { FlagMarker } from "./markers";

/**
 * Everything that comes from an uploaded photo or scan has its own look: a picture icon, the photo colour, and the words
 * "appears to show". It never uses the colours of a record (blue) or of an AI inference (violet), and it always carries
 * the limit of a photo, so an image is never read as a finding or a diagnosis.
 */

/** `IMG-001` as a small chip with a picture icon. Text of the id stays real text (selectable, printable). */
export function ImageIdChip({ id, className }: { id: string; className?: string }) {
  return (
    <span
      className={cn(
        "inline-flex shrink-0 items-center gap-1 rounded-md border border-photo/30 bg-photo-soft px-1.5 py-0.5 align-baseline font-mono text-[0.75rem] font-semibold leading-4 whitespace-nowrap text-photo",
        className,
      )}
      title={`Photo or scan ${id}`}
    >
      <ImageIcon aria-hidden className="size-3" />
      {id}
    </span>
  );
}

/** A sentence in which every image id (IMG-001…) is shown as a chip. Anything without an id is returned unchanged. */
export function ImageText({ text }: { text: string }) {
  const parts = splitImageIds(text);
  if (parts.length === 1 && !parts[0].imageId) return <>{text}</>;
  return (
    <>
      {parts.map((p, i) => (p.imageId ? <ImageIdChip key={i} id={p.imageId} className="mx-0.5" /> : <span key={i}>{p.text}</span>))}
    </>
  );
}

const QUALITY_STYLE: Record<ImageQuality, { icon: typeof CircleCheck; cls: string }> = {
  adequate: { icon: CircleCheck, cls: "border-photo/30 bg-card text-photo" },
  limited: { icon: CircleHelp, cls: "border-uncertain/30 bg-uncertain-soft text-uncertain" },
  insufficient: { icon: TriangleAlert, cls: "border-uncertain/40 bg-uncertain-soft text-uncertain" },
};

function QualityBadge({ quality }: { quality: ImageQuality }) {
  const { icon: Icon, cls } = QUALITY_STYLE[quality];
  return (
    <span className={cn("inline-flex shrink-0 items-center gap-1 rounded-full border px-2 py-0.5 text-xs font-medium whitespace-nowrap", cls)}>
      <Icon aria-hidden className="size-3.5" />
      {QUALITY_TEXT[quality]}
    </span>
  );
}

const PhotoSources: FC<{ item: ReportItem }> = ({ item }) => (
  <>{item.evidenceIds.map((id) => <EvidenceChip key={id} itemId={id} label="Photo source" describes={item.text} />)}</>
);

/**
 * One uploaded image: what it is and how clear it is, then each observation as "appears to show", then the standing limit.
 * `summary` is the backend's "IMG-001 is a … Image quality is …" line; `observations` are its sentences about what is visible.
 */
export function ImageGroupCard({ imageId, summary, observations }: { imageId: string; summary?: ReportItem; observations: ReportItem[] }) {
  const quality = summary ? imageQuality(summary) : null;
  const type = imageTypeLabel(summary?.meta?.image_type ?? observations[0]?.meta?.image_type);
  return (
    <article
      className="space-y-3 rounded-2xl border border-photo/25 border-l-4 border-l-photo bg-photo-soft/50 p-4"
      aria-label={`${imageId}, ${type}`}
      data-testid="image-card"
    >
      <header className="flex flex-wrap items-center gap-x-3 gap-y-2">
        <span aria-hidden className="grid size-9 shrink-0 place-items-center rounded-lg border border-photo/30 bg-card text-photo">
          <ImageIcon className="size-5" />
        </span>
        <div className="flex min-w-0 flex-1 flex-wrap items-center gap-2">
          <ImageIdChip id={imageId} />
          <span className="font-heading text-lg text-ink">{type}</span>
        </div>
        {quality && <QualityBadge quality={quality} />}
      </header>

      {summary && quality && quality !== "adequate" && (
        <p className="text-sm text-muted-foreground">
          {quality === "insufficient"
            ? "This image is too unclear to say anything reliable about it."
            : "The image is not clear everywhere, so what can be seen is limited too."}
        </p>
      )}

      {observations.length > 0 && (
        <div className="space-y-2">
          <p className="flex items-center gap-1.5 text-sm font-medium text-photo">
            <Eye aria-hidden className="size-4" /> What the image appears to show
          </p>
          <ul className="space-y-2">
            {observations.map((o) => (
              <li key={o.id} className="space-y-1 border-l-2 border-photo/30 pl-3">
                <p className="text-[1.02rem] leading-relaxed">{o.text}</p>
                <div className="flex flex-wrap items-center gap-2">
                  <PhotoSources item={o} />
                </div>
              </li>
            ))}
          </ul>
        </div>
      )}
      {observations.length === 0 && quality && quality !== "insufficient" && (
        <p className="text-sm text-muted-foreground">Nothing could be described from this image with enough care.</p>
      )}

      <p className="flex items-start gap-2 rounded-xl bg-card/70 px-3 py-2 text-xs leading-relaxed text-muted-foreground">
        <Info aria-hidden className="mt-0.5 size-3.5 shrink-0 text-photo" />
        {IMAGE_LIMIT_NOTE}
      </p>
    </article>
  );
}

/** What the person wrote, set beside what an image appears to show. Neither side is called wrong. */
export function ImageCrosscheckCard({ item }: { item: ReportItem }) {
  const disagree = item.meta?.kind === "contradiction";
  const flag = item.flag ?? (disagree ? "disagreement" : "uncertain");
  return (
    <article
      className={cn("space-y-3 rounded-2xl border border-l-4 p-4", disagree ? "border-disagree/30 border-l-disagree bg-disagree-soft/50" : "border-photo/25 border-l-photo bg-photo-soft/50")}
      data-testid="image-crosscheck"
    >
      <header className="flex flex-wrap items-center gap-2">
        {disagree ? <Split aria-hidden className="size-4 text-disagree" /> : <ImageIcon aria-hidden className="size-4 text-photo" />}
        <span className="font-medium">{disagree ? "Your words and the image differ" : "Your words and the image point the same way"}</span>
        {item.meta?.image_id && <ImageIdChip id={item.meta.image_id} />}
        <FlagMarker flag={flag} label={disagree ? "Not assumed wrong" : "Same direction"} />
      </header>
      <p className="text-[1.02rem] leading-relaxed"><ImageText text={item.text} /></p>
      {item.meta?.patient_says && (
        <p className="rounded-xl bg-card/70 px-3 py-2 text-sm text-muted-foreground">
          <span className="font-medium text-foreground">You wrote: </span>“{item.meta.patient_says}”
        </p>
      )}
      <div className="flex flex-wrap items-center gap-2">
        {item.evidenceIds.map((id) => <EvidenceChip key={id} itemId={id} label="Photo source" describes={item.text} />)}
      </div>
    </article>
  );
}

/** An image that could not be analysed. Said plainly, with what it means for the report. */
export function ImageFailedNote({ item }: { item: ReportItem }) {
  return (
    <div className="flex items-start gap-3 rounded-2xl border border-uncertain/40 bg-uncertain-soft/60 p-4" role="note" data-testid="image-failed">
      <ImageOff aria-hidden className="mt-0.5 size-5 shrink-0 text-uncertain" />
      <div className="space-y-1.5">
        <p className="flex flex-wrap items-center gap-2 font-medium">
          {item.meta?.image_id && <ImageIdChip id={item.meta.image_id} />} This image could not be analysed
        </p>
        <p className="text-sm leading-relaxed text-muted-foreground"><ImageText text={item.text} /></p>
      </div>
    </div>
  );
}

/** What an image cannot show. A limit, not a finding. */
export function ImageLimitsNote({ item }: { item: ReportItem }) {
  return (
    <div className="flex items-start gap-3 rounded-2xl border border-photo/25 bg-photo-soft/50 p-4" role="note" data-testid="image-limits">
      <Info aria-hidden className="mt-0.5 size-5 shrink-0 text-photo" />
      <p className="text-[0.98rem] leading-relaxed"><ImageText text={item.text} /></p>
    </div>
  );
}

/** The one-line summary of the uploaded images ("You uploaded images: IMG-001 (…), IMG-002 (…)"). */
export function ImagesSummaryLine({ item }: { item: ReportItem }) {
  return (
    <div className="flex items-start gap-3" data-testid="images-summary">
      <span aria-hidden className="grid size-8 shrink-0 place-items-center rounded-lg border border-photo/30 bg-photo-soft text-photo">
        <ImageIcon className="size-4" />
      </span>
      <p className="min-w-0 flex-1 text-[1.05rem] leading-relaxed"><ImageText text={item.text} /></p>
    </div>
  );
}
