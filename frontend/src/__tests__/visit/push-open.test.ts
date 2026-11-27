import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { describe, expect, it } from "vitest";
import { safePushOpenPath } from "@/lib/push-open";

const ID = "77777777-7777-4777-8777-777777777777";

describe("what a tapped appointment notification may open", () => {
  it("accepts only a booking or a clinic request by id", () => {
    expect(safePushOpenPath(`/appointments?booking=${ID}`)).toBe(`/appointments?booking=${ID}`);
    expect(safePushOpenPath(`/clinic?request=${ID}`)).toBe(`/clinic?request=${ID}`);
  });
  it("refuses anything else", () => {
    for (const bad of [undefined, null, 5, "", "/appointments", "/appointments?booking=1", `/appointments?booking=${ID}&x=1`, `https://evil.example/appointments?booking=${ID}`, `//evil.example`, `/cases/${ID}`, `/clinic?partner=${ID}`, `/appointments?booking=${ID}\n/x`]) {
      expect(safePushOpenPath(bad)).toBeNull();
    }
  });
});

describe("the Android shell hands over a path built only from a UUID (device test still needed)", () => {
  const java = readFileSync(resolve(__dirname, "../../../../mobile/android/app/src/main/java/ai/rohini/app/MainActivity.java"), "utf8");
  it("handles visit_notice next to summary_ready, with the same id check", () => {
    expect(java).toContain('"summary_ready".equals(kind)');
    expect(java).toContain('"visit_notice".equals(kind)');
    expect(java).toContain('"/appointments?booking=" + targetId');
    expect(java).toContain('"/clinic?request=" + targetId');
    expect(java).toContain("!CASE_ID.matcher(targetId).matches()");
    expect(java).toContain("rohini-open-path");
  });
  it("never puts a notification's own text into the page", () => {
    const method = java.slice(java.indexOf("private void deliverPushOpen"), java.indexOf("private void replyToPage"));
    expect(method).not.toMatch(/getStringExtra\("(body|title|name|gcm\.notification)/);
  });
});
