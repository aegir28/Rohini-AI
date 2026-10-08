import { describe, expect, it } from "vitest";
import type { ReportItem } from "@/domain/types";
import { ReportItemSchema } from "@/domain/schemas";
import {
  IMAGE_LIMIT_NOTE,
  groupImageBlocks,
  hasImageId,
  imageIdsIn,
  imageQuality,
  imageRole,
  imageTypeLabel,
  splitImageIds,
} from "@/lib/image-evidence";
import { buildReport, buildTrace, imageReportItems } from "@/mocks/builders";
import { missingInfo } from "@/mocks/scenarios/missing-info";
import { cardiology } from "@/mocks/scenarios/cardiology";

const item = (id: string, meta: Record<string, string> | undefined, text = "Some text."): ReportItem => ({
  id, text, kind: "interpretation", evidenceIds: [id], meta,
});

describe("recognising report items that come from a photo or scan", () => {
  it("reads the role the backend sends in meta", () => {
    for (const role of ["images", "image", "image_observation", "image_crosscheck", "image_limits", "image_failed"]) {
      expect(imageRole(item("x", { role }))).toBe(role);
    }
  });

  it("recognises the missing-information card of an image by its id", () => {
    expect(imageRole({ id: "gap_image_IMG-001", meta: { item: "A clearer image" } })).toBe("image_gap");
  });

  it("leaves every ordinary item alone, even one that mentions an image id", () => {
    expect(imageRole(item("s1", undefined))).toBeNull();
    expect(imageRole(item("s2", { role: "symptom" }, "Pain, see IMG-001."))).toBeNull();
    expect(imageRole({ meta: undefined })).toBeNull();
  });

  it("reads image quality only when it is one of the three known values", () => {
    expect(imageQuality({ meta: { quality: "limited" } })).toBe("limited");
    expect(imageQuality({ meta: { quality: "great" } })).toBeNull();
    expect(imageQuality({ meta: undefined })).toBeNull();
  });

  it("names the image type in plain words and never guesses one", () => {
    expect(imageTypeLabel("xray")).toBe("X-ray image");
    expect(imageTypeLabel("skin")).toBe("Skin photograph");
    expect(imageTypeLabel("something_new")).toBe("Image");
    expect(imageTypeLabel(undefined)).toBe("Image");
  });
});

describe("image ids inside a sentence", () => {
  it("cuts a sentence into text and ids without losing or reordering a character", () => {
    const text = "Your description says there is no swelling, while IMG-001 appears to show swelling. See also IMG-002.";
    const parts = splitImageIds(text);
    expect(parts.map((p) => p.text).join("")).toBe(text);
    expect(parts.filter((p) => p.imageId).map((p) => p.imageId)).toEqual(["IMG-001", "IMG-002"]);
  });

  it("returns a sentence with no id as one plain part", () => {
    expect(splitImageIds("Nothing here.")).toEqual([{ text: "Nothing here." }]);
    expect(hasImageId("Nothing here.")).toBe(false);
    expect(hasImageId("About IMG-010.")).toBe(true);
  });

  it("does not treat look-alikes as image ids", () => {
    expect(imageIdsIn("IMG-1 and IMG-0001 and XIMG-001 and img-001")).toEqual([]);
    expect(imageIdsIn("IMG-001, IMG-002 and IMG-001 again")).toEqual(["IMG-001", "IMG-002"]);
  });
});

describe("grouping one image's lines into one block", () => {
  const items = [
    item("a", undefined, "An ordinary line."),
    item("img_IMG-001", { role: "image", image_id: "IMG-001", image_type: "skin", quality: "limited" }),
    item("imgobs_1", { role: "image_observation", image_id: "IMG-001" }),
    item("b", undefined, "Another ordinary line."),
    item("imgobs_2", { role: "image_observation", image_id: "IMG-001" }),
    item("img_IMG-002", { role: "image", image_id: "IMG-002", image_type: "xray", quality: "adequate" }),
    item("imgx", { role: "image_crosscheck", image_id: "IMG-001" }),
  ];
  const blocks = groupImageBlocks(items);

  it("makes one block per image, where its first line stood, and keeps the rest in order", () => {
    expect(blocks.map((b) => (b.type === "image" ? `image:${b.imageId}` : `item:${b.item.id}`))).toEqual([
      "item:a", "image:IMG-001", "item:b", "image:IMG-002", "item:imgx",
    ]);
  });

  it("keeps every observation of an image with it", () => {
    const first = blocks.find((b) => b.type === "image" && b.imageId === "IMG-001");
    expect(first && first.type === "image" ? first.observations.map((o) => o.id) : []).toEqual(["imgobs_1", "imgobs_2"]);
    expect(first && first.type === "image" ? first.summary?.id : null).toBe("img_IMG-001");
  });

  it("never drops an item", () => {
    const shown = blocks.flatMap((b) => (b.type === "item" ? [b.item.id] : [b.summary?.id, ...b.observations.map((o) => o.id)]));
    expect([...shown].sort()).toEqual(items.map((i) => i.id).sort());
  });

  it("states the limit of a photo in plain words", () => {
    expect(IMAGE_LIMIT_NOTE).toMatch(/can.t show what is causing/);
    expect(IMAGE_LIMIT_NOTE).not.toMatch(/diagnos/i);
  });
});

describe("the mock photo case follows the backend's report.v2 image contract", () => {
  const report = buildReport(missingInfo, "c_k21", "r_78", "2026-10-01T16:40:00Z");
  const all = report.sections.flatMap((s) => s.items);
  const imageItems = all.filter((i) => imageRole(i) !== null);

  it("uses every image role the backend can send, with an id and evidence on each item", () => {
    const roles = new Set(imageItems.map((i) => imageRole(i)));
    for (const r of ["images", "image", "image_observation", "image_crosscheck", "image_limits", "image_failed", "image_gap"]) {
      expect(roles.has(r as never), r).toBe(true);
    }
    for (const i of imageItems) expect(ReportItemSchema.safeParse(i).success, i.id).toBe(true);
  });

  it("describes what a photo appears to show, never a diagnosis", () => {
    const observations = all.filter((i) => imageRole(i) === "image_observation");
    expect(observations.length).toBeGreaterThan(0);
    for (const o of observations) expect(o.text).toMatch(/appears?|visible|seems?/i);
    // The limit lines may say "cannot make a diagnosis" (that is the point of them); the lines that describe the image may not.
    const describing = imageItems.filter((i) => ["image", "image_observation", "image_crosscheck"].includes(imageRole(i) ?? ""));
    for (const i of describing) expect(i.text).not.toMatch(/\b(diagnos(is|ed)|confirms?|cancer|infection|fracture)\b/i);
  });

  it("names each image by the id it has in the report, and its type", () => {
    const summary = all.find((i) => imageRole(i) === "image")!;
    expect(summary.meta).toMatchObject({ image_id: "IMG-001", image_type: "skin", quality: "limited" });
    expect(summary.flag).toBe("uncertain"); // a limited image is shown as uncertain, not as clean
  });

  it("shows a photo that could not be analysed, and the gap it leaves", () => {
    expect(imageItems.some((i) => imageRole(i) === "image_failed" && i.meta?.image_id === "IMG-002")).toBe(true);
    expect(all.some((i) => i.id === "gap_image_IMG-002" && i.flag === "missing")).toBe(true);
  });

  it("lets every image item be traced", () => {
    for (const i of imageItems) {
      for (const id of i.evidenceIds) expect(buildTrace(missingInfo, id), `${i.id} -> ${id}`).not.toBeNull();
    }
  });

  it("adds nothing to a case with no photos", () => {
    expect(imageReportItems(cardiology)).toEqual({});
    const plain = buildReport(cardiology, "c_9f2", "r_77", "2026-10-02T09:00:00Z").sections.flatMap((s) => s.items);
    expect(plain.some((i) => imageRole(i) !== null)).toBe(false);
  });
});
