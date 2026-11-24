import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { describe, expect, it } from "vitest";
import { en } from "@/i18n/en";
import { hi } from "@/i18n/hi";
import { PUBLIC_PAGES } from "@/content/public-pages";

// company/playbooks/marketing-guardrails.md: no number we have not measured, no "AI doctor", no endorsement.
// Production runs the routed plan (3 to 5 specialists per case), so a literal "51" count of what runs is not allowed.
const PUBLIC_TEXT: Record<string, string> = {
  "en.ts land.*": Object.entries(en).filter(([k]) => k.startsWith("land.")).map(([, v]) => v).join(" "),
  "hi.ts land.*": Object.entries(hi).filter(([k]) => k.startsWith("land.")).map(([, v]) => v).join(" "),
  "public-pages.ts": JSON.stringify(PUBLIC_PAGES),
  "play-store-listing.md": readFileSync(resolve(process.cwd(), "../docs/launch/play-store-listing.md"), "utf8"),
};

describe("public wording", () => {
  it.each(Object.entries(PUBLIC_TEXT))("%s does not state a literal count of specialists", (_name, text) => {
    expect(text).not.toMatch(/\b51\b\s*(AI\s*)?(specialist|perspective|expert|विशेषज्ञ)/i);
    expect(text).not.toMatch(/(specialist|perspective|विशेषज्ञ)[^.]{0,40}\b51\b/i);
  });

  it.each(Object.entries(PUBLIC_TEXT))("%s never says an AI doctor or Interim Doctor", (_name, text) => {
    expect(text).not.toMatch(/AI doctor|Interim Doctor/i);
  });

  it("the landing line says no doctor has reviewed the report, in English and Hindi", () => {
    expect(en["land.perspectives"]).toMatch(/No doctor has reviewed your report/);
    expect(hi["land.perspectives"]).toMatch(/डॉक्टर ने आपकी रिपोर्ट नहीं देखी/);
  });
});
