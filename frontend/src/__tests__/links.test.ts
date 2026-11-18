import { describe, expect, it } from "vitest";
import { PLAY_PACKAGE, clinicInstallLink, publicWebOrigin, shareOrigin } from "@/lib/links";

describe("links that leave the app", () => {
  it("the clinic link is the app's Google Play page with the clinic code as the install referrer", () => {
    expect(PLAY_PACKAGE).toBe("ai.rohini.app");
    expect(clinicInstallLink("CLINICA1")).toBe(
      "https://play.google.com/store/apps/details?id=ai.rohini.app&referrer=clinic%3DCLINICA1",
    );
  });

  it("inside the app (the phone's own https://localhost) a link for another person has no address", () => {
    expect(shareOrigin(null, "https://localhost")).toBeNull();
    expect(shareOrigin(null, "capacitor://localhost")).toBeNull();
    expect(shareOrigin(null, null)).toBeNull();
  });

  it("on a real website the page's own address is fine, and a configured public origin always wins", () => {
    expect(shareOrigin(null, "https://rohini.example")).toBe("https://rohini.example");
    expect(shareOrigin("https://share.rohini.example", "https://localhost")).toBe("https://share.rohini.example");
  });

  it("accepts only a plain https origin as the configured public one", () => {
    expect(publicWebOrigin("https://share.rohini.example")).toBe("https://share.rohini.example");
    expect(publicWebOrigin("http://share.rohini.example")).toBeNull();
    expect(publicWebOrigin("https://share.rohini.example/path")).toBeNull();
    expect(publicWebOrigin("javascript:alert(1)")).toBeNull();
    expect(publicWebOrigin(undefined)).toBeNull();
  });
});
