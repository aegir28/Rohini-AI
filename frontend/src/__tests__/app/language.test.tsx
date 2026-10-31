// @vitest-environment jsdom
import { act, cleanup, renderHook } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it } from "vitest";
import { useUiLang } from "@/features/family/language";
import { saveDefaultLanguage } from "@/features/settings/report-language";

beforeEach(() => window.localStorage.clear());
afterEach(cleanup);

describe("the app language", () => {
  it("starts in English when nothing is chosen", () => {
    const { result } = renderHook(() => useUiLang());
    expect(result.current).toBe("en");
  });

  it("changes every screen at once when Settings saves a new language", () => {
    const { result } = renderHook(() => useUiLang());
    act(() => saveDefaultLanguage("hi"));
    expect(result.current).toBe("hi");
    expect(document.documentElement.lang).toBe("hi");
    act(() => saveDefaultLanguage("hinglish"));
    expect(result.current).toBe("hinglish");
    expect(document.documentElement.lang).toBe("en");
  });

  it("reads the saved choice on the next visit", () => {
    saveDefaultLanguage("hi");
    const { result } = renderHook(() => useUiLang());
    expect(result.current).toBe("hi");
  });
});
