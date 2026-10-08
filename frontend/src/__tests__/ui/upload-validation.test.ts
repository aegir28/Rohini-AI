import { describe, expect, it } from "vitest";
import { ACCEPT_ATTR, MAX_FILES_AT_ONCE, MAX_FILE_MB, validateFiles } from "@/lib/upload-rules";
import { ALLOWED_UPLOAD_TYPES, resolveUploadType } from "@/lib/api/http/resources";

const file = (name: string, type: string, bytes = 10) => new File([new Uint8Array(bytes)], name, { type });

describe("upload validation: reports and medical photos", () => {
  it("accepts PDF reports and JPG, PNG, WEBP, HEIC and HEIF photos", () => {
    const check = validateFiles([
      file("labs.pdf", "application/pdf"),
      file("wound.jpg", "image/jpeg"),
      file("xray.png", "image/png"),
      file("rash.webp", "image/webp"),
      file("arm.heic", "image/heic"),
      file("scan.heif", "image/heif"),
    ]);
    expect(check.errors).toEqual([]);
    expect(check.valid).toHaveLength(6);
  });

  it("takes a photo whose browser type is empty (common for HEIC) by its extension", () => {
    expect(validateFiles([file("IMG_0001.HEIC", "")]).valid).toHaveLength(1);
    expect(resolveUploadType("IMG_0001.HEIC", "")).toBe("image/heic");
    expect(resolveUploadType("photo.JPG", "")).toBe("image/jpeg");
    expect(resolveUploadType("labs.pdf", "application/pdf")).toBe("application/pdf");
    expect(resolveUploadType("notes.txt", "")).toBe("");
  });

  it("explains in plain words why a file was skipped, and never throws", () => {
    const check = validateFiles([
      file("virus.exe", "application/octet-stream"),
      file("empty.png", "image/png", 0),
      file("huge.jpg", "image/jpeg", MAX_FILE_MB * 1024 * 1024 + 1),
      file("ok.png", "image/png"),
    ]);
    expect(check.valid.map((f) => f.name)).toEqual(["ok.png"]);
    expect(check.errors).toHaveLength(3);
    expect(check.errors[0]).toMatch(/isn’t a PDF report or a JPG, PNG, WEBP, HEIC or HEIF photo/);
    expect(check.errors[1]).toMatch(/is empty/);
    expect(check.errors[2]).toMatch(new RegExp(`larger than ${MAX_FILE_MB} MB`));
    for (const e of check.errors) expect(e).not.toMatch(/stack|undefined|Error:/);
  });

  it("limits how many files are added at once", () => {
    const many = Array.from({ length: MAX_FILES_AT_ONCE + 2 }, (_, i) => file(`p${i}.png`, "image/png"));
    const check = validateFiles(many);
    expect(check.valid).toHaveLength(MAX_FILES_AT_ONCE);
    expect(check.errors).toHaveLength(2);
    expect(check.errors[0]).toMatch(/up to 10 files at a time/);
  });

  it("offers the same types in the picker as the upload accepts", () => {
    for (const type of ALLOWED_UPLOAD_TYPES) expect(ACCEPT_ATTR).toContain(type);
    for (const ext of [".pdf", ".jpg", ".jpeg", ".png", ".webp", ".heic", ".heif"]) expect(ACCEPT_ATTR).toContain(ext);
  });
});
