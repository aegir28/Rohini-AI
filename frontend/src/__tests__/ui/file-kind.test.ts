import { describe, expect, it } from "vitest";
import { canPreview, displayName, fileKind, formatLabel } from "@/lib/file-kind";

describe("telling a photo from a PDF report", () => {
  it("treats every accepted image type as a photo, by type or by extension", () => {
    for (const name of ["a.jpg", "a.JPEG", "a.png", "a.webp", "a.heic", "a.HEIF"]) expect(fileKind(name), name).toBe("photo");
    expect(fileKind("scan", "image/png")).toBe("photo");
    expect(fileKind("IMG_0001", "image/heic")).toBe("photo");
  });

  it("treats a PDF, and anything else, as a report", () => {
    expect(fileKind("labs.pdf")).toBe("pdf");
    expect(fileKind("labs.pdf", "application/pdf")).toBe("pdf");
    expect(fileKind("notes")).toBe("pdf");
  });

  it("previews only what a browser can draw, so HEIC and HEIF keep the photo icon with a format label", () => {
    expect(canPreview("a.jpg")).toBe(true);
    expect(canPreview("a.png", "image/png")).toBe(true);
    expect(canPreview("a.heic")).toBe(false);
    expect(canPreview("a.heif", "image/heif")).toBe(false);
    expect(canPreview("a.pdf")).toBe(false);
  });

  it("labels the format of a photo and names nothing for a PDF", () => {
    expect(formatLabel("a.heic")).toBe("HEIC");
    expect(formatLabel("a.jpeg")).toBe("JPG");
    expect(formatLabel("a.pdf")).toBe("");
    expect(formatLabel("noext")).toBe("");
  });

  it("shows a file name without its extension", () => {
    expect(displayName("Right knee photo.jpg")).toBe("Right knee photo");
    expect(displayName("report.final.pdf")).toBe("report.final");
  });
});
