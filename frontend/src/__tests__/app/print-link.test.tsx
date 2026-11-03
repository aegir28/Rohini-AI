// @vitest-environment jsdom
import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { nativePrint, printPage } from "@/lib/app/print";

vi.mock("next/link", () => ({ default: ({ href, children, ...rest }: { href: string; children: React.ReactNode }) => <a href={href} {...rest}>{children}</a> }));

afterEach(() => {
  cleanup();
  vi.resetModules();
  vi.doUnmock("@/lib/case-routes");
});

async function linkFor(app: boolean) {
  vi.resetModules();
  vi.doMock("@/lib/case-routes", async () => {
    const paths = await vi.importActual<typeof import("@/lib/case-paths")>("@/lib/case-paths");
    return { ...paths, IS_APP: app, caseHref: (id: string, path = "") => paths.caseHref(id, path, app) };
  });
  const { PrintLink } = await import("@/components/report/print-link");
  render(<PrintLink caseId="c1" testId="save-pdf">Save PDF</PrintLink>);
  return screen.getByTestId("save-pdf");
}

describe("Save PDF link", () => {
  it("stays inside the phone app: no new tab, no browser", async () => {
    const a = await linkFor(true);
    expect(a.getAttribute("href")).toBe("/cases/_/print/?id=c1");
    expect(a.getAttribute("target")).toBeNull();
  });

  it("still opens a new tab on the website", async () => {
    const a = await linkFor(false);
    expect(a.getAttribute("href")).toBe("/cases/c1/print");
    expect(a.getAttribute("target")).toBe("_blank");
    expect(a.getAttribute("rel")).toContain("noopener");
  });
});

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
