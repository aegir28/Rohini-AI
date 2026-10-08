// How a report item that comes from an uploaded photo or scan is recognised and grouped.
//
// The backend (report.v2) marks these items with `meta.role` (see backend/app/orchestration/journey.py):
//   image             "IMG-001 is a wound photograph. Image quality is limited…"   (what the image is, and its quality)
//   image_observation one sentence of what the image APPEARS to show
//   image_crosscheck  what the person wrote set against what an image appears to show
//   image_limits      what an image cannot show (a limit, never a finding)
//   image_failed      the image could not be analysed
//   images            the one-line summary of the uploaded images
// plus the "what is missing" items whose id starts with `gap_image_`. Nothing here needs a backend change: it only reads
// fields that are already sent. Pure functions, so they are tested without a browser.

import type { ReportItem } from "@/domain/types";

export type ImageRole = "images" | "image" | "image_observation" | "image_crosscheck" | "image_limits" | "image_failed" | "image_gap";

const ROLES: ReadonlySet<string> = new Set(["images", "image", "image_observation", "image_crosscheck", "image_limits", "image_failed"]);

/** Which kind of image item this is, or null for an ordinary report item. */
export function imageRole(item: Pick<ReportItem, "id" | "meta">): ImageRole | null {
  const role = item.meta?.role;
  if (role && ROLES.has(role)) return role as ImageRole;
  if (item.id?.startsWith("gap_image_")) return "image_gap";
  return null;
}

/** `IMG-001`, `IMG-002`, … The id the report uses for one uploaded image. */
export const IMAGE_ID = /\bIMG-\d{3}\b/g;

export interface TextPart {
  text: string;
  /** Set when the part is an image id such as IMG-001. */
  imageId?: string;
}

/** A sentence cut into plain text and image ids, so each id can be shown as a chip. Never loses or reorders text. */
export function splitImageIds(text: string): TextPart[] {
  const parts: TextPart[] = [];
  let last = 0;
  for (const m of text.matchAll(IMAGE_ID)) {
    const at = m.index ?? 0;
    if (at > last) parts.push({ text: text.slice(last, at) });
    parts.push({ text: m[0], imageId: m[0] });
    last = at + m[0].length;
  }
  if (last < text.length) parts.push({ text: text.slice(last) });
  return parts.length ? parts : [{ text }];
}

export const hasImageId = (text: string): boolean => new RegExp(IMAGE_ID.source).test(text);

/** The image ids a piece of text names, in order and without repeats. */
export function imageIdsIn(text: string): string[] {
  return [...new Set(text.match(IMAGE_ID) ?? [])];
}

const TYPE_LABEL: Record<string, string> = {
  wound: "Wound photograph",
  skin: "Skin photograph",
  xray: "X-ray image",
  ct: "CT scan image",
  mri: "MRI scan image",
  ultrasound: "Ultrasound image",
  dental_oral: "Dental or mouth photograph",
  eye: "Eye photograph",
  pathology_image: "Pathology image",
  report_photo: "Photograph of a report",
  other_medical: "Medical image",
  unknown: "Image of unknown type",
};

/** Plain-language name of the image type. An unknown value is shown as a plain "Image", never guessed. */
export const imageTypeLabel = (type?: string): string => (type && TYPE_LABEL[type]) || "Image";

export type ImageQuality = "adequate" | "limited" | "insufficient";

export function imageQuality(item: Pick<ReportItem, "meta">): ImageQuality | null {
  const q = item.meta?.quality;
  return q === "adequate" || q === "limited" || q === "insufficient" ? q : null;
}

export const QUALITY_TEXT: Record<ImageQuality, string> = {
  adequate: "Clear enough to describe",
  limited: "Limited quality",
  insufficient: "Too unclear to assess",
};

/** The standing limit every image block carries, so a photo is never read as a finding. */
export const IMAGE_LIMIT_NOTE =
  "Described only as it appears. A photo or scan can’t show what is causing what is visible, so a clinician needs to look in person.";

export type ImageBlock =
  | { type: "item"; item: ReportItem }
  | { type: "image"; imageId: string; summary?: ReportItem; observations: ReportItem[] };

/**
 * Items of one report section as display blocks. The summary line and the observations of one image become ONE block
 * (placed where the first of them stood), so an image reads as one card; every other item, including cross-check lines,
 * stays where it was. Order is otherwise preserved and no item is dropped.
 */
export function groupImageBlocks(items: readonly ReportItem[]): ImageBlock[] {
  const blocks: ImageBlock[] = [];
  const byImage = new Map<string, Extract<ImageBlock, { type: "image" }>>();
  for (const item of items) {
    const role = imageRole(item);
    const imageId = item.meta?.image_id;
    if ((role === "image" || role === "image_observation") && imageId) {
      let block = byImage.get(imageId);
      if (!block) {
        block = { type: "image", imageId, observations: [] };
        byImage.set(imageId, block);
        blocks.push(block);
      }
      if (role === "image") block.summary = item;
      else block.observations.push(item);
    } else {
      blocks.push({ type: "item", item });
    }
  }
  return blocks;
}
