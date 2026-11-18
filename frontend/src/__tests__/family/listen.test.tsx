// @vitest-environment jsdom
import { act, cleanup, render, renderHook, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { ListenButton } from "@/components/report/listen-button";
import { pickVoice, speakable, useSpeech } from "@/features/speech/speak";

const voice = (lang: string, localService: boolean, name = `${lang}-${localService ? "local" : "online"}`) => ({ lang, localService, name }) as SpeechSynthesisVoice;

class FakeUtterance {
  voice: SpeechSynthesisVoice | null = null;
  lang = "";
  rate = 1;
  onend: (() => void) | null = null;
  onerror: (() => void) | null = null;
  constructor(public text: string) {}
}

function install(voices: SpeechSynthesisVoice[]) {
  const spoken: FakeUtterance[] = [];
  const synth = {
    getVoices: () => voices,
    speak: vi.fn((u: FakeUtterance) => spoken.push(u)),
    cancel: vi.fn(),
    addEventListener: vi.fn(),
    removeEventListener: vi.fn(),
  };
  Object.defineProperty(window, "speechSynthesis", { value: synth, configurable: true });
  Object.defineProperty(window, "SpeechSynthesisUtterance", { value: FakeUtterance, configurable: true });
  return { synth, spoken };
}

beforeEach(() => {
  Reflect.deleteProperty(window, "speechSynthesis");
});
afterEach(cleanup);

describe("pickVoice", () => {
  it("never chooses a voice that sends the text to a server", () => {
    expect(pickVoice([voice("en-IN", false), voice("en-US", false)], "en")).toBeNull();
    expect(pickVoice([voice("en-IN", false), voice("en-GB", true)], "en")?.lang).toBe("en-GB");
  });
  it("prefers the Indian voice and reads Hinglish with an English one, Hindi with a Hindi one", () => {
    const all = [voice("en-US", true), voice("en-IN", true), voice("hi-IN", true)];
    expect(pickVoice(all, "en")?.lang).toBe("en-IN");
    expect(pickVoice(all, "hinglish")?.lang).toBe("en-IN");
    expect(pickVoice(all, "hi")?.lang).toBe("hi-IN");
    expect(pickVoice([voice("en-IN", true)], "hi")).toBeNull();
  });
  it("accepts the underscore form some devices use", () => {
    expect(pickVoice([voice("hi_IN", true)], "hi")?.lang).toBe("hi_IN");
  });
});

describe("speakable", () => {
  it("drops markup and empty lines and ends each line in a pause", () => {
    expect(speakable(["**Your sugar** was 180", "  ", "Ask: is it normal?", "आपका नतीजा सामान्य है।"])).toEqual(["Your sugar was 180.", "Ask: is it normal?", "आपका नतीजा सामान्य है।"]);
  });
});

describe("useSpeech", () => {
  it("is not available when the browser cannot speak or has no on-device voice", () => {
    expect(renderHook(() => useSpeech("en")).result.current.available).toBe(false);
    install([voice("en-IN", false)]);
    expect(renderHook(() => useSpeech("en")).result.current.available).toBe(false);
  });

  it("reads each line as its own utterance with the on-device voice, then says it has finished", () => {
    const { spoken } = install([voice("en-IN", true)]);
    const { result } = renderHook(() => useSpeech("en"));
    expect(result.current.available).toBe(true);
    act(() => result.current.toggle(["First point", "Second point"]));
    expect(spoken.map((u) => u.text)).toEqual(["First point.", "Second point."]);
    expect(spoken.every((u) => u.voice?.localService === true)).toBe(true);
    expect(result.current.speaking).toBe(true);
    act(() => spoken[1].onend?.());
    expect(result.current.speaking).toBe(false);
  });

  it("stops when asked, and a stopped reading cannot flip a new one back", () => {
    const { synth, spoken } = install([voice("en-IN", true)]);
    const { result } = renderHook(() => useSpeech("en"));
    act(() => result.current.toggle(["One"]));
    const first = spoken[0];
    act(() => result.current.toggle(["One"])); // the second tap stops
    expect(synth.cancel).toHaveBeenCalled();
    expect(result.current.speaking).toBe(false);
    act(() => result.current.toggle(["Two"]));
    act(() => first.onend?.()); // the old reading ends late
    expect(result.current.speaking).toBe(true);
  });

  it("stops when the screen is hidden or left", () => {
    const { synth } = install([voice("en-IN", true)]);
    const { result, unmount } = renderHook(() => useSpeech("en"));
    act(() => result.current.toggle(["One"]));
    Object.defineProperty(document, "hidden", { value: true, configurable: true });
    act(() => document.dispatchEvent(new Event("visibilitychange")));
    expect(result.current.speaking).toBe(false);
    Object.defineProperty(document, "hidden", { value: false, configurable: true });
    synth.cancel.mockClear();
    unmount();
    expect(synth.cancel).toHaveBeenCalled();
  });

  it("an error ends the reading quietly", () => {
    const { spoken } = install([voice("en-IN", true)]);
    const { result } = renderHook(() => useSpeech("en"));
    act(() => result.current.toggle(["One"]));
    act(() => spoken[0].onerror?.());
    expect(result.current.speaking).toBe(false);
  });
});

describe("ListenButton", () => {
  it("is not on the screen at all when nothing can be spoken", () => {
    render(<ListenButton lines={["Hello"]} lang="en" />);
    expect(screen.queryByTestId("listen-button")).toBeNull();
    install([voice("en-IN", true)]);
    render(<ListenButton lines={[]} lang="en" />);
    expect(screen.queryByTestId("listen-button")).toBeNull();
  });

  it("reads on a tap and turns into Stop", async () => {
    const { spoken } = install([voice("en-IN", true)]);
    render(<ListenButton lines={["Your result is ready"]} lang="en" />);
    const button = await screen.findByRole("button", { name: "Listen" });
    await userEvent.click(button);
    expect(spoken[0].text).toBe("Your result is ready.");
    expect(screen.getByRole("button", { name: "Stop" }).getAttribute("aria-pressed")).toBe("true");
  });
});
