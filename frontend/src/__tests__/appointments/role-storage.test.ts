// @vitest-environment jsdom
import { beforeEach, describe, expect, it } from "vitest";
import { readStoredMode, writeStoredMode } from "@/features/role/role";

beforeEach(() => window.localStorage.clear());

describe("the remembered view", () => {
  it("is kept per account, so two people on one phone never inherit each other's view", () => {
    writeStoredMode("partner", "doctor@example.test");
    expect(readStoredMode("doctor@example.test")).toBe("partner");
    expect(readStoredMode("patient@example.test")).toBeNull();
    writeStoredMode("patient", "patient@example.test");
    expect(readStoredMode("doctor@example.test")).toBe("partner"); // untouched
  });

  it("does not care about capital letters in an email", () => {
    writeStoredMode("admin", "Owner@Example.test");
    expect(readStoredMode("owner@example.test")).toBe("admin");
  });

  it("ignores anything that is not one of the three views", () => {
    window.localStorage.setItem("rohini.mode.v1:x@example.test", "superuser");
    expect(readStoredMode("x@example.test")).toBeNull();
  });
});
