import { vi } from "vitest";

/** A fake `next/navigation`: record pushes and replaces, and let a test choose the path and the query string. */
export const nav = { push: vi.fn(), replace: vi.fn(), back: vi.fn(), path: "/new", search: "" };

export const navigationMock = () => ({
  useRouter: () => ({ push: nav.push, replace: nav.replace, back: nav.back }),
  usePathname: () => nav.path,
  useSearchParams: () => new URLSearchParams(nav.search),
});
