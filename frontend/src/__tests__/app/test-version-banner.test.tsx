// @vitest-environment jsdom
import { cleanup, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it } from "vitest";
import { TestVersionBanner } from "@/components/app/test-version-notice";
import { UploadDropzone } from "@/components/case/documents";
import { TEST_VERSION, ttv } from "@/i18n/test-version-text";

beforeEach(() => window.localStorage.clear());
afterEach(cleanup);

describe("the persistent 'test version' banner", () => {
  it("says it in English", () => {
    render(<TestVersionBanner />);
    expect(screen.getByTestId("test-version-banner").textContent).toBe("Test version: use sample, fictional records only.");
  });

  it("says it in Hindi when the person's language is Hindi", async () => {
    window.localStorage.setItem("sevoai.reportLanguage.v1", "hi");
    render(<TestVersionBanner />);
    await waitFor(() => expect(screen.getByTestId("test-version-banner").textContent).toBe(ttv("tv.banner", "hi")));
    expect(screen.getByTestId("test-version-banner").textContent).toMatch(/काल्पनिक/);
  });

  it("is shown on the upload box itself, wherever the upload box is used", () => {
    render(<UploadDropzone onFiles={() => undefined} />);
    expect(screen.getByTestId("test-version-banner")).toBeTruthy();
  });

  it("has an English, Hindi and Hinglish text for every entry, all non-empty", () => {
    for (const [key, entry] of Object.entries(TEST_VERSION)) {
      expect(entry.en.trim(), key).not.toBe("");
      expect(entry.hi, key).toMatch(/[ऀ-ॿ]/);
      expect(entry.hinglish.trim(), key).not.toBe("");
    }
  });

  it("never calls the app a doctor or promises anything", () => {
    for (const entry of Object.values(TEST_VERSION)) expect(entry.en).not.toMatch(/doctor|diagnos|accura|safe/i);
  });
});
