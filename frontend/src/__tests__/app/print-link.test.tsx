// @vitest-environment jsdom
import { describe, expect, it, vi } from "vitest";
import { nativePrint, printPage } from "@/lib/app/print";

// The "Save PDF" link is gone (no download in the app); only the print-dialog helper that the print view uses remains.

describe("opening the print dialog", () => {
  it("uses Android's print service when the app provides it", () => {
    const printPageNative = vi.fn();
    const win = { RohiniNative: { printPage: printPageNative }, print: vi.fn() } as unknown as Window;
    printPage("Rohini AI report", win);
    expect(printPageNative).toHaveBeenCalledWith("Rohini AI report");
    expect(win.print).not.toHaveBeenCalled();
  });

  it("uses the browser's print dialog on the website", () => {
    const win = { print: vi.fn() } as unknown as Window;
    expect(nativePrint(win)).toBeNull();
    printPage("x", win);
    expect(win.print).toHaveBeenCalledOnce();
  });
});
