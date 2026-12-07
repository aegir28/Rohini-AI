// @vitest-environment jsdom
import { cleanup, fireEvent, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { PatientApiError, type PatientApi } from "@/v2/lib/api";
import { fileProblem, NewCaseChat } from "@/v2/screens/chat";
import { renderInApp, setup, swapApi, withOverrides } from "./harness";
import { nav } from "./nav-state";

vi.mock("next/navigation", async () => (await import("./nav-state")).navigationMock());
beforeEach(() => {
  vi.stubGlobal("URL", Object.assign(URL, { createObjectURL: () => "blob:test", revokeObjectURL: () => {} }));
});
afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

const pdf = (name = "lipids.pdf", size = 1000) => new File([new Uint8Array(size)], name, { type: "application/pdf" });
const attach = (...files: File[]) => fireEvent.change(screen.getByTestId("file-input"), { target: { files } });
const write = (text: string) => fireEvent.change(screen.getByLabelText("Describe what's happening"), { target: { value: text } });
const send = () => screen.getByRole("button", { name: "Send"}) as HTMLButtonElement;

describe("file rules", () => {
  it("accepts PDF, JPG and PNG up to 20 MB and nothing else", () => {
    expect(fileProblem({ name: "a.pdf", size: 10, type: "application/pdf" })).toBeNull();
    expect(fileProblem({ name: "a.jpg", size: 10, type: "" })).toBeNull();
    expect(fileProblem({ name: "a.exe", size: 10, type: "application/x-msdownload" })).toMatch(/only PDF, JPG or PNG/);
    expect(fileProblem({ name: "a.pdf", size: 0, type: "application/pdf" })).toMatch(/empty/);
    expect(fileProblem({ name: "a.pdf", size: 21 * 1024 * 1024, type: "application/pdf" })).toMatch(/20 MB/);
  });
});

describe("the chat-first landing", () => {
  it("opens on the new-case chat with the attach button inside the composer, and no review step or consent box", async () => {
    await setup();
    renderInApp(<NewCaseChat />);
    await screen.findByLabelText("Describe what's happening");
    expect(screen.getByRole("button", { name: "Attach documents or photos" })).toBeTruthy();
    expect(screen.queryByRole("checkbox")).toBeNull();
    expect(screen.queryByText(/review your case|I agree|consent/i)).toBeNull();
    expect(send().disabled).toBe(true);
  });

  it("uploads several files with progress, lets one be removed, and Send waits until they are all uploaded", async () => {
    const api = await setup();
    let release!: () => void;
    const gate = new Promise<void>((r) => (release = r));
    const slow: PatientApi = withOverrides(api, {
      uploadFile: async (p, f, onProgress) => { onProgress(40); if (f.name === "slow.pdf") await gate; return api.uploadFile(p, f, onProgress); },
    });
    swapApi(slow);
    renderInApp(<NewCaseChat />);
    await screen.findByLabelText("Describe what's happening");
    attach(pdf("slow.pdf"), pdf("second.pdf", 2000));
    await waitFor(() => expect(screen.getAllByRole("progressbar").length).toBeGreaterThan(0));
    write("Tired for months");
    expect(send().disabled).toBe(true);
    expect(screen.getByText(/Waiting for uploads to finish/)).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Remove second.pdf" }));
    expect(screen.queryByText("second.pdf")).toBeNull();
    release();
    await waitFor(() => expect(send().disabled).toBe(false));
    expect(screen.getByText(/uploaded/)).toBeTruthy();
  });

  it("shows a failed upload with Retry, and Send is refused until it is retried or removed", async () => {
    const api = await setup();
    let tries = 0;
    swapApi(withOverrides(api, { uploadFile: async (p, f, cb) => { if (++tries === 1) throw new PatientApiError(0, "UPLOAD_FAILED", "x"); return api.uploadFile(p, f, cb); } }));
    renderInApp(<NewCaseChat />);
    await screen.findByLabelText("Describe what's happening");
    attach(pdf());
    const retry = await screen.findByRole("button", { name: /Retry/ });
    write("hello");
    await waitFor(() => expect(send().disabled).toBe(false));
    fireEvent.click(send());
    await screen.findByText(/A file failed to upload/);
    fireEvent.click(retry);
    await waitFor(() => expect(screen.queryByRole("button", { name: /Retry/ })).toBeNull());
    expect(tries).toBe(2);
  });

  it("Send creates the case for the ACTIVE profile with an idempotency key, then goes straight to the analysis screen", async () => {
    const api = await setup();
    const submitCase = vi.fn(api.submitCase.bind(api));
    swapApi(withOverrides(api, { submitCase }));
    renderInApp(<NewCaseChat />);
    await screen.findByLabelText("Describe what's happening");
    attach(pdf());
    write("Tired for months and worried about my sugar");
    await waitFor(() => expect(send().disabled).toBe(false));
    await waitFor(() => expect(send().disabled).toBe(false));
    fireEvent.click(send());
    await waitFor(() => expect(submitCase).toHaveBeenCalledTimes(1));
    const arg = submitCase.mock.calls[0][0];
    expect(arg.profileId).toBe("p-owner");
    expect(arg.story).toBe("Tired for months and worried about my sugar");
    expect(arg.uploadIds).toHaveLength(1);
    expect(arg.idempotencyKey.length).toBeGreaterThan(8);
    await waitFor(() => expect(nav.replace).toHaveBeenCalledWith(expect.stringMatching(/^\/analysis\?id=/)));
  });

  it("with no credit it shows the out-of-credit sheet and keeps the draft and the files", async () => {
    const api = await setup();
    await api.submitCase({ profileId: "p-owner", story: "first", uploadIds: [], idempotencyKey: "burn" });
    expect((await api.getCredits()).balance).toBe(0);
    const submitCase = vi.fn(api.submitCase.bind(api));
    swapApi(withOverrides(api, { submitCase }));
    renderInApp(<NewCaseChat />);
    await screen.findByLabelText("Describe what's happening");
    attach(pdf("keep-me.pdf"));
    write("My long story that must not be lost");
    await waitFor(() => expect(send().disabled).toBe(false));
    await waitFor(() => expect(send().disabled).toBe(false));
    fireEvent.click(send());
    await screen.findByText("You're out of reports");
    expect(submitCase).not.toHaveBeenCalled();
    expect((screen.getByLabelText("Describe what's happening") as HTMLTextAreaElement).value).toBe("My long story that must not be lost");
    expect(screen.getByText("keep-me.pdf")).toBeTruthy();
    expect(nav.replace).not.toHaveBeenCalled();
    fireEvent.click(screen.getByRole("button", { name: "Not now" }));
    expect((screen.getByLabelText("Describe what's happening") as HTMLTextAreaElement).value).toContain("My long story");
  });

  it("also handles the server saying no credit, keeping the draft", async () => {
    const api = await setup();
    const submitCase = vi.fn(async () => { throw new PatientApiError(402, "INSUFFICIENT_CREDITS", "You are out of reports."); });
    swapApi(withOverrides(api, { submitCase }));
    renderInApp(<NewCaseChat />);
    await screen.findByLabelText("Describe what's happening");
    write("keep this");
    await waitFor(() => expect(send().disabled).toBe(false));
    fireEvent.click(send());
    await screen.findByText("You're out of reports");
    expect((screen.getByLabelText("Describe what's happening") as HTMLTextAreaElement).value).toBe("keep this");
  });

  it("on another error it keeps everything and lets the person press Send again with the same key", async () => {
    const api = await setup();
    let n = 0;
    const keys: string[] = [];
    const submitCase = vi.fn(async (i: Parameters<PatientApi["submitCase"]>[0]) => { keys.push(i.idempotencyKey); if (++n === 1) throw new PatientApiError(0, "NETWORK_ERROR", "x"); return api.submitCase(i); });
    swapApi(withOverrides(api, { submitCase }));
    renderInApp(<NewCaseChat />);
    await screen.findByLabelText("Describe what's happening");
    write("retry me");
    await waitFor(() => expect(send().disabled).toBe(false));
    fireEvent.click(send());
    await screen.findByText(/Please press Send again/);
    await waitFor(() => expect(send().disabled).toBe(false));
    fireEvent.click(send());
    await waitFor(() => expect(nav.replace).toHaveBeenCalled());
    expect(keys[0]).toBe(keys[1]);
  });

  it("starting a different case for another profile starts from an empty chat", async () => {
    const api = await setup();
    const kid = await api.createProfile({ name: "Kabir Verma", age: 9, sex: "Male" });
    localStorage.setItem("rohini.v2.active", kid.id);
    localStorage.setItem("rohini.v2.draft.p-owner", "Asha's unsent draft");
    renderInApp(<NewCaseChat />);
    const box = (await screen.findByLabelText("Describe what's happening")) as HTMLTextAreaElement;
    expect(box.value).toBe("");
    await screen.findByText(/I.m here for Kabir/);
  });
});
