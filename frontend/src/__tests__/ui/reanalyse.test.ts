import { describe, expect, it } from "vitest";
import { isReanalyseRequest } from "@/lib/chat/intent";
import { mockApi } from "@/mocks/mock-api";

describe("re-analyse", () => {
  it("is recognised in the chat in its common spellings", () => {
    for (const t of ["re-analyse", "Reanalyze", "please re analyse my case", "RE-ANALYZE"]) expect(isReanalyseRequest(t)).toBe(true);
    expect(isReanalyseRequest("what did you find?")).toBe(false);
  });
  it("is not an admin in the demo", async () => {
    expect(await mockApi.getAdminStatus()).toBe(false);
  });
});
