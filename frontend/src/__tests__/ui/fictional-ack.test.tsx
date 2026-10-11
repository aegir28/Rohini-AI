import { readFileSync, readdirSync, statSync } from "node:fs";
import { join } from "node:path";
import { renderToStaticMarkup } from "react-dom/server";
import { afterEach, describe, expect, it } from "vitest";
import { UploadDropzone } from "@/components/case/documents";
import { Composer } from "@/components/chat/composer";
import { FICTIONAL_ACK_TEXT, setFictionalAck } from "@/features/privacy/fictional-ack";

afterEach(() => setFictionalAck(false));

const dropzone = () => renderToStaticMarkup(<UploadDropzone onFiles={() => undefined} />);
const composer = () =>
  renderToStaticMarkup(<Composer value="" onChange={() => undefined} onSend={() => undefined} label="Message" placeholder="Message" onFiles={() => undefined} />);

describe("the fictional-information confirmation before any file can be added", () => {
  it("is shown, and the file button is disabled, until the person confirms (upload and second-opinion dropzone)", () => {
    const html = dropzone();
    expect(html).toContain(FICTIONAL_ACK_TEXT.replace(/'/g, "&#x27;"));
    expect(html).toMatch(/<button[^>]*\sdisabled=""[^>]*>Choose files<\/button>/);
  });

  it("unlocks the dropzone once confirmed", () => {
    setFictionalAck(true);
    const html = dropzone();
    expect(html).not.toContain("I confirm that everything I add here is fictional");
    expect(html).not.toMatch(/<button[^>]*\sdisabled=""[^>]*>Choose files<\/button>/);
  });

  it("gates the attach button of the chat composers the same way", () => {
    const locked = composer();
    expect(locked).toContain("I confirm that everything I add here is fictional");
    expect(locked).toMatch(/<button[^>]*\sdisabled=""[^>]*aria-label="Attach reports or medical photos/);
    setFictionalAck(true);
    const open = composer();
    expect(open).not.toContain("I confirm that everything I add here is fictional");
    expect(open).not.toMatch(/<button[^>]*\sdisabled=""[^>]*aria-label="Attach reports/);
  });

  it("has no other file picker that bypasses the gate", () => {
    const hits: string[] = [];
    const walk = (dir: string) => {
      for (const name of readdirSync(dir)) {
        const p = join(dir, name);
        if (statSync(p).isDirectory()) {
          if (name !== "__tests__") walk(p);
        } else if (/\.tsx$/.test(name)) {
          const src = readFileSync(p, "utf8");
          if (/type="file"/.test(src)) hits.push(`${p}:${src.includes("useFictionalAck") ? "gated" : "UNGATED"}`);
        }
      }
    };
    walk(join(process.cwd(), "src"));
    expect(hits.length).toBeGreaterThanOrEqual(2);
    expect(hits.filter((h) => h.endsWith("UNGATED"))).toEqual([]);
  });
});
