"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import type { Lang } from "@/domain/case-report";

/**
 * Reading a result aloud, for people who find a screen of text hard to read.
 *
 * Privacy rule: only a voice that runs ON THE DEVICE is ever used (`localService`). Some browsers also offer "online"
 * voices that send the text to a server to be spoken; a health result must never go there, so those are ignored. When
 * the device has no on-device voice for the report's language, there is nothing to offer and the button is not shown.
 * Nothing is recorded and nothing is sent anywhere by this module.
 */
const WANT: Record<Lang, string[]> = {
  en: ["en-IN", "en-GB", "en-US", "en"],
  hi: ["hi-IN", "hi"],
  // Hinglish is Hindi in Latin letters: an Indian English voice reads it best; a Hindi voice would spell it out.
  hinglish: ["en-IN", "en-GB", "en-US", "en"],
};

const norm = (tag: string) => tag.replace("_", "-").toLowerCase();

export function speechSupported(): boolean {
  return typeof window !== "undefined" && "speechSynthesis" in window && typeof window.SpeechSynthesisUtterance === "function";
}

/** The on-device voice to use for a language, or null when the device has none (online voices are never chosen). */
export function pickVoice(voices: readonly SpeechSynthesisVoice[], lang: Lang): SpeechSynthesisVoice | null {
  const local = voices.filter((v) => v.localService);
  for (const want of WANT[lang]) {
    const exact = local.find((v) => norm(v.lang) === want.toLowerCase());
    if (exact) return exact;
    const family = local.find((v) => norm(v.lang).split("-")[0] === want.toLowerCase());
    if (family) return family;
  }
  return null;
}

/** Lines ready to be spoken: no bullets or markup, no empty lines, each ending in a pause. */
export function speakable(lines: readonly string[]): string[] {
  return lines
    .map((l) => l.replace(/[*_#`>|]+/g, " ").replace(/\s+/g, " ").trim())
    .filter(Boolean)
    .map((l) => (/[.!?।]$/.test(l) ? l : `${l}.`));
}

/**
 * `available` is true once an on-device voice for `lang` is known. `toggle(lines)` starts reading, or stops if it is
 * reading. Reading stops when the screen is left or hidden.
 */
export function useSpeech(lang: Lang): { available: boolean; speaking: boolean; toggle: (lines: readonly string[]) => void; stop: () => void } {
  const [voice, setVoice] = useState<SpeechSynthesisVoice | null>(null);
  const [speaking, setSpeaking] = useState(false);
  const run = useRef(0); // a newer start or a stop makes an older run's callbacks do nothing

  useEffect(() => {
    if (!speechSupported()) return;
    const synth = window.speechSynthesis;
    const read = () => setVoice(pickVoice(synth.getVoices(), lang));
    read(); // some browsers have the list at once, others only after `voiceschanged`
    synth.addEventListener?.("voiceschanged", read);
    return () => synth.removeEventListener?.("voiceschanged", read);
  }, [lang]);

  const stop = useCallback(() => {
    run.current += 1;
    if (speechSupported()) window.speechSynthesis.cancel();
    setSpeaking(false);
  }, []);

  useEffect(() => {
    const hide = () => {
      if (document.hidden) stop();
    };
    document.addEventListener("visibilitychange", hide);
    return () => {
      document.removeEventListener("visibilitychange", hide);
      stop();
    };
  }, [stop]);

  const toggle = useCallback(
    (lines: readonly string[]) => {
      if (speaking) return stop();
      const text = speakable(lines);
      if (!voice || text.length === 0 || !speechSupported()) return;
      const synth = window.speechSynthesis;
      synth.cancel();
      const mine = (run.current += 1);
      setSpeaking(true);
      // One short utterance per line: long single utterances are cut off by some browsers.
      text.forEach((line, i) => {
        const u = new window.SpeechSynthesisUtterance(line);
        u.voice = voice;
        u.lang = voice.lang;
        u.rate = 0.95;
        const done = () => {
          if (run.current === mine && i === text.length - 1) setSpeaking(false);
        };
        u.onend = done;
        u.onerror = () => {
          if (run.current === mine) setSpeaking(false);
        };
        synth.speak(u);
      });
    },
    [speaking, stop, voice],
  );

  return { available: voice !== null, speaking, toggle, stop };
}
