import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { afterEach, describe, expect, it } from "vitest";
import { en } from "@/i18n/en";
import { hi } from "@/i18n/hi";
import { setLocale } from "@/i18n";
import { ApiError } from "@/lib/api/http/client";
import { apiErrorText, ERROR_CODE_KEYS } from "@/lib/api/error-text";

const err = (status: number, code: string, message: string) => new ApiError(status, code, message, "req_test");
const FALLBACK = "fallback text";

afterEach(() => setLocale("en"));

describe("apiErrorText", () => {
  it("has a catalogue key, in English and Hindi, for every backend ErrorCode", () => {
    const source = readFileSync(resolve(process.cwd(), "../backend/app/schemas/errors.py"), "utf8");
    const codes = [...source.matchAll(/^\s+([A-Z_]+) = "\1"$/gm)].map((m) => m[1]);
    expect(codes.length).toBeGreaterThan(30);
    for (const code of codes) {
      const key = ERROR_CODE_KEYS[code];
      expect(key, `${code} has no key`).toBeDefined();
      expect(en[key]).toBeTruthy();
      expect(hi[key]).toBeTruthy();
    }
  });

  it("never shows the server's English sentence to a Hindi reader", () => {
    setLocale("hi");
    const cases: [number, string, string][] = [
      [400, "VALIDATION_ERROR", "The request did not match the expected format."],
      [429, "HTTP_ERROR", "Too many requests. Please wait a moment and try again."],
      [409, "UPLOAD_NOT_RECEIVED", "We have not received this file yet. Please upload it again."],
      [402, "INSUFFICIENT_CREDITS", "You are out of reports. Your case is saved."],
      [409, "CONFLICT", "Add at least one document before starting."],
      [423, "NEW_CASES_PAUSED", "New cases and uploads are temporarily paused. Your saved records are still available."],
      [500, "INTERNAL_ERROR", "Something unexpected happened."],
    ];
    for (const [status, code, message] of cases) {
      const text = apiErrorText(err(status, code, message), FALLBACK);
      expect(text).not.toBe(message);
      expect(text).toMatch(/[ऀ-ॿ]/);
    }
  });

  it("gives the Hindi text for the pause and the rate limit", () => {
    setLocale("hi");
    expect(apiErrorText(err(423, "NEW_CASES_PAUSED", "x"), FALLBACK)).toBe(hi["apierr.paused"]);
    expect(apiErrorText(err(429, "HTTP_ERROR", "x"), FALLBACK)).toBe(hi["apierr.rateLimited"]);
  });

  it("uses the fallback, in the caller's language, for an unknown code or a non-API error", () => {
    setLocale("hi");
    expect(apiErrorText(err(418, "SOMETHING_NEW", "A new English sentence."), FALLBACK)).toBe(FALLBACK);
    expect(apiErrorText(new Error("boom"), FALLBACK)).toBe(FALLBACK);
    expect(apiErrorText(undefined, FALLBACK)).toBe(FALLBACK);
  });

  it("keeps the text of a failure that happened on the phone (already in the chosen language)", () => {
    expect(apiErrorText(new ApiError(0, "OFFLINE", "You are offline.", "req_local"), FALLBACK)).toBe("You are offline.");
  });

  it("never shows the technical validation sentence to an English reader either", () => {
    expect(apiErrorText(err(422, "VALIDATION_ERROR", "The request did not match the expected format."), FALLBACK)).toBe(
      en["apierr.invalid"],
    );
  });

  it("keeps a short specific server sentence for an English reader on a conflict", () => {
    expect(apiErrorText(err(409, "CONFLICT", "An analysis is already running for this case."), FALLBACK)).toBe(
      "An analysis is already running for this case.",
    );
  });
});
